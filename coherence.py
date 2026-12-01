"""
Whether a plan is doable, not just whether its numbers are legal.

Both halves of this file come from the same discovery. The diet engine could
assemble "3 boiled eggs, 2 roti, 1 raw salad" and call it breakfast, because it
only checked macros: roti is a carrier and needs something wet, and nothing in
the rules knew that. The training engine has the identical blind spot -- it can
assemble a day that hits 20 sets and cannot be performed, because it only
checks volume.

Everything culture- or gym-specific lives in the data files as roles, cuisines,
categories and equipment. This file knows the shapes only.
"""

import re
import evidence
import units

# ============================================================ MEALS

# carrier  needs something wet to be eaten with (roti, rice, bread)
# wet      can be eaten with a carrier (dal, sabji, curry, bhurji, curd)
# anchor   the protein centre
# side     eaten alongside; does not rescue a carrier
# drink    liquid; never rescues a carrier
# fruit    eaten alone or after
MEAL_ROLES = ("carrier", "wet", "anchor", "side", "drink", "fruit")


def check_roles(foods):
    """Every food must declare a role this module knows.

    MEAL_ROLES was declared and never read, so a typo'd role in a new food file
    would change meal behaviour silently -- which undercuts the whole "swap the
    data file, not the code" claim.
    """
    bad = {n: f.get("role") for n, f in foods.items()
           if f.get("role") not in MEAL_ROLES}
    if bad:
        raise ValueError(
            "unknown role in the food data: "
            + ", ".join(f"{n} declares '{r}'" for n, r in sorted(bad.items()))
            + f". Known roles: {', '.join(MEAL_ROLES)}.")
    return True


PER_SERVING_CLAIM = re.compile(
    r"\b\d+(\.\d+)?\s*(tsp|tbsp|teaspoon|tablespoon|cup|katori|bowl|scoop|serving)s?\b")


def check_composition(foods):
    """A per-gram food may not describe a per-serving quantity.

    Its macro vector is one gram, so a sentence like "pan tossed with 1 tsp oil"
    has nowhere to put the oil: the reader is told about fat the numbers do not
    carry. Written after paneer was found claiming a teaspoon of oil while
    sitting below plain paneer on fat. The check is over the data file, so it
    holds for any food file swapped in, not just this one.
    """
    bad = {}
    for n, f in foods.items():
        if f.get("unit") not in ("g", "ml"):
            continue
        m = PER_SERVING_CLAIM.search(f.get("made_of", "") or "")
        if m:
            bad[n] = m.group(0)
    if bad:
        raise ValueError(
            "a per-gram food describes a per-serving quantity, which its macro "
            "vector cannot carry: "
            + ", ".join(f"{n} says '{q}'" for n, q in sorted(bad.items()))
            + ". State the composition per unit, or give the food a serving unit.")
    return True


def meal_problems(items, foods):
    out = []
    roles = [foods[n]["role"] for n, _ in items]
    names = [n for n, _ in items]

    if "carrier" in roles and "wet" not in roles:
        carriers = [n for n, _ in items if foods[n]["role"] == "carrier"]
        out.append(("coherence", f"{', '.join(carriers)} with nothing wet to eat "
                    f"it with. Add a dal, sabji, curry, bhurji or curd, or drop "
                    f"the carrier."))

    sets_ = [set(foods[n]["cuisine"]) for n, _ in items if foods[n]["cuisine"]]
    if len(sets_) > 1 and not set.intersection(*sets_):
        out.append(("coherence", f"{', '.join(names)} do not belong on one plate."))

    scores = [foods[n]["palatability"] for n, _ in items]
    if scores and sum(scores) / len(scores) < 2.5:
        out.append(("palatability",
                    f"Average palatability {sum(scores)/len(scores):.1f} of 5. "
                    f"This will not survive the length of the programme."))
    return out


# ============================================================ SESSIONS

# The training analogue of "roti with nothing wet". A day can be volume-legal
# and undoable.
# How many exercises one session may hold before it is worth saying something.
#
# No identifiable source, and evidence.py says so. It is a practicality
# judgement about setup and transition time, which the per-set time model does
# not price at all, so it reports and never blocks.
MAX_EXERCISES_PER_SESSION = 6


