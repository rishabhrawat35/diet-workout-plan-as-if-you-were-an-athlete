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


# Rounding allowances, not bounds. Named so they are visible and so
# test_evidence can insist they are classified; they exist because rounding a
# row then summing is not the same as summing then rounding.
PRINTED_KCAL_SLACK = 1.5
PRINTED_PROTEIN_SLACK_G = 0.25
# Removed: a day-level reconciliation of macros against the calorie total at 4,
# 9 and 4 calories a gram, raised at ENERGY severity, which blocked. Both sides
# were summed over the same foods by the same code, so the only thing that could
# ever make them differ was the Atwater factor each reference figure was
# computed with. It could not catch an authoring error and it did block a day
# that contained enough almonds, walnuts, peanuts, dates or tofu, where the
# obvious way to satisfy it was to take the food out. The check now lives in
# nutrition.energy_inconsistent, one ingredient at a time, where a disagreement
# means the table is wrong.
SESSION_GRACE_MIN = 5

level_for = evidence.level_for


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
    # Checked here rather than inside run(), so no caller can load a bad table
    # and not check it. A listed energy that does not follow from the listed
    # macros is a typo in the table, and every plan built on it is wrong by
    # that amount, so it raises the way check_activities does: nothing
    # downstream can be right about it.
    bad = nutrition.energy_inconsistent(ing)
    if bad:
        raise ValueError(
            "the ingredient table does not add up: "
            + "; ".join(f"{n} lists {k} calories per 100 g and its macros come "
                        f"to {c}" for n, k, c in bad)
            + ". One of the two figures is wrong in each case.")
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


