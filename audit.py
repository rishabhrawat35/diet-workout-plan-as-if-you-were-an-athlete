#!/usr/bin/env python3
"""
Run every check against a profile and a plan.

    python3 audit.py --profile profiles/example-a.json --plan plans/example-a.json

Exit 0 clean, 1 violations, 2 refusal. Violations are reported in precedence
order, so the first thing printed is always the thing to fix first.
"""
import argparse, json, os, sys
import physio, coherence, blocks, myths, units
import severity
import evidence
import checkin
from severity import PRECEDENCE

# Indirect volume from the compound lifts means these are not usefully floored
# or capped on their own -- EXCEPT when the reader named one as a goal. The
# exemption used to be unconditional, so a size goal on triceps was accepted,
# printed in the document, and checked by nothing: neither the twice-a-week
# floor nor the set ceiling nor the priority minimum applied to it. That is the
# sixth check in this engine that could not fire.
FREQ_EXEMPT = {"biceps", "triceps", "core", "delts"}


def level_for(key, default="floor"):
    """The severity a breach of `key` may raise.

    Read from evidence.py rather than named at the call site, so a threshold
    whose provenance turns out to be thin stops blocking a hand-over without
    anyone having to remember to come back and edit this file too. Forgetting
    exactly that is this repository's most common defect.
    """
    return default if evidence.may_block(key) else "flag"


def load(path):
    with open(path) as f:
        return json.load(f)


INGREDIENTS = "data/ingredients.json"


def load_foods(path, ingredients=None):
    """The one place a food file is turned into usable foods.

    Strips the note key, then resolves every recipe food's macro vector from
    the ingredient table. Five call sites used to each strip the note and none
    resolved anything, which is how a loader change would have reached the
    engine but not the tests.
    """
    import nutrition
    here = os.path.dirname(os.path.abspath(__file__))
    if ingredients is None:
        ingredients = os.path.join(here, INGREDIENTS)
    ing = nutrition.load_ingredients(ingredients)
    foods = {k: v for k, v in load(path).items() if not k.startswith("_")}
    return nutrition.resolve(foods, ing), ing


def food_totals(items, foods):
    t = [0.0] * 5
    for name, qty in items:
        for i, v in enumerate(units.macros(qty, foods[name])):
            t[i] += v
    return t


def printed_totals(items, foods):
    """One home for this, in units.py. Kept as a name audit.py already used."""
    return units.printed_totals(items, foods)[:4]


def week_problems(p, week, lib, label=""):
    """Everything checkable about one training week.

    Returns (violations, weekly sets per muscle, weekly frequency per muscle).

    Extracted from run() so that plan["week"] and every entry in
    plan["week_overrides"] are checked by the same code. Before the extraction
    there was only one week to check, and the obvious way to add a second would
    have been to copy this -- which is how an engine ends up with two slightly
    different ideas of what a legal training week is.
    """
    v = []
    where = f"{label}, " if label else ""
    sets, freq = {}, {}
    for day, exs in week.items():
        seen = set()
        for e in exs:
            m, n = e["muscle"], e["sets"]
            sets[m] = sets.get(m, 0) + n
            if m not in seen:
                freq[m] = freq.get(m, 0) + 1; seen.add(m)
            for s2 in e.get("also", []):
                sets[s2] = sets.get(s2, 0) + n * 0.5
                if s2 not in seen:
                    freq[s2] = freq.get(s2, 0) + 1; seen.add(s2)

    v += [(k, f"{where}{m}") for k, m in
          coherence.rep_range_problems(week, p["age"])]

    lo, hi = physio.volume_bounds(p)
    pmin = physio.priority_min_sets(p)
    goals = physio.size_goals(p)
    for m in sorted(sets, key=lambda x: -sets[x]):
        pri = m in goals
        if m in FREQ_EXEMPT and not pri:
            continue
        if freq[m] < 2 and pri:
            v.append(("floor", f"{where}{m} is a priority trained {freq[m]}x/week."))
        if sets[m] > hi:
            v.append(("floor", f"{where}{m} at {sets[m]:.1f} sets is past the "
                               f"{hi} set ceiling for this training age."))
    for pr in goals:
        if sets.get(pr, 0) < pmin:
            v.append(("floor", f"{where}{pr} is a priority with "
                               f"{sets.get(pr, 0):.1f} sets/week, under the "
                               f"{pmin} floor."))

    banned = physio.banned_movements(p)
    for day, exs in week.items():
        for e in exs:
            for bad, why in banned:
                if bad in e["name"].lower():
                    v.append(("refusal", f"{where}{day}: {e['name']} -- {why}."))
        v += [(k, f"{where}{day}: {m}") for k, m in
              coherence.session_problems(exs, lib, p["equipment"], p["minutes"])]
        v += [(k, f"{where}{day}: {m}") for k, m in coherence.pair_problems(day, exs)]
        n = sum(e["sets"] for e in exs)
        pr = sum(e["sets"] for e in exs if e.get("pair"))
        mins = physio.session_minutes(p, n, pr)
        if mins > p["minutes"] + 5:
            v.append((level_for("SEC_PER_SET", "energy"),
                      f"{where}{day} needs ~{mins:.0f} min against a "
                      f"{p['minutes']} min budget ({n} sets at "
                      f"{physio.sec_per_set(p)} s, a figure with no source "
                      f"behind it)."))
    return v, sets, freq

