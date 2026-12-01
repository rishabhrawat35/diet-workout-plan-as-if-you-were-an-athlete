#!/usr/bin/env python3
"""
Render the plan as one document.

Document rules, applied to every line of the body:
 1. Every instruction complete on its own. No shorthand, no "see rule 3".
 2. Every number carries its unit and what it refers to.
 3. No colour or symbol carrying meaning.
 4. No justification in the body. If the bench angle is 30 degrees, say so.
 5. Nothing that is not an instruction.
 6. No empty cells. If a column cannot be filled on every row, drop it.
 7. Lists and tables over paragraphs.

Reasoning, evidence and standing answers go to the appendix, so the body stays
something you can print and work from.
"""
import json, os, sys
import physio, blocks, myths, contract, units, ledger, coherence, nutrition
import evidence
from audit import load, load_foods, run, food_totals


def rest_day_diff(plan, foods):
    """What changes between the training day and the rest day, in sentences.

    This was a hand-written list in the plan file. Nothing kept it honest, so
    editing one day silently left the other day's description wrong.

    A food that leaves one slot and appears in another at the same quantity is
    one move, not a deletion and an unrelated addition.
    """
    def bare(name, q, food):
        """'the banana', not 'the 1 medium banana'."""
        s = units.amount(name, q, food)
        return s[2:] if s.startswith("1 ") else s

    train, rest = plan["day"], plan["day_rest"]
    dropped, added, out = {}, {}, []

    for slot in train:
        a = {n: q for n, q in train[slot]}
        b = {n: q for n, q in rest.get(slot, [])}
        for n, q in a.items():
            if n not in b:
                dropped[(n, q)] = slot
            elif b[n] != q:
                out.append(f"{slot}: {bare(n, q, foods[n])} becomes "
                           f"{bare(n, b[n], foods[n])}.")
    for slot in rest:
        a = {n: q for n, q in train.get(slot, [])}
        for n, q in rest[slot]:
            if n not in a:
                added[(n, q)] = slot

    for key in list(dropped):
        if key in added:
            n, q = key
            was, now = dropped[key].split(" ", 1)[0], added[key].split(" ", 1)[0]
            # Same clock time, different slot label: the sitting is the same one
            # under another name, so nothing moved. The first version printed
            # "Move the shake from 08:00 to 08:00", because the training day
            # calls that slot "after training" and the rest day calls it
            # "morning".
            if was != now:
                out.append(f"Move {units.amount(n, q, foods[n])} from {was} "
                           f"to {now}.")
            del dropped[key], added[key]
    for (n, q), slot in dropped.items():
        out.append(f"{slot}: drop the {bare(n, q, foods[n])}.")
    for (n, q), slot in added.items():
        out.append(f"{slot}: add {units.amount(n, q, foods[n])}.")
    return out or ["Nothing changes."]