def week_problems(p, week, lib, label="", full_volume=True):
    """Everything checkable about one training week.

    Returns (violations, weekly sets per muscle, weekly frequency per muscle,
    weekly sets per region, weekly sets per pattern).

    Extracted from run() so that plan["week"] and every entry in
    plan["week_overrides"] are checked by the same code. Before the extraction
    there was only one week to check, and the obvious way to add a second would
    have been to copy this -- which is how an engine ends up with two slightly
    different ideas of what a legal training week is.
    """
    v = []
    where = f"{label}, " if label else ""
    sets, freq, regions, patterns = {}, {}, {}, {}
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
            # A muscle a reader names is one bucket. For calves that covers
            # the gastrocnemius and the soleus, trained in different knee
            # positions, and for chest a part they can see the difference in,
            # so an exercise may declare which region of it the set lands on.
            spec = lib.get(e["name"], {})
            r = spec.get("region")
            if r:
                owner = physio.muscle_of_region(r)
                if owner is None:
                    v.append(("refusal", f"{where}{e['name']} declares the "
                                         f"region '{r}', which belongs to no "
                                         f"muscle this engine knows."))
                elif owner != m:
                    v.append(("refusal", f"{where}{day}: {e['name']} is "
                                         f"assigned to {m} and declares the "
                                         f"region '{r}', which belongs to "
                                         f"{owner}."))
                else:
                    regions[r] = regions.get(r, 0) + n
            pat = spec.get("pattern")
            if pat:
                patterns[pat] = patterns.get(pat, 0) + n

    v += [(k, f"{where}{m}") for k, m in
          coherence.rep_range_problems(week, p["age"])]

    lo, hi = physio.volume_bounds(p)
    pmin = physio.priority_min_sets(p)
    goals = physio.size_goals(p)
    for m in sorted(sets, key=lambda x: -sets[x]):
        pri = m in goals
        # The exemption's own rationale is that indirect volume from the
        # compound lifts makes a weekly MINIMUM meaningless for these muscles.
        # It was applied to the ceiling as well, and 40 direct sets of delts is
        # not an indirect-volume artefact: an adversarial review built exactly
        # that plan -- delts 40, core 36, triceps 30 against a ceiling of 22 --
        # and the engine passed it. The ceiling now applies to everything.
        if sets[m] > hi:
            v.append((level_for("volume_bounds"),
                      f"{where}{m} at {sets[m]:.1f} sets is past the {hi} set "
                      f"ceiling for this training age."))
        # The lower bound was computed and then never referred to again, so a
        # muscle at 7 sets against a floor of 10 passed in silence while the
        # appendix printed the floor to the reader. It reports rather than
        # blocks: too little volume makes a plan less effective, and unlike the
        # ceiling it hurts nobody.
        if m in FREQ_EXEMPT and not pri:
            continue
        if sets[m] < lo and full_volume:
            v.append((level_for("volume_lower_bound"),
                      f"{where}{m} at {sets[m]:.1f} sets is under the {lo} set "
                      f"lower bound, which is where the dose starts to work."))
        if freq[m] < 2 and pri and full_volume:
            v.append((level_for("volume_bounds"),
                      f"{where}{m} is a priority trained {freq[m]}x/week."))
    # A weekly minimum is a property of the full-volume week. An override is
    # one week of a reduced block -- a deload week is defined as half the sets,
    # so holding it to the priority minimum refused the single case the feature
    # was built for.
    # What a goal is allowed to name: a muscle the plan trains, or a region of
    # one. A goal naming neither is refused in run(), so the floor below skips
    # it rather than complaining twice about the same mistake.
    nameable = set(sets) | {r for m in sets for r in physio.regions_of(m)}
    if full_volume:
        for pr in goals:
            if pr not in nameable:
                continue
            # A goal may name a muscle or a region of one. Whichever it names
            # is where its sets are counted.
            got = regions[pr] if pr in regions else sets.get(pr, 0)
            if got < pmin:
                v.append((level_for("priority_min_sets"),
                          f"{where}{pr} is a priority with {got:.1f} "
                          f"sets/week, under the {pmin} floor."))

    # Opposing patterns, reported and never enforced. The reader who asked for
    # this said that building a calf is not only about the calf. The strong
    # form of that is unsupported and nothing here asserts it; one side of a
    # joint being ignored is still worth a sentence.
    # Balance is a property of the week's shape, which a reduced block shares
    # with the full-volume week it was reduced from. Checking both would say
    # the same thing twice with a different prefix.
    for left, right in (physio.BALANCE_PAIRS if full_volume else ()):
        a = sum(patterns.get(x, 0) for x in left)
        b = sum(patterns.get(x, 0) for x in right)
        if a == 0 and b == 0:
            continue
        names = ("/".join(left).replace("_", " "), "/".join(right).replace("_", " "))
        if b == 0 or a == 0:
            trained, empty = (names[0], names[1]) if b == 0 else (names[1], names[0])
            v.append((level_for("BALANCE_BAND"),
                      f"{where}{trained} gets {max(a, b):.0f} sets a week and "
                      f"{empty} gets none. One side of the joint is not being "
                      f"trained at all."))
        elif max(a, b) / min(a, b) > physio.BALANCE_BAND:
            v.append((level_for("BALANCE_BAND"),
                      f"{where}{names[0]} {a:.0f} sets against {names[1]} "
                      f"{b:.0f}, more than {physio.BALANCE_BAND:g} to 1 apart."))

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
        if mins > p["minutes"] + SESSION_GRACE_MIN:
            v.append((level_for("SEC_PER_SET"),
                      f"{where}{day} needs ~{mins:.0f} min against a "
                      f"{p['minutes']} min budget ({n} sets at "
                      f"{physio.sec_per_set(p)} s, a figure with no source "
                      f"behind it)."))
    return v, sets, freq, regions, patterns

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
    # check_goals validates `want` and never validated `of`. So a reader who
    # wrote "arms" or "abs" got a violation about a muscle that does not exist,
    # and -- worse, once the volume exemption started keying on goals -- the
    # muscles they meant stayed exempt.
    #
    # The two goal kinds name different things, which the first version of this
    # check got wrong and a shipped example immediately caught: a `size` goal
    # names a muscle, a `strength` goal names a lift. Validating a lift against
    # the muscle list refused example-d for wanting a bigger leg press.
    muscles = {e["muscle"] for exs in plan["week"].values() for e in exs}
    muscles |= {s for exs in plan["week"].values() for e in exs
                for s in e.get("also", [])}
    lifts = {e["name"] for exs in plan["week"].values() for e in exs}
    for g in p.get("goals", []):
        of, want = g.get("of"), g.get("want")
        if not of:
            continue
        # A size goal may name a muscle or a region of one.
        known_regions = {r for m in muscles for r in physio.regions_of(m)}
        if want == "size" and of not in muscles and of not in known_regions:
            v.append(("refusal", f"The goal asks for size in '{of}', which no "
                                 f"exercise in this plan trains. The plan's "
                                 f"muscles are: {', '.join(sorted(muscles))}. "
                                 f"Its regions are: "
                                 f"{', '.join(sorted(known_regions)) or 'none'}."))
        elif want == "strength" and of not in lifts:
            v.append(("refusal", f"The goal asks for strength in '{of}', which "
                                 f"this plan does not contain. The plan's "
                                 f"exercises are: {', '.join(sorted(lifts))}."))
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
    wv, sets, freq, regions, patterns = week_problems(p, plan["week"], lib)
    v += wv
    for kind, week in (plan.get("week_overrides") or {}).items():
        if kind not in blocks.BLOCK_INSTRUCTION:
            v.append(("refusal", f"week_overrides names the block '{kind}', "
                                 f"which no block in the calendar is. The "
                                 f"kinds are: "
                                 f"{', '.join(sorted(blocks.BLOCK_INSTRUCTION))}."))
            continue
        ov, _, _, _, _ = week_problems(p, week, lib, label=f"{kind} week",
                                       full_volume=False)
        v += ov

    # A movement with no execution instruction cannot be written down properly.
    # The sets-and-reps table says what to do and never how, so a plan that
    # caps the depth of a leg press for a knee had nowhere to say so. The
    # instruction lives on the movement in the library, which is why this is a
    # data error rather than an authoring one.
    silent = sorted({e["name"] for exs in plan["week"].values() for e in exs
                     if not lib.get(e["name"], {}).get("how")})
    if silent:
        v.append(("refusal", "No execution instruction for: "
                             + ", ".join(silent)
                             + ". Add a 'how' to each in the exercise library, "
                               "saying the range, tempo or depth that a sets "
                               "and reps table cannot say."))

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
            cap = (limit if chilled or "cooked_rice" not in tags
                   else min(limit, physio.RICE_HOLD_LIMIT_H))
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
            if (abs(pk - t[0]) > PRINTED_KCAL_SLACK
                    or abs(pp - t[1]) > PRINTED_PROTEIN_SLACK_G):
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
            v.append((level_for("protein_target_g"),
                      f"{label}: protein {prot:.0f} g under the {pf} g floor."))
        if fat < physio.fat_floor_g(p):
            v.append((level_for("fat_floor_g"), f"{label}: fat {fat:.0f} g under the "
                               f"{physio.fat_floor_g(p)} g floor. That floor is "
                               f"0.6 g/kg, for which there is no identifiable "
                               f"source; published guidance is a share of "
                               f"energy, not grams per kilogram."))
        if fib < physio.fibre_target_g(kcal) - physio.FIBRE_TOLERANCE_G:
            v.append((level_for("fibre_target_g"),
                      f"{label}: fibre {fib:.0f} g under the "
                      f"{physio.fibre_target_g(kcal)} g target."))
        ok, reached, need, d = physio.distribution_ok(per, p)
        if not ok:
            v.append((level_for("distribution_ok"),
                      f"{label}: only {reached} sittings reach the {d} g dose, "
                      f"need {need}."))

    # loss rate is judged on the weekly average, because the activity factor
    # already averages the training days in
    tr = day_totals["training day"][0]
    rs = day_totals.get("rest day", [tr])[0]
    n_train = p["days"]
    weekly = (tr * n_train + rs * (7 - n_train)) / 7
    if acts and any(g["want"] == "endurance" for g in p.get("goals", [])):
        mins = physio.aerobic_minutes(p, acts)
        if mins < physio.AEROBIC_FLOOR_MIN:
            v.append((level_for("AEROBIC_FLOOR_MIN"),
                      f"An endurance goal with {mins} aerobic minutes "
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
    # of the verdict comes from the HIGH end of the mass band. The bound is
    # judged at that end, because the precautionary end of a safety band is the
    # harsh end. An earlier version blocked only when BOTH ends breached and
    # flagged a straddle, which used the error bar to excuse the bound rather
    # than to widen it: a woman whose point estimate was under the floor got an
    # advisory where she had previously been refused.
    #
    # It also used to block for a woman and only report for a man, on the
    # grounds that the floor was established in women. That distinction is
    # gone. The population is worth telling the reader about -- 29 sedentary,
    # regularly menstruating women, five-day exposures, luteinising hormone
    # pulsatility as the outcome -- but "no equivalent threshold has been
    # established in men" is a reason to say so in the document, not a reason
    # to let a man eat 974 calories a day. It was also wrong on its own terms:
    # it counted a 72-year-old postmenopausal woman as inside a population
    # defined by regular menstruation.
    ea, ffm = physio.energy_availability(p, weekly)
    cost = physio.training_cost_kcal(p)
    ffm_lo, ffm_hi = physio.fat_free_mass_band(p)
    worst = round((weekly - cost) / ffm_hi, 1)
    best = round((weekly - cost) / ffm_lo, 1)
    floor = physio.ea_floor(p)
    if worst < floor:
        both = best < floor
        settled = ("at both ends of the estimate" if both else
                   "at the leaner end of the estimate and over it at the fatter")
        v.append((level_for("EA_FLOOR"),
                  f"Energy availability is under the {floor} floor {settled}: "
                  f"{worst} at {ffm_hi} kg of fat-free mass and {best} at "
                  f"{ffm_lo} kg (point estimate {ea} at {ffm} kg). Raise "
                  f"calories or train less."
                  + ("" if both else
                     " A body-composition measurement would settle which end "
                     "applies; this engine cannot, so it reads the leaner end.")))
    wk = (t_ - weekly) * 7 / physio.ENERGY_PER_KG_KCAL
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
        if (abs(pk - ft[0]) > PRINTED_KCAL_SLACK
                or abs(pp - ft[1]) > PRINTED_PROTEIN_SLACK_G):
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
    return v, dict(sets=sets, freq=freq, regions=regions, patterns=patterns,
                   kcal=kcal, fat=fat,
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