def session_problems(exercises, lib, equipment, minutes):
    """exercises: [{name, sets, reps}] in the order they will be performed.
    lib: name -> {pattern, equipment, load_class, category}
    equipment: what this gym actually has.

    An exercise the library does not know used to raise KeyError and take the
    whole audit down. Silence and a traceback are the same failure: the person
    learns nothing about the exercise. It is now a refusal with a name in it.
    """
    out = []
    unknown = [e["name"] for e in exercises if e["name"] not in lib]
    for n in unknown:
        out.append(("refusal", f"'{n}' is not in the exercise library, so nothing "
                    f"could be checked about it -- not the equipment it needs, "
                    f"not whether an injury rules it out. Add it to the library "
                    f"or replace it."))
    exercises = [e for e in exercises if e["name"] in lib]
    names = [e["name"] for e in exercises]

    # 1. Equipment the gym does not have. The training version of assuming an
    #    ambient temperature: never guess what is in the room.
    for n in names:
        need = lib[n]["equipment"]
        if need and need not in equipment:
            out.append(("refusal", f"{n} needs {need}, which this gym does not "
                        f"have. Substitute it or remove it."))

    # 2. Two heavy compounds back to back. Volume-legal, performance-destroying.
    heavy = [i for i, n in enumerate(names) if lib[n]["load_class"] == "heavy"]
    for a, b in zip(heavy, heavy[1:]):
        if b == a + 1:
            out.append(("coherence", f"{names[a]} immediately before {names[b]}. "
                        f"Two heavy compounds back to back means the second is "
                        f"trained fatigued. Put an isolation exercise between "
                        f"them or move one to another day."))

    # 3. Isolation before the compound that uses it.
    for i, n in enumerate(names):
        if lib[n]["load_class"] != "isolation":
            continue
        later = [m for m in names[i+1:] if lib[n]["pattern"] in lib[m].get("uses", [])]
        if later:
            out.append(("coherence", f"{n} before {later[0]}. Pre-fatiguing the "
                        f"smaller muscle caps the load on the bigger lift. Put "
                        f"{n} after it."))

    # 4. One station, two exercises, no way to run them without waiting.
    stations = {}
    for n in names:
        st = lib[n]["equipment"]
        if st:
            stations.setdefault(st, []).append(n)
    for st, users in stations.items():
        if len(users) > 3:
            out.append(("coherence", f"{len(users)} exercises on the one {st} in a single "
                        f"session: {', '.join(users)}. In a shared gym this is "
                        f"where the session overruns."))

    # 5. Too many exercises, whatever the set count says.
    #
    # The time model prices SETS: seconds per set, with a discount for sets run
    # alternately. It prices no stations. So a session of eight exercises and a
    # session of five come out at the same minutes if the sets match, and in a
    # real gym they do not: every extra station is a walk, a setup, a plate
    # change and, in a shared gym, a wait, and none of that is in the
    # arithmetic. A plan of eight exercises inside seventy minutes passed the
    # audit with nothing said, and it was not practical.
    if len(names) > MAX_EXERCISES_PER_SESSION:
        out.append(("coherence", f"{len(names)} exercises in one session, "
                    f"against {MAX_EXERCISES_PER_SESSION}. The time estimate "
                    f"counts sets and not stations, so it does not see the "
                    f"walking, the setting up and the waiting that each extra "
                    f"exercise adds. Combine two that train the same pattern, "
                    f"or move one to another day."))

    # 6. Enjoyment. A session someone dreads is a session they skip, which is
    #    the same defect class as a meal nobody wants to eat.
    scores = [lib[n].get("tolerability", 3) for n in names]
    if scores and sum(scores) / len(scores) < 2.5:
        out.append(("palatability", f"Average tolerability {sum(scores)/len(scores):.1f} "
                    f"of 5. Adherence, not physiology, will end this."))
    return out


# ============================================================ CLUSTERING


# Tags that carry a nutrient load worth spreading across the day. A tag not
# listed here is descriptive (perishable, vitamin_c) and says nothing about
# concentration.
NUTRIENT_CLASSES = ("dairy", "egg", "legume", "nut", "grain")


# Protein-bearing tags. A food tagged with one of these and carrying real
# protein is a protein source, and the person said which sources are allowed.
PROTEIN_TAGS = ("egg", "dairy", "legume", "nut", "meat", "fish", "soy",
                "yeast")   # a yeast or fungal isolate is its own source, and a
                           # vegan who avoids it is not covered by any of the others