def run(p, plan, foods, lib, acts=None, history=()):
    v = []

    stop = physio.life_stage_stop(p)
    if stop:
        print(f"REFUSED\n\n  {stop}\n")
        sys.exit(2)
    physio.require_context(p)
    coherence.check_roles(foods)
    coherence.check_composition(foods)
    physio.check_goals(p)
    physio.check_enums(p)
    if acts:
        physio.check_activities(p, acts)
        v += physio.activity_conflicts(p, acts)

    # ---- training volume, sessions, and every week the plan defines
    #
    # `week` is the full-volume training week. `week_overrides` is optional and
    # holds a different week per block kind -- a deload week that states its
    # own sets rather than relying on a sentence telling the reader to halve
    # them. Both go through the SAME checks, which is the whole reason the
    # checks moved into a function: an override that escaped them would be a
    # prescription nobody audited, reaching a reader with the authority of one
    # that was.
    #
    # The 24-week calendar varies calories and instructions by block. Until
    # overrides existed, nothing varied the prescription, so week 1 and week 24
    # printed identically and the document said so rather than implying the
    # reduced weeks had been audited too.
    wv, sets, freq = week_problems(p, plan["week"], lib)
    v += wv
    for kind, week in (plan.get("week_overrides") or {}).items():
        if kind not in blocks.BLOCK_INSTRUCTION:
            v.append(("refusal", f"week_overrides names the block '{kind}', "
                                 f"which no block in the calendar is. The "
                                 f"kinds are: "
                                 f"{', '.join(sorted(blocks.BLOCK_INSTRUCTION))}."))
            continue
        ov, _, _ = week_problems(p, week, lib, label=f"{kind} week")
        v += ov

    # The volume checks read plan["week"]; the calorie arithmetic reads
    # p["days"]. They were never compared, so a five-day plan audited at days=2
    # passed with zero violations while TDEE moved by 531 calories. Above 7 the
    # weekly average weights the rest day negatively and comes out above the
    # training-day total.
    if not 1 <= p["days"] <= 7:
        v.append(("refusal", f"days is {p['days']}; a week has 7."))
    elif len(plan["week"]) != p["days"]:
        v.append(("floor", f"The plan has {len(plan['week'])} training days but "
                           f"the profile says {p['days']} a week. The volume "
                           f"checks read the plan; the calorie target reads the "
                           f"profile."))
    # What actually happened, if there is a record of it. Everything this
    # raises is a flag: it is evidence about the evidence, and the decision it
    # informs -- whether a weight that has not moved means the plan is wrong or
    # means the plan was not done -- belongs to a person.
    v += checkin.problems(history, p.get("days"),
                          physio.tracked_lifts(p, plan))
    v += coherence.supplement_problems(plan, foods)
    v += coherence.swap_problems(plan, foods)
    # ---- meal coherence, on every day the plan defines
    days = {"training day": plan["day"]}
    if "day_rest" in plan:
        days["rest day"] = plan["day_rest"]
    for label, day in days.items():
        for slot, items in day.items():
            v += [(k, f"{label}, {slot}: {m}") for k, m in
                  coherence.meal_problems([tuple(i) for i in items], foods)]
        v += [(k, f"{label}: {m}") for k, m in
              coherence.clustering_problems(
                  {s: [tuple(i) for i in it] for s, it in day.items()}, foods)]

    # ---- food safety
    limit = physio.carried_hold_limit_h(p)
    chilled = physio.chilled(p)
    for label, day in days.items():
      for slot, items in day.items():
        if "carried" not in slot:
            continue
        for name, _ in items:
            tags = foods[name]["tags"]
            if "perishable" not in tags:
                continue
            cap = limit if chilled or "cooked_rice" not in tags else min(limit, 4)
            if p["hold_hours"] > cap:
                v.append(("safety", f"{label}, {slot}: {name} held "
                                    f"{p['hold_hours']} h, safe limit {cap} h "
                                    f"at {p['ambient_c']} C."))

    # ---- macros, on every day, with the printed arithmetic checked
    #
    # Two passes, because the protein floor depends on whether the person is in
    # an energy deficit, and that is a fact about the whole week's eating. It
    # used to be a profile field an author set by hand, which meant the field
    # and the arithmetic could disagree and nothing objected: example-b declared
    # a deficit while its plan fed a 498 calorie surplus, and drew the deficit
    # protein floor anyway.
    t_ = physio.tdee(p, acts)
    day_totals = {}
    protein_per_sitting = {}
    for label, dd in days.items():
        tot = [0.0] * 5
        per = []
        for slot, items in dd.items():
            it = [tuple(i) for i in items]
            t = food_totals(it, foods)
            per.append(t[1])
            tot = [x + y for x, y in zip(tot, t)]
            # what a reader adding the printed column would get for this meal
            pk, pp, pfat, pc = printed_totals(it, foods)
            if abs(pk - t[0]) > 1.5 or abs(pp - t[1]) > 0.25:
                v.append(("energy", f"{label}, {slot}: the printed rows add to "
                                    f"{pk} kcal / {pp:g} g protein but the meal "
                                    f"total says {t[0]:.0f} / {t[1]:.1f}."))
        day_totals[label] = tot
        protein_per_sitting[label] = per
        for sev, msg in coherence.source_problems(dd, foods, p["protein_sources"]):
            v.append((sev, f"{label}, {msg}"))
        for sev, msg in coherence.occasion_problems(dd, p["eating_occasions"]):
            v.append((sev, f"{label}: {msg}"))

    in_deficit = physio.in_deficit(p, day_totals, t_)
    pf, pt = physio.protein_target_g(p, in_deficit)

    for label, tot in day_totals.items():
        kcal, prot, fat, carb, fib = tot
        per = protein_per_sitting[label]
        if prot < pf:
            v.append(("floor", f"{label}: protein {prot:.0f} g under the {pf} g floor."))
        if fat < physio.fat_floor_g(p):
            v.append((level_for("fat_floor_g"), f"{label}: fat {fat:.0f} g under the "
                               f"{physio.fat_floor_g(p)} g floor. That floor is "
                               f"0.6 g/kg, for which there is no identifiable "
                               f"source; published guidance is a share of "
                               f"energy, not grams per kilogram."))
        if fib < physio.fibre_target_g(kcal) - physio.FIBRE_TOLERANCE_G:
            v.append(("floor", f"{label}: fibre {fib:.0f} g under the "
                               f"{physio.fibre_target_g(kcal)} g target."))
        if abs(prot * 4 + fat * 9 + carb * 4 - kcal) > 25:
            v.append(("energy", f"{label}: macros do not sum to the calorie total."))
        ok, reached, need, d = physio.distribution_ok(per, p)
        if not ok:
            v.append(("distribution", f"{label}: only {reached} sittings reach the "
                                      f"{d} g dose, need {need}."))

    # loss rate is judged on the weekly average, because the activity factor
    # already averages the training days in
    tr = day_totals["training day"][0]
    rs = day_totals.get("rest day", [tr])[0]
    n_train = p["days"]
    weekly = (tr * n_train + rs * (7 - n_train)) / 7
    if acts and any(g["want"] == "endurance" for g in p.get("goals", [])):
        mins = physio.aerobic_minutes(p, acts)
        if mins < physio.AEROBIC_FLOOR_MIN:
            v.append(("floor", f"An endurance goal with {mins} aerobic minutes "
                               f"a week, under the {physio.AEROBIC_FLOOR_MIN} "
                               f"minute public-health minimum."))
    if any(g["want"] == "fat_loss" for g in p.get("goals", [])) and weekly >= t_:
        v.append(("floor", f"A fat loss goal, and the plan feeds {weekly:.0f} "
                           f"calories against maintenance of {t_:.0f}. That is a "
                           f"surplus. The goal was accepted and nothing in the "
                           f"plan acts on it."))
    # Energy availability, evaluated at both ends of the fat-free-mass error
    # bar rather than at the point estimate alone.
    #
    # A leaner estimate means more fat-free mass to divide by, so the harsh end
    # of the verdict comes from the HIGH end of the mass band. Three outcomes:
    # clear at both ends and nothing is said; broken at both ends and the
    # breach survives the estimate; straddling, and the engine has not found
    # anything -- it has found that it cannot tell.
    #
    # Whether a robust breach blocks depends on who is reading. The floor was
    # measured on 29 sedentary, regularly menstruating women over five days,
    # against luteinising hormone pulsatility. For a woman that is the
    # population it came from, and it blocks. For a man no equivalent threshold
    # has ever been established, so it is reported and not enforced. That
    # distinction lives in evidence.py under EA_FLOOR, and it is the reason the
    # population field is recorded at all.
    ea, ffm = physio.energy_availability(p, weekly)
    cost = physio.training_cost_kcal(p)
    ffm_lo, ffm_hi = physio.fat_free_mass_band(p)
    worst = round((weekly - cost) / ffm_hi, 1)
    best = round((weekly - cost) / ffm_lo, 1)
    floor = physio.EA_FLOOR
    if worst < floor:
        in_population = p.get("sex") == "f"
        err = physio.RFM_PRECISION_POINTS["f" if in_population else "m"]
        if best < floor:
            v.append(("floor" if in_population else level_for("EA_FLOOR"),
                      f"Energy availability is under the {floor} floor at both "
                      f"ends of the estimate: {worst} at {ffm_hi} kg of "
                      f"fat-free mass and {best} at {ffm_lo} kg (point "
                      f"estimate {ea} at {ffm} kg). Raise calories or train "
                      f"less."
                      + ("" if in_population else
                         " Reported rather than enforced: this floor was "
                         "measured in sedentary women and no equivalent has "
                         "been established in men.")))
        else:
            v.append(("flag",
                      f"Energy availability {worst} to {best} kcal per kg of "
                      f"fat-free mass a day straddles the {floor} floor: under "
                      f"it if fat-free mass is {ffm_hi} kg, over it if "
                      f"{ffm_lo} kg. The estimate carries {err} percentage "
                      f"points of error, which is wider than the question. A "
                      f"body-composition measurement would settle it; this "
                      f"engine cannot."))
    wk = (t_ - weekly) * 7 / 7700
    if wk > physio.max_weekly_loss_kg(p):
        v.append((level_for("max_weekly_loss_kg"),
                  f"Losing {wk:.2f} kg/week on the weekly average exceeds the "
                  f"{physio.max_weekly_loss_kg(p)} kg cap. The cap is 0.75 per "
                  f"cent of bodyweight, the midpoint of a recommended 0.5 to "
                  f"1.0 per cent range; the one trial behind it compared 0.7 "
                  f"against 1.4 with nothing in between."))
    kcal, prot, fat, carb, fib = day_totals["training day"]

    # ---- the floor day, which the document states calories and protein for
    if "floor_day" in plan:
        fl = [tuple(i) for i in plan["floor_day"]]
        ft = food_totals(fl, foods)
        if ft[1] < pf:
            v.append(("floor", f"The floor day gives {ft[1]:.0f} g protein, under "
                               f"the {pf} g floor. It is the day someone falls back "
                               f"on, so it is the last one that should miss."))
        pk, pp, _, _ = printed_totals(fl, foods)
        if abs(pk - ft[0]) > 1.5 or abs(pp - ft[1]) > 0.25:
            v.append(("energy", f"The floor day's printed items add to {pk} kcal / "
                                f"{pp:g} g protein, not the {ft[0]:.0f} / {ft[1]:.1f} "
                                f"the document states."))

    # ---- calendar
    # blocks.problems used to run here. It checked the calendar that
    # blocks.build had just constructed, against properties build guarantees by
    # construction, so it could not fire: a sweep of 10,416 profiles raised
    # nothing. Those invariants are now asserted in test_physio.Blocks over the
    # same sweep, where a change to build is caught at test time instead.
    # The calendar prints calories a reader compares against the day table, so
    # it is built from the printed total, not the raw one. They differ by a
    # calorie or two -- rounding each row then summing is not the same as
    # summing then rounding -- and the document was showing 2128 in the
    # calendar beside 2129 in the header.
    cal = blocks.calendar(p, units.printed_totals(
        [tuple(i) for its in days["training day"].values() for i in its],
        foods)[0], t_)

    # ---- claims
    lines = ([e["name"] for exs in plan["week"].values() for e in exs]
             + [n for items in plan["day"].values() for n, _ in items])
    for _, claim, line in myths.scan(lines):
        v.append(("refusal", f"Banned claim '{claim}' in: {line}"))

    # prot/carb/fib are not returned: day_totals already carries every one of
    # them per day, and the line that reprinted them said nothing the row above
    # had not already said.
    return v, dict(sets=sets, freq=freq, kcal=kcal, fat=fat,
                   in_deficit=in_deficit,
                   tdee=t_, cal=cal, loss=wk,
                   weekly=weekly, day_totals=day_totals)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--foods", default="data/foods-india-egg-dairy.json")
    ap.add_argument("--ingredients", default=INGREDIENTS)
    ap.add_argument("--exercises", default="data/exercises-home-gym.json")
    ap.add_argument("--activities", default="data/activities.json")
    ap.add_argument("--checkins", default=None,
                    help="weekly check-in file; defaults to the one named "
                         "after the profile, and an absent file is an empty "
                         "history rather than an error")
    a = ap.parse_args()

    p, plan = load(a.profile), load(a.plan)
    foods, _ing = load_foods(a.foods, a.ingredients)
    lib = {k: val for k, val in load(a.exercises).items() if not k.startswith("_")}
    acts = {k: val for k, val in load(a.activities).items() if not k.startswith("_")}

    history = checkin.load(a.checkins or checkin.default_path(a.profile))
    v, s = run(p, plan, foods, lib, acts, history)
    print(f"AUDIT -- {p['name']}\n")
    print(f"  TDEE {s['tdee']:.0f}   weekly average intake {s['weekly']:.0f}   "
          f"loss {s['loss']:.2f} kg/wk (cap {physio.max_weekly_loss_kg(p)})")
    for lbl, t in s["day_totals"].items():
        print(f"  {lbl:14} {t[0]:>5.0f} kcal  {t[1]:>5.1f} g protein "
              f"({t[1]/p['kg']:.2f} g/kg)  {t[2]:>4.0f} F  {t[3]:>4.0f} C  {t[4]:>4.1f} fibre")
    print(f"  weekly sets: " + "  ".join(
        f"{m} {n:.0f}" for m, n in sorted(s["sets"].items(), key=lambda x: -x[1])))
    for line in checkin.lines(history):
        print(f"  {line}")
    print()
    if not v:
        print("PASS  no violations")
        sys.exit(0)
    for k in PRECEDENCE:
        for kk, m in [x for x in v if x[0] == k]:
            print(f"{severity.group(kk):<8} {kk.upper():<13} {m}")
    code = severity.exit_code([k for k, _ in v])
    print()
    print(severity.VERDICT[code])
    sys.exit(code)


if __name__ == "__main__":
    main()