def render(p, plan, foods, lib, ACTS=None, ing=None):
    # The ingredient table is what a derived food's figures were worked out
    # from, so the document needs it to say where each number came from.
    if ing is None:
        ing = nutrition.load_ingredients(
            os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "data/ingredients.json"))
    ACTS = ACTS or {}
    v, s = run(p, plan, foods, lib, ACTS)
    L, emitted = [], set()
    w = L.append

    def mark(*concepts):
        """Record that this concept was actually written.

        The contract used to be handed a dict built one line before the check,
        so it could not fail. It now reads what the renderer emitted.
        """
        emitted.update(concepts)

    w(f"# {p['name']} — training and eating")
    w("")
    w(f"{p['kg']:.0f} kg | {p['cm']:.0f} cm | waist {p['waist_cm']:.0f} cm | "
      f"{p['days']} sessions a week | {p['minutes']} minutes each")
    w("")

    # ---------------- body
    mark("split", "exercises", "volume")
    w("## Every week")
    w("")
    w("| Day | Exercise | Sets | Reps |")
    w("|---|---|---|---|")
    for day, exs in plan["week"].items():
        for i, e in enumerate(exs):
            pair = f" (alternate with {e['pair']})" if e.get("pair") else ""
            w(f"| {day if i == 0 else ''} | {e['name']}{pair} | {e['sets']} | {e['reps']} |")
    w("")
    # The instruction belongs to the movement, not to one person's plan, so it
    # lives in the exercise library beside the pattern and the equipment. A
    # sets-and-reps table says what to do and never how, and for a movement
    # limited for an injury the how is the part that matters.
    mark("execution")
    w("## How to perform them")
    w("")
    w("| Exercise | How |")
    w("|---|---|")
    for name in sorted({e["name"] for exs in plan["week"].values() for e in exs}):
        w(f"| {name} | {lib[name]['how']} |")
    w("")
    mark("proximity")
    w(plan["proximity"])
    w("")
    mark("warmup")
    w(plan["warmup"])
    w("")
    mark("progression")
    w(plan["progression"])
    w("")

    w("Weekly sets: " + " | ".join(f"{m} {n:.0f}"
                                   for m, n in sorted(s["sets"].items(),
                                                      key=lambda x: -x[1])))
    w("")
    # Three of the muscles above are more than one muscle. Printing the total
    # alone hid a region with no sets in it at all.
    for muscle in sorted(physio.MUSCLE_REGIONS):
        rs = physio.regions_of(muscle)
        if not any(s["regions"].get(r) for r in rs):
            continue
        parts = " | ".join(f"{r} {s['regions'].get(r, 0):.0f}" for r in rs)
        w(f"Inside {muscle}: {parts}")
    w("")
    for left, right in physio.BALANCE_PAIRS:
        a = sum(s["patterns"].get(x, 0) for x in left)
        b = sum(s["patterns"].get(x, 0) for x in right)
        if a == 0 and b == 0:
            continue
        ln = "/".join(left).replace("_", " ")
        rn = "/".join(right).replace("_", " ")
        w(f"Opposing: {ln} {a:.0f} | {rn} {b:.0f}")
    w("")

    flat = [(n, q) for items in plan["day"].values() for n, q in items]
    tk, tp, tf, tc, tfb = units.printed_totals(flat, foods)
    mark("energy", "macros", "meals")
    w("## Every day you train")
    w("")
    w(f"{tk} calories | {tp:g} g protein | {tf:g} g fat | {tc} g carbohydrate | "
      f"{tfb:g} g fibre | {physio.fluid_ml(p)} ml water")
    mark("fibre_fluid")
    w("")
    w("| Time | Food |")
    w("|---|---|")
    for slot, items in plan["day"].items():
        # The composition goes in the body, not only the appendix. "1 serving
        # egg bhurji" does not say how many eggs, and a reader standing in a
        # kitchen cannot act on it. Rule 1 of this document: every instruction
        # complete on its own, no shorthand, nothing to look up elsewhere.
        w(f"| {slot} | " + ", ".join(units.with_composition(n, q, foods[n])
                                     for n, q in items) + " |")
        # A naming convention the plan author has to know about, so it is
        # stated in SKILL.md step 3 rather than only living here. A plan whose
        # slots are named differently fails the contract with no hint why.
        if "after training" in slot or "pre-training" in slot:
            mark("peri_workout")
    w("")

    # The rest day used to be a hand-written sentence that could contradict the
    # data. It is now derived from the two days, so it cannot go stale.
    mark("training_day")
    w("On days you do not train:")
    for line in rest_day_diff(plan, foods):
        w(f"- {line}")
    w("")
    w(f"Last caffeine of the day: {physio.caffeine_cutoff_h_before_bed(p)} hours "
      f"before you go to bed.")
    w("")
    # Only the foods this plan actually serves. The first version listed every
    # category in the data file, so a plan with no sabji in it still told the
    # reader to rotate their sabji -- the same mistake as the per-unit table,
    # which read the data file where it should have read the plan.
    served = {n for _, _, n, _ in coherence._every_serving(plan)}
    cats = [(n, f["category"]) for n, f in foods.items()
            if f.get("category") and n in served]
    if cats:
        w("Rotate freely within: " + "; ".join(
            f"{n} ({', '.join(c)})" for n, c in cats) + ".")
        w("")

    pf, pt = physio.protein_target_g(p, s["in_deficit"])
    mark("supplements")
    w("## Supplements")
    w("")
    w("| Item | Dose | When |")
    w("|---|---|---|")
    for s_ in plan["supplements"]:
        # A row that names a food is dosed from the meals, not from prose, so
        # the table and the plan cannot state different amounts.
        dose = coherence.supplement_dose(plan, foods, s_) or s_.get("dose")
        w(f"| {s_['item']} | {dose} | {s_['when']} |")
    w("")

    if plan.get("swaps"):
        w("If a food is not there:")
        w("")
        w("| Instead of | Eat | Calories | Protein | What moves |")
        w("|---|---|---|---|---|")
        for s_ in plan["swaps"]:
            a = units.macros(s_["qty"], foods[s_["food"]])
            b = [0.0] * 5
            for n, q in s_["with"]:
                for i, x in enumerate(units.macros(q, foods[n])):
                    b[i] += x
            axis = s_.get("matches")
            if axis == "protein":
                moves = f"{b[0]-a[0]:+.0f} calories"
            elif axis == "calories":
                moves = f"{b[1]-a[1]:+.1f} g protein"
            else:
                moves = "nothing worth noting"
            w(f"| {units.amount(s_['food'], s_['qty'], foods[s_['food']])} "
              f"| {units.join_words([units.amount(n, q, foods[n]) for n, q in s_['with']])} "
              f"| {a[0]:.0f} becomes {b[0]:.0f} | {a[1]:.1f} g becomes {b[1]:.1f} g "
              f"| {moves} |")
        w("")

    mark("blocks")
    w("## The 24 weeks")
    w("")
    w("| Weeks | Block | Calories a day | What to do in these weeks |")
    w("|---|---|---|---|")
    for b in s["cal"]:
        span = f"{b['from']}" if b['from'] == b['to'] else f"{b['from']}-{b['to']}"
        kind = b["kind"] + (" and diet break" if b.get("diet_break") else "")
        w(f"| {span} | {kind} | {b['kcal']} | "
          f"{blocks.BLOCK_INSTRUCTION[b['kind']]} |")
    w("")
    overrides = plan.get("week_overrides") or {}
    w("Find today's date against week 1 of your start, read that row, and do what "
      "the last column says. The training table above is the full-volume week: it "
      "is what a build week looks like.")
    if overrides:
        named = ", ".join(sorted(overrides))
        w("")
        w(f"These block kinds have their own training week, set out below, and "
          f"do not run the table above: {named}. Any block kind not named "
          f"there runs the table above with the last column applied on top.")
    else:
        w("")
        w("A reintroduction or deload week runs the same exercises with the "
          "last column applied on top. There is one training week in this "
          "plan and it is the one above.")
    w("")
    for kind in sorted(overrides):
        w(f"### The {kind} week")
        w("")
        w("| Day | Exercise | Sets | Reps |")
        w("|---|---|---|---|")
        for day, exs in overrides[kind].items():
            for e in exs:
                w(f"| {day} | {e['name']} | {e['sets']} | {e.get('reps', '-')} |")
        w("")
    lifts = physio.tracked_lifts(p, plan)
    w(f"Once a week, write down one line: the date, your weight, your waist at "
      f"the navel, how many of the {p['days']} planned sessions you did, and "
      f"the working weight you used on {' and '.join(lifts)}. That is the "
      f"whole record. Nothing here asks you to log a session or a meal.")
    w("")

    mark("goals")
    w("## What you said you are training for")
    w("")
    if not p.get("goals"):
        w("You named no goal. Everything below is the general plan: the floors, "
          "the safety limits and the volume bounds that apply to everyone. "
          "Nothing here was tightened for a goal, because none was given.")
    else:
        w("| Goal | What the engine did about it |")
        w("|---|---|")
        for g in p["goals"]:
            what = g["want"] + (f" ({g['of']})" if g.get("of") else "")
            w(f"| {what} | {physio.GOAL_EFFECT[g['want']]} |")
        w("")
        if physio.size_goals(p):
            tape, photo = physio.tape_and_photo(physio.size_goals(p))
            if tape:
                w(f"Measure {units.join_words(tape)} with a tape monthly, "
                  f"relaxed, same spot each time.")
            if photo:
                w(f"There is no tape measurement for "
                  f"{units.join_words(photo)}. Take a photograph instead, "
                  f"monthly, in the same light, from the same distance, in the "
                  f"same pose, wearing the same thing.")
            w("")
            w("Either way this is a readout and not a check: nothing in this "
              "plan is rejected for a part not growing, and a tape is worth "
              "about half a centimetre, which is more than a month of real "
              "change.")
    w("")

    mark("activity")
    w("## Outside the gym")
    w("")
    acts = p.get("activities") or []
    if not acts:
        w("You named nothing you do outside the gym. The calorie target is "
          "built from your step count and your job alone, so anything you add "
          "makes the deficit larger than this plan says.")
    else:
        w("In your order. The first is the one to protect; the last is the "
          "first to drop if the week will not hold.")
        w("")
        w("| Order | Activity | Each session | Times a week | Calories a day |")
        w("|---|---|---|---|---|")
        for i, a in enumerate(acts, 1):
            alib = ACTS.get(a["do"], {})
            one = {"activities": [a], "kg": p["kg"],
                   "measured_tdee_kcal": p.get("measured_tdee_kcal")}
            # Must follow the same rule as physio.activity_kcal, or the
            # document contradicts the number the audit used. It said
            # "already counted" beside a walk the audit had priced at 212.
            if alib.get("in_steps") and not p.get("measured_tdee_kcal"):
                cost = "already counted in your step total"
            elif p.get("measured_tdee_kcal") and a.get("already_measured"):
                cost = "already inside your measured maintenance"
            else:
                kc = physio.activity_kcal(one, ACTS) if ACTS else 0
                cost = f"{kc:.0f}"
            w(f"| {i} | {a['do']} | {a['minutes']} minutes | {a['times']} | "
              f"{cost} |")
        w("")
        mins = physio.aerobic_minutes(p, ACTS) if ACTS else 0
        w(f"Continuous aerobic minutes a week: {mins}. Stop-start sport is not "
          f"counted towards that number.")
    w("")

    mark("rest_day")
    w("## On a day with no gym session")
    w("")
    for line in plan.get("rest_day", [
            "Walk. The step count in your calorie target assumes you keep "
            "moving on these days.",
            "Do not add a gym session to make up for a missed one."]):
        w(f"- {line}")
    w("")
    w("These are instructions, not constraints the audit can check. Nothing "
      "here is rejected for a walk not taken, and the calorie target already "
      "assumes the steps you gave.")
    w("")

    mark("measurement")
    w("## Measure")
    w("")
    w("Everything here is weekly. One line a week is the whole record, and "
      "nothing in this plan asks you to log a session, a meal or a daily "
      "weight.")
    w("")
    w("| What | When | Do this when |")
    w("|---|---|---|")
    w(f"| Waist at the navel, before food | Once a week | Past "
      f"{physio.deficit_stop_waist_cm(p):g} cm is where this plan stops asking "
      f"for a deficit |")
    # Read against the rate this plan is aiming at, not against a fixed
    # number, and the step down stops at the intake floor. The fixed version
    # fired on a plan designed to lose 0.15 kg a week and then took the intake
    # below the floor printed two sections earlier in the same document.
    slow, fast = physio.rate_band_kg(s["loss"], physio.max_weekly_loss_kg(p))
    step_down = physio.rate_step_down_kcal(s["weekly"], p)
    if step_down:
        down = (f"Under {slow:g} kg a week across 3 weeks: remove "
                f"{step_down} calories")
    else:
        down = ("Under {:g} kg a week across 3 weeks: do not cut further, "
                "because this plan is already at the lowest intake it will "
                "allow. Add movement instead").format(slow)
    w(f"| Bodyweight, morning, before food | Once a week, the same morning "
      f"each week | {down}. Over {fast:g} kg a week: add "
      f"{physio.RATE_STEP_KCAL} |")
    lifts = physio.tracked_lifts(p, plan)
    w(f"| Working weight on {units.join_words(lifts)} | Once a week | Not "
      f"moving across 3 weeks you actually trained: check you are reaching the "
      f"top of the rep range before adding calories |")
    w("| Sessions done out of those planned | Once a week | Under four in five "
      "across 3 weeks: change nothing about the plan until that comes up |")
    w("| Hours slept, roughly | Once a week | Under 6.5 hours most nights for a "
      "week: shorten the block by one week and deload early |")
    w("")

    mark("bad_day", "substitution")
    w("## When the session does not happen")
    w("")
    for line in plan["bad_day"]:
        w(f"- {line}")
    w("")
    fl = plan["floor_day"]
    ft = food_totals([tuple(i) for i in fl], foods)
    w("If the day falls apart and you cannot cook or carry anything, eat this "
      "instead. It is the least that still counts as having eaten: "
      + ", ".join(units.amount(n, q, foods[n]) for n, q in fl)
      + f". That is {ft[0]:.0f} calories and {ft[1]:.0f} g protein.")
    w("")

    # ---------------- appendix
    w("---")
    w("")
    mark("appendix")
    w("# Appendix")
    w("")
    w("## Why this plan and not another")
    w("")
    w("Recorded as the engine decided, not written afterwards. Each entry names "
      "the rule that made the call so you can go and read it.")
    w("")
    for x in ledger.build(p, plan, tk, s["weekly"], s["in_deficit"], s["tdee"], v):
        if x.area == "Injuries":
            mark("contraindicated")
        if x.area == "Energy":
            # This used to key on the literal string "androgen" appearing in a
            # ledger entry, so rewording the hormone section broke the build.
            # The section it guards is the downside of the energy decision, so
            # it keys on the area that decision belongs to.
            mark("downside")
        if x.area == "Protein" and "sitting" in x.chose:
            mark("distribution")
        w(f"**{x.area}: {x.chose}**")
        w("")
        w(x.because)
        if x.rejected:
            w("")
            w(f"*{x.rejected}*")
        w("")
        w(f"Rule: `{x.rule}`")
        w("")

    w("## Every food, and what is in it")
    w("")
    w("Swap anything for something with the same numbers. The column adds up as printed.")
    w("")
    for label, day in (("Training day", plan["day"]), ("Rest day", plan["day_rest"])):
        w(f"**{label}**")
        w("")
        w("| Time | Food | kcal | Protein | Fat | Carbs |")
        w("|---|---|---|---|---|---|")
        dk = dp = df = dc = 0
        for slot, items in day.items():
            mk = mp = mf = mc = 0
            first = True
            for n, q in items:
                # Each cell shows the multiplication, not only its answer, so
                # the reader can check every figure against the per-unit table
                # below. The per-unit values printed there are the ones used
                # here, so multiplying what is shown reproduces what is shown.
                per = foods[n]["per"]
                m = units.macros(q, foods[n])
                k, p_, f_, c_ = round(m[0]), round(m[1], 1), round(m[2], 1), round(m[3])
                mk += k; mp = round(mp + p_, 1); mf = round(mf + f_, 1); mc += c_
                w(f"| {slot if first else ''} | {units.amount(n, q, foods[n])} "
                  f"| {units.working(q, per[0])} | {units.working(q, per[1], 1)} "
                  f"| {units.working(q, per[2], 1)} | {units.working(q, per[3])} |")
                first = False
            w(f"| | **{slot.split(' ', 1)[-1]} total** | **{mk}** | **{mp:g}** "
              f"| **{mf:g}** | **{mc}** |")
            dk += mk; dp = round(dp + mp, 1); df = round(df + mf, 1); dc += mc
        w(f"| | **Whole day** | **{dk}** | **{dp:g}** | **{df:g}** | **{dc}** |")
        w(f"| | Must be | see The 24 weeks | at least {pf} | at least "
          f"{physio.fat_floor_g(p)} | whatever is left |")
        w("")
    w(f"The protein and fat floors apply every day. The calorie number changes by "
      f"block, so read it from The 24 weeks table. Aim for {pt} g protein rather "
      f"than the {pf} g floor when the day allows it.")
    w("")

    mark("provenance")
    w("## Where each food's numbers come from")
    w("")
    w("One unit of each food, and the figure every row above was multiplied "
      "from. Multiply a line here by the quantity in the table above and you "
      "get the number printed there.")
    w("")
    w("| Food | One unit is | kcal | Protein | Fat | Carbs | Fibre |")
    w("|---|---|---|---|---|---|---|")
    # Every food the document prints, the floor day included. The first
    # version read day and day_rest only, so a food that appears just in the
    # floor day was listed in the plan with no per-unit figure anywhere -- the
    # same miss the supplements check made before coherence._every_serving
    # existed, which is why this reads from that one flattener.
    used = []
    for _, _, n, _ in coherence._every_serving(plan):
        if n not in used:
            used.append(n)
    for n in used:
        f = foods[n]
        k, p_, fa, c_, fb = f["per"]
        w(f"| {n} | 1 {f['unit']}, {nutrition.basis(f, ing)} | {k:g} | {p_:g} "
          f"| {fa:g} | {c_:g} | {fb:g} |")
    w("")
    w("A food is one of two kinds. A recipe food has its figures worked out "
      "from the weights above and the reference tables below, so there is no "
      "typed-in number to be wrong. A single item measured by the piece or "
      "read off a label states its figures and names where they came from.")
    w("")
    w("One figure here is not read off anything. The protein powder's label "
      "gives the scoop weight and the protein in it and not the calories, so "
      "the 8 g of each scoop that is not protein is priced as a typical "
      "isolate remainder. If that 8 g were all fat the scoop would be 195 "
      "calories instead of 146, and if it were all carbohydrate, 156. Ask for "
      "the calorie line on the tub and this number stops being an estimate.")
    w("")
    w("| Reference | Used for |")
    w("|---|---|")
    refs = {}
    for n in used:
        for s_ in nutrition.sources(foods[n], ing):
            refs.setdefault(s_, []).append(n)
    for s_, names in refs.items():
        w(f"| {s_} | {units.join_words(sorted(names))} |")
    w("")

    w("## Where the numbers come from")
    w("")
    # Shared with the ledger's Energy entry, so the two cannot disagree about
    # whether the formula was used.
    for line in ledger.maintenance_lines(p, s["tdee"]):
        w(f"- {line}")
    w(f"- Total daily requirement {s['tdee']:.0f} calories. Eating "
      f"{tk:.0f} is a deficit of {s['tdee']-tk:.0f} a day, which is "
      f"{s['loss']:.2f} kg a week against a cap of "
      f"{physio.max_weekly_loss_kg(p)} kg.")
    w(f"- Protein floor {pf} g and target {pt} g.")
    w(f"- Protein in one sitting saturates near {physio.dose_g(p)} g. Three "
      f"sittings clear it; the smaller feedings are not meant to.")
    w(f"- A set costs {physio.sec_per_set(p)} seconds in a shared gym. Two "
      f"exercises alternated cost {physio.PAIRED_FACTOR} of that each.")
    w(f"- Deload every {physio.deload_every_weeks(p)} weeks and a diet break at "
      f"week {physio.diet_break_due_weeks(p)}, both from age, training age and "
      f"sleep. The diet break is placed on a deload week so the easy training "
      f"week and the eating week are the same week.")
    w("")

    w("### Every threshold this engine applies, and where its number came from")
    w("")
    counts = evidence.tiers()
    unsourced = evidence.unsourced()
    w(f"This engine applies {len(evidence.RULES)} thresholds. "
      f"{counts.get('strong', 0)} rest on a measured quantity or on an "
      f"official recommendation. {counts.get('moderate', 0)} have a well "
      f"supported direction and a number that was chosen inside it. "
      f"{counts.get('weak', 0)} are rules of thumb, and {len(unsourced)} of "
      f"those have no identifiable source at all.")
    w("")
    w(f"Not all {len(evidence.RULES)} apply to you: a rule about pregnancy or "
      f"about being over 65 is listed here whether or not it could ever fire "
      f"for this plan. Each one says what it does.")
    w("")
    w("A threshold is enforced on its merits when its number is anchored in "
      "something and the quantity it is compared against is measured rather "
      "than estimated. A threshold whose number is thin is enforced anyway "
      "when being wrong would cost you your health and could not be undone by "
      "editing the plan next week, and in that case it says so rather than "
      "implying somebody measured it. Everything else is reported and left to "
      "you to weigh.")
    prec = evidence.precautionary()
    if prec:
        w("")
        w(f"{len(prec)} are enforced as precautions on thin numbers: "
          f"{', '.join(evidence.RULES[k]['label'].lower() for k in prec)}.")
    w("")
    for tier, heading in (("strong", "Measured, or an official recommendation"),
                          ("moderate", "Direction supported, number chosen"),
                          ("weak", "A rule of thumb")):
        rows = sorted(((k, r) for k, r in evidence.RULES.items()
                        if r["tier"] == tier), key=lambda kr: kr[1]["label"])
        if not rows:
            continue
        w(f"**{heading}.**")
        w("")
        for key, r in rows:
            w(f"- **{r['label']}** -- {evidence.role(key)}.")
            value = evidence.live_value(key, p)
            if value is not None:
                w(f"    - In force for you: {value}")
            else:
                w(f"    - No single number: {evidence.NO_SINGLE_VALUE[key]}")
            w(f"    - Source: {r['source']}")
            w(f"    - Measured on: {r['population']}")
            if r.get("note"):
                w(f"    - Note: {r['note']}")
        w("")

    mark("micronutrients")
    w("## What this diet does not supply")
    w("")
    w("These are properties of the foods chosen, worked out from what is on the "
      "plate. They are not enforced: nothing rejects a plan for being low in "
      "iron. Treat them as what to watch and what to ask a doctor about.")
    w("")
    tags = set()
    for items in plan["day"].values():
        for n, _ in items:
            tags.update(foods[n]["tags"])
    for k, m in physio.micronutrient_flags(tags):
        w(f"- {k}: {m}")
    w("")

    w("## Hormones")
    w("")
    for c, m in physio.hormone_factors(p, s["fat"], s["kcal"]):
        w(f"- [{c}] {m}")
    w("")

    w("## See a doctor about")
    w("")
    for m in physio.refer_out(p):
        w(f"- {m}")
    w("")

    w("## Claims you will hear, and whether they hold")
    w("")
    w("| Claim | Verdict | Confidence |")
    w("|---|---|---|")
    for claim, (conf, ans) in myths.relevant(p).items():
        w(f"| {claim} | {ans} | {conf} |")
    w("")

    mark("excluded")
    w("## Left out on purpose")
    w("")
    w("- Any food, supplement or timing that claims to remove fat from one part "
      "of the body. Fat distribution is genetic and hormonal.")
    w("- Any food or supplement that claims to grow one muscle. Nutrition is "
      "systemic; only training is regional.")
    w("- Testosterone support products. Nothing sold over the counter raises "
      "testosterone in a man whose level is normal.")
    w("- Fasted cardio, carbohydrate cycling and meal-timing windows. "
      "Practitioner consensus without evidence behind it.")
    w("")
    w("Muscle gain for a trained natural lifter runs about 1 to 2 kg a year. "
      "Regaining muscle you already had is faster. This programme is buying "
      "regain, not new tissue.")
    w("")

    contract.require({k: "written" for k in emitted})
    w(f"Checks passed: {len(v)} problems found. "
      f"{len(emitted)} of {len(contract.ALL)} required sections written.")
    return "\n".join(L)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--foods", default="data/foods-india-egg-dairy.json")
    ap.add_argument("--ingredients", default=load_foods and "data/ingredients.json")
    ap.add_argument("--exercises", default="data/exercises-home-gym.json")
    ap.add_argument("--activities", default="data/activities.json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    p, plan = load(a.profile), load(a.plan)
    foods, ing = load_foods(a.foods, a.ingredients)
    lib = {k: x for k, x in load(a.exercises).items() if k[0] != "_"}
    acts = {k: x for k, x in load(a.activities).items() if k[0] != "_"}
    with open(a.out, "w") as f:
        f.write(render(p, plan, foods, lib, acts, ing))
    print(f"written to {a.out}")