PROTEIN_G_THRESHOLD = 3.0


MIN_TOP_REPS_65 = 6


def rep_range_problems(week, age):
    """From 65, no exercise may be prescribed in a near-maximal rep range.

    This was briefly demoted to a flag, on the reading that the NSCA position
    statement's strength range for older adults starts at exactly six reps, so
    asking for at least six was stricter than the guideline. That reading
    confused the two ends of the range. `_top_rep` returns the LARGEST number
    in the rep string, so "6-12" gives twelve and never fires, and the rule
    only ever fired on a prescription sitting entirely at or below five -- below
    the guideline, not above it. It was aligned with the NSCA statement the
    whole time. Restored to a refusal.

    Absolute load cannot be checked: the engine never learns a working weight,
    and asking at intake is a guess from someone who has never lifted. The rep
    range is the proxy it does hold. A set of 3 is near-maximal whatever is on
    the bar, and setting every range in the shipped plan to 3-5 changed the
    audit output by not one line.
    """
    if age < 65:
        return []
    out = []
    for day, exs in week.items():
        for e in exs:
            top = _top_rep(e.get("reps", ""))
            if top is not None and top < MIN_TOP_REPS_65:
                out.append((evidence.level_for("MIN_TOP_REPS_65"),
                            f"{day}, {e['name']}: {e['reps']} is a "
                            f"near-maximal range. From 65 the top of the "
                            f"range must be at least {MIN_TOP_REPS_65} reps. "
                            f"The number has no source behind it and is "
                            f"enforced as a precaution: a range topping out "
                            f"below six sits below the NSCA position "
                            f"statement's own strength range for older "
                            f"adults, and injuries in older lifters associate "
                            f"with repeated heavy loaded work."))
    return out


def _top_rep(reps):
    """The largest plain number in a rep string. None if there is not one."""
    nums = [int(x) for x in re.findall(r"\d+", str(reps))]
    return max(nums) if nums else None


def supplement_problems(plan, foods):
    """A supplement that is also a food is served once and printed once.

    The supplements table used to be hand-written prose while the meals were
    data, and nothing compared them, so a plan printed "2 scoops whey in
    water" at 08:00 and "Whey protein, 1 scoop" in the supplements table of
    the same document. A reader checking one against the other found the plan
    contradicting itself with no way to know which was right.

    Two earlier versions of this check tried to pair the prose row with the
    food by name. The first required one name to contain the other, and failed
    on the exact pair it was written for -- "whey in water" against "whey
    protein". The second matched on a shared distinctive word, and died
    silently when the row was renamed "Protein powder": both of those words
    were on the too-common list, so the row had no distinctive word left and
    matched nothing. A check that depends on the wording of the thing it is
    checking is not a check.

    So the link is declared, not guessed. A food that is a supplement says so
    (`"supplement": true`), a supplements row names the food it is
    (`"food": "whey in water"`), and the dose is printed from the quantity the
    meals actually give. A disagreement is no longer caught after the fact; it
    has nowhere to live.
    """
    out = []
    served = {}
    for label, slot, n, q in _every_serving(plan):
        if n in foods and foods[n].get("supplement"):
            served.setdefault(n, []).append((label, slot, q))

    declared = {}
    for s in plan.get("supplements", []):
        f = s.get("food")
        if not f:
            continue
        declared.setdefault(f, []).append(s)
        if f not in foods:
            out.append(("coherence", f"The supplements table says {s['item']} "
                                     f"is the food {f!r}, and there is no such "
                                     f"food."))
        elif f not in served:
            out.append(("coherence", f"The supplements table says {s['item']} "
                                     f"is {f!r}, and no day of the plan serves "
                                     f"it. The dose has nothing to come from."))
        if "dose" in s:
            out.append(("coherence", f"The supplements row {s['item']} names a "
                                     f"food and also writes its own dose. The "
                                     f"dose is printed from what the meals "
                                     f"give; a second copy can only disagree "
                                     f"with it."))

    for n, uses in served.items():
        rows = declared.get(n, [])
        if not rows:
            out.append(("coherence", f"The plan serves {n!r}, which is a "
                                     f"supplement, and no supplements row "
                                     f"names it. It is dosed in the meals and "
                                     f"absent from the table a reader checks."))
        elif len(rows) > 1:
            out.append(("coherence", f"{len(rows)} supplements rows name {n!r}: "
                                     + ", ".join(r["item"] for r in rows)
                                     + ". One food, one row."))
        qs = {q for _, _, q in uses}
        if len(qs) > 1:
            out.append(("coherence", f"{n!r} is served in {len(qs)} different "
                                     f"amounts -- "
                                     + "; ".join(f"{units.amount(n, q, foods[n])} "
                                                f"on the {lb} at {sl}"
                                                for lb, sl, q in uses)
                                     + ". The supplements table can print one "
                                       "dose, so the plan has to state one."))
    return out


def supplement_dose(plan, foods, row):
    """The dose to print for a supplements row, or None if it writes its own.

    Taken from the meals, so the table and the meals cannot drift apart.
    """
    f = row.get("food")
    if not f:
        return None
    for _, _, n, q in _every_serving(plan):
        if n == f:
            return units.dose(q, foods[n])
    return None


def _every_serving(plan):
    """(day label, slot label, food, quantity) for every serving in the plan.

    Slot-keyed days and the flat floor day are both flattened here, so a check
    written against this sees all of them and cannot miss one by forgetting a
    key. An earlier version of supplement_problems read only `day` and
    `day_rest`, and the floor day at the bottom of the same document went out
    saying a different dose.
    """
    for label, key in (("training day", "day"), ("rest day", "day_rest")):
        for slot, items in (plan.get(key) or {}).items():
            for n, q in items:
                yield label, slot, n, q
    for n, q in (plan.get("floor_day") or []):
        yield "floor day", "the floor day", n, q


# A swap is only a swap if the two sides are close. 15 per cent of the original
# is the line: past that the reader is being told to eat a different amount of
# food, not a different food.
SWAP_TOLERANCE = 0.15


def swap_problems(plan, foods):
    """A stated swap must actually be one.

    People describe their food with alternatives in it: paneer at dinner most
    nights, eggs when there is no paneer. That belongs in the document, and the
    moment it is written as prose it can drift from the numbers -- which is
    exactly what the supplements table did. So a swap is data: the food and
    quantity it replaces, and the items that replace it. The document computes
    both sides, and this refuses the pair if they are not interchangeable.
    """
    out = []
    for s in plan.get("swaps", []):
        name, qty = s["food"], s["qty"]
        if name not in foods:
            out.append(("coherence", f"A swap names the food {name!r}, which "
                                     f"does not exist."))
            continue
        if not any(n == name for _, _, n, _ in _every_serving(plan)):
            out.append(("coherence", f"A swap replaces {name!r} and no day of "
                                     f"the plan serves it."))
        a = [qty * v for v in foods[name]["per"]]
        b = [0.0] * 5
        for n, q in s["with"]:
            if n not in foods:
                out.append(("coherence", f"A swap offers {n!r}, which does not "
                                         f"exist."))
                break
            for i, v in enumerate(foods[n]["per"]):
                b[i] += q * v
        else:
            swapped = units.join_words(
                [units.amount(n, q, foods[n]) for n, q in s["with"]])
            # Some foods cannot be swapped on both axes. Paneer costs about 16
            # calories per gram of protein and an egg pair about 9, so no number
            # of eggs matches 80 g of paneer on calories and protein at once.
            # A swap may say which axis it holds; the document then prints both
            # figures and names the one that moves, instead of implying that
            # the two are interchangeable.
            axis = s.get("matches")
            if axis == "protein":
                if a[1] and abs(b[1] - a[1]) / a[1] > SWAP_TOLERANCE:
                    out.append(("coherence",
                        f"The swap says it matches on protein and does not: "
                        f"{units.amount(name, qty, foods[name])} gives "
                        f"{a[1]:.1f} g and {swapped} gives {b[1]:.1f} g."))
                continue
            if axis == "calories":
                if a[0] and abs(b[0] - a[0]) / a[0] > SWAP_TOLERANCE:
                    out.append(("coherence",
                        f"The swap says it matches on calories and does not: "
                        f"{a[0]:.0f} against {b[0]:.0f}."))
                continue
            if axis is not None:
                out.append(("coherence", f"A swap says it matches on {axis!r}, "
                                         f"which is not 'calories' or 'protein'."))
                continue
            if a[0] and abs(b[0] - a[0]) / a[0] > SWAP_TOLERANCE:
                out.append(("coherence",
                    f"The swap offers {units.amount(name, qty, foods[name])} "
                    f"at {a[0]:.0f} calories for {swapped} at {b[0]:.0f}. That is "
                    f"a different amount of food, not a different food."))
            # Calories alone were checked, and that let through a swap offering
            # 80 g of paneer at 14.6 g of protein for eggs at 26.1 g -- within
            # 2 per cent on calories and 78 per cent out on protein. A swap that
            # holds the calorie target and rewrites the macros is not a swap.
            elif a[1] and abs(b[1] - a[1]) / a[1] > SWAP_TOLERANCE:
                out.append(("coherence",
                    f"The swap matches on calories and not on protein: "
                    f"{units.amount(name, qty, foods[name])} gives {a[1]:.1f} g "
                    f"and {swapped} gives {b[1]:.1f} g. Pick an amount that "
                    f"matches both, or the day's protein moves whenever the "
                    f"swap is used."))
    return out


def pair_problems(day, exercises):
    """An alternated exercise must name a partner that is in the same session.

    `pair` carries the partner's NAME, and the document prints it: "lateral
    raise (alternate with standing calf raise)". Setting it to `true` instead
    put the line "cable triceps pushdown (alternate with True)" into a finished
    plan, and nothing objected -- not the audit, not the document checker. The
    field was read for its truthiness everywhere that mattered and for its
    value only at the point of printing.
    """
    out = []
    names = {e["name"] for e in exercises}
    for e in exercises:
        pr = e.get("pair")
        if not pr:
            continue
        if not isinstance(pr, str):
            out.append(("coherence", f"{e['name']} is marked as alternated with "
                                     f"{pr!r}, which is not the name of an "
                                     f"exercise. `pair` carries the partner's "
                                     f"name, and the document prints it."))
        elif pr not in names:
            out.append(("coherence", f"{e['name']} is alternated with {pr!r}, "
                                     f"which is not in {day}."))
        elif pr == e["name"]:
            out.append(("coherence", f"{e['name']} is alternated with itself."))
    return out


def source_problems(day, foods, allowed):
    """A food from a protein source the person ruled out.

    `protein_sources` was a required intake field that no module read. A
    vegetarian's "no egg" was collected, the audit refused to run without it,
    and then nothing checked a single food against it. The tags needed to do
    the check were already on every food.
    """
    allowed = set(allowed or ())
    out = []
    for slot, items in day.items():
        for name, _ in items:
            f = foods[name]
            if f["per"][1] < PROTEIN_G_THRESHOLD:
                continue
            src = [t for t in f.get("tags", []) if t in PROTEIN_TAGS]
            if src and not (set(src) & allowed):
                out.append(("refusal", f"{slot}: {name} is {', '.join(src)}, "
                                       f"which is not in the protein sources "
                                       f"this person allows "
                                       f"({', '.join(sorted(allowed)) or 'none given'})."))
    return out


def occasion_problems(day, occasions):
    """The plan must not ask for more sittings a day than the person will eat.

    `eating_occasions` was the other required field nothing read.
    `distribution_ok` counts the plan's own slots, so it could never disagree
    with the plan. This compares the plan to what the person said.
    """
    if occasions is None:
        return []
    if len(day) > occasions:
        return [("palatability", f"The day has {len(day)} sittings but the "
                                 f"person said they will eat {occasions} times.")]
    return []


def clustering_problems(day, foods):
    """One nutrient class bunched into a single sitting instead of spread.

    No threshold table and no new data: flag when a single meal holds more than
    half the day's items of one class. Scale-free, so it means the same thing
    for a three-meal day and a seven-meal day.

    It reports a fact it can verify -- three of the day's five dairy items are
    at dinner -- and does not claim that is harmful. The reason calcium is worth
    spreading, and what it does to iron absorption, is appendix material.
    """
    out = []
    for cls in NUTRIENT_CLASSES:
        per_meal = {slot: sum(1 for n, _ in items if cls in foods[n]["tags"])
                    for slot, items in day.items()}
        total = sum(per_meal.values())
        if total < 3:                      # too few to be bunched
            continue
        for slot, n in per_meal.items():
            if n > total / 2:
                out.append(("distribution",
                            f"{slot} holds {n} of the day's {total} {cls} items. "
                            f"Spreading them costs nothing and absorbs better; "
                            f"calcium and iron in particular saturate in one "
                            f"sitting."))
    return out
