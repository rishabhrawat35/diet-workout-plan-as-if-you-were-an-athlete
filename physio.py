"""
Physiology. Training and nutrition rules in one place, because they constrain
each other: a deficit changes recovery, recovery changes volume tolerance, and
volume changes the calorie floor.

Nothing here knows a cuisine, a region, a gym, or a meal count. Those live in
the data files and in the profile.
"""

# ==================================================== intake gate

REQUIRED = {
    # person
    "sex":              "biological sex; the BMR constant differs by 166 kcal",
    "age":              "years",
    "kg":               "bodyweight in kilograms",
    "cm":               "height in centimetres",
    "waist_cm":         "waist at the navel",
    "sleep_h":          "typical hours asleep",
    "training_age_yrs": "years of consistent resistance training",
    # training context
    "days":             "training days per week the person will actually do",
    "minutes":          "minutes available per session",
    "equipment":        "what the gym actually contains; never assume",
    "injuries":         "injury list, empty list if none",
    "goals":            "what the person is training for; [] if they say nothing",
    # eating context
    "ambient_c":        "daytime temperature where food will be held",
    "storage":          "none, insulated, insulated_gelpack or fridge",
    "hold_hours":       "hours between packing a meal and eating it",
    "protein_sources":  "allowed sources, e.g. egg, dairy, legume, soy, meat",
    "cooking_fat":      "measured, light, typical_home or heavy",
    "eating_occasions": "times a day the person will actually eat",
    "job":              "desk, shift, physical or travel",
    "steps":            "typical daily step count",
    "activities":       "everything other than the gym they can and will do, "
                        "best first; [] if nothing. An entry already happening "
                        "when measured_tdee_kcal was taken carries "
                        "already_measured: true",
    # ---- fields that change the programme and used to be optional.
    # Each of these was read with a silent default. `detrained` absent produced
    # the same calendar as false, so a deconditioned beginner got the full
    # programme from week 1 with no warning. `pregnant` and `postpartum_weeks`
    # absent meant PROCEED, which made two advertised refusals unreachable for
    # anyone who was never asked. `gym_traffic` absent assumed a shared gym,
    # which sets seconds per set and therefore whether a session fits.
    "detrained":        "has the person had a long break, or trained on and off",
    "gym_traffic":      "empty, shared or busy",
    "pregnant":         "true or false; never assume false",
    "menstrual_status": "cycling, irregular, absent_3_months_plus, "
                        "hormonal_contraception, perimenopausal or postmenopausal",
    "postpartum_weeks": "weeks since giving birth, or false if not recently",
}


# Profile keys the engine reads on purpose without gating them, each with the
# reason. The test below fails if a key is read and appears in neither REQUIRED
# nor here, and fails again if a REQUIRED key is read nowhere. Both halves have
# fired: `detrained` was read and ungated, so a deconditioned beginner silently
# got the full programme; `eating_occasions` and `protein_sources` were gated
# and read by nothing, so a vegetarian's answer was collected and ignored.
#
# This mirrors ledger.NARRATED / NOT_DECISIONS, which does the same job for
# functions. Every other enforcement in this engine fires on something the code
# can enumerate from itself. Profile keys were the one axis with no such check,
# which is why they were where the bugs were.
NOT_GATED = {
    "name": "a label for the document, not an input to any rule",
    "medically_cleared": "absent REFUSES at 65 and over, so absence is safe",
    "chest_tissue_unassessed": "absent omits one referral line and changes no number",
    "measured_tdee_kcal": "optional. Absent means use the formula, which is the "
                          "normal case; present means someone measured it and "
                          "the measurement wins",
}


class IntakeIncomplete(Exception):
    """Raised, never returned. A gate that only reports is not a gate."""


# Required only of female profiles. Asking a man to declare he is not pregnant
# is noise, and noise in an intake script is how questions stop being asked.
# Both were previously optional for everyone, which made two refusals the
# README advertises unreachable for any woman nobody thought to ask.
FEMALE_ONLY = ("pregnant", "postpartum_weeks", "menstrual_status")


def required_for(p):
    if p.get("sex") == "f":
        return REQUIRED
    return {k: v for k, v in REQUIRED.items() if k not in FEMALE_ONLY}


def missing_context(p):
    return [f"{k}: {why}" for k, why in required_for(p).items()
            if p.get(k) is None]


def require_context(p):
    miss = missing_context(p)
    if miss:
        raise IntakeIncomplete(
            "Cannot build a plan. Ask for these and do not guess:\n  "
            + "\n  ".join(miss))
    return True


# ==================================================== life stage

def life_stage_stop(p):
    age = p.get("age", 30)
    if age < 18:
        return ("Under 18. Growth plates, wide variation in maturation and "
                "different volume tolerance. Refer to a coach who works with "
                "adolescents.")
    if p.get("pregnant"):
        return ("Pregnant. Needs an obstetric clinician, not a generated plan.")
    # `false` means "has not recently given birth" and is a real answer. `None`
    # means nobody asked, and the gate refuses on that before this runs. A
    # number is weeks. Zero is not "not applicable" -- it is the most
    # vulnerable week there is, which is why the field needs a non-numeric no.
    pw = p.get("postpartum_weeks")
    if pw is not None and pw is not False and pw < 12:
        return ("Under 12 weeks postpartum. Needs pelvic floor and abdominal "
                "wall assessment before loading.")
    if age >= 65 and not p.get("medically_cleared"):
        return ("65 or over without recorded medical clearance. Get clearance, "
                "then set medically_cleared to true.")
    return None


# ==================================================== energy

def bmr(p):
    """Mifflin-St Jeor. The constant differs by sex; the first version of this
    engine used the male one for everyone, overestimating women by 166 kcal."""
    base = 10 * p["kg"] + 6.25 * p["cm"] - 5 * p["age"]
    return base + (5 if p.get("sex", "m") == "m" else -161)


def activity_factor(p):
    f = {"desk": 1.15, "shift": 1.25, "physical": 1.40, "travel": 1.20}.get(
        p.get("job", "desk"), 1.15)
    f += 0.06 * p.get("days", 3)
    f += 0.015 * max(0, (p.get("steps", 5000) - 4000) / 1000)
    return round(min(f, 1.95), 3)


def tdee(p, acts=None):
    """Maintenance calories. A measured figure beats the formula.

    `measured_tdee_kcal` is optional and overrides everything below when it is
    present. It exists because the formula was wrong by 17 per cent for a real
    person: five weeks of eating a known number produced a weight change in the
    opposite direction to the one predicted. An estimate a measurement has
    refuted is a claim this engine has no business repeating.

    Most of that error sits in `activity_factor`'s training-day term. At 0.06
    per training day it credits roughly 737 calories per session for someone
    training five times a week, against a real cost near 300 for an hour of
    resistance work. The term reproduces a standard activity-multiplier band,
    which bundles the general daytime activity of people who train that often.
    It is wrong for someone who trains hard and then sits still all day.

    To measure it: eat a known average for three weeks, take the fasted morning
    weight each day, read the seven-day average weekly, and divide the weight
    change by 7700 calories per kilogram. That number is worth more than
    anything computed here.

    A measurement already contains everything the person was doing while it was
    taken. So `activities` is always added on top, except for the entries marked
    `already_measured`, which the measurement already paid for and which are
    therefore priced at zero.

    The earlier rule was to delete those entries from the list. That was wrong,
    because the field does two jobs: it prices energy and it counts the weekly
    aerobic minutes against the public-health floor. Deleting a walk somebody
    still takes every day fixes the double-count and in the same edit reports
    their weekly aerobic minutes as zero. The flag separates
    the two: the entry stays, so it is still an instruction in the document and
    still counts towards the floor, and it costs nothing.

    Add something new and the measurement is not stale, because the new entry is
    unflagged and gets priced. Re-measure after three weeks if you want the
    simpler number.

    `acts` is the activity library. It defaults to None so every existing
    caller keeps working and gets no activity contribution.
    """
    base = (float(p["measured_tdee_kcal"]) if p.get("measured_tdee_kcal")
            else bmr(p) * activity_factor(p))
    return base + (activity_kcal(p, acts) if acts else 0.0)


COOKING_FAT_G = {"measured": 5, "light": 8, "typical_home": 12, "heavy": 18}


def cooking_fat_g(p):
    """Added fat that actually lands in one serving. The first version used the
    'measured' figure for a kitchen where nobody measures, and was 210 kcal a
    day light as a result."""
    return COOKING_FAT_G[p["cooking_fat"]]


# ==================================================== macros

def in_deficit(p, day_totals, tdee_kcal):
    """Whether the plan actually feeds less than the person burns.

    This was a profile field an author set by hand. The field and the plan's own
    arithmetic could disagree, and nothing compared them: example-b declared a
    deficit while its plan fed 2293 calories against a TDEE of 1795, and drew
    the deficit protein floor on a surplus. Derived, they cannot disagree.
    """
    tr = day_totals["training day"][0]
    rs = day_totals.get("rest day", [tr])[0]
    n = p["days"]
    return (tr * n + rs * (7 - n)) / 7 < tdee_kcal


def protein_target_g(p, deficit):
    """In an energy deficit the fat-free-mass response is linear to at least
    1.9 g/kg bodyweight with no plateau identified, and the effect is stronger
    for men and for interventions over four weeks.

    The step from age 60 is this engine's own conservative choice, not a
    sourced figure: the geriatric consensus recommendations (PROT-AGE 2013,
    ESPEN 2014) are 1.0 to 1.2 g/kg from age 65, which is far BELOW the floor
    already set here. It is kept because the direction is well supported and
    because removing it would lower a protective floor on the strength of the
    step size being unsourced, which is the wrong trade.
    """
    kg = p["kg"]
    floor = 1.9 if deficit else 1.6
    target = 2.1 if deficit else 1.8
    if p["age"] >= 60:
        floor += 0.2
        target += 0.2
    return round(floor * kg), round(target * kg)


def fat_floor_g(p):
    return round(0.6 * p["kg"])


def dose_g(p):
    """Protein in one sitting before the response saturates.

    0.4 g/kg, rising to 0.55 from 60. Both carry a margin over a measured
    central estimate, and that is the point of them.

    For a young adult the measured breakpoint is about 0.24 to 0.25 g/kg and
    0.4 is roughly two standard deviations above it. For an older adult the
    measured breakpoint is 0.40 plus or minus 0.19, so 0.55 is about mean plus
    0.8 standard deviations -- less margin than the younger reader gets, not
    more.

    This was briefly set to 0.40 for everyone, on the reading that 0.55 came
    from confusing 0.40 g/kg of bodyweight with 0.60 g/kg of lean mass. That
    reading does not survive the arithmetic: 0.40 applied to an older adult
    hands them their own population's CENTRAL estimate with no allowance at
    all, while the young reader keeps two standard deviations of it. Restored.
    """
    return round((0.55 if p["age"] >= 60 else 0.4) * p["kg"])


def distribution_ok(per_occasion_g, p):
    """The dose applies to main meals, not every feeding. With seven feedings
    and a total already above target, most cannot reach it and should not."""
    d = dose_g(p)
    reached = sum(1 for g in per_occasion_g if g >= d)
    need = 3 if len(per_occasion_g) >= 5 else 2
    return reached >= need, reached, need, d


def fibre_target_g(kcal):
    return round(14 * kcal / 1000)


FIBRE_TOLERANCE_G = 1


def fluid_ml(p, training=True):
    base = 33 * p["kg"]
    if p.get("ambient_c", 25) >= 30:
        base += 500
    if training:
        base += 500
    return int(round(base, -2))


# ==================================================== recovery

def deload_every_weeks(p):
    w = 8
    if p["age"] >= 55:
        w = 5
    elif p["age"] >= 40:
        w = 6
    if p.get("training_age_yrs", 0) < 1:
        w = min(w, 6)
    if p.get("sleep_h", 7) < 6.5:
        w = min(w, 5)
    return w


def diet_break_due_weeks(p):
    w = 12
    if p.get("sleep_h", 7) < 6.5:
        w = 8
    if p.get("age", 30) >= 45:
        w = min(w, 10)
    return w


def max_weekly_loss_kg(p):
    return round(0.0075 * p["kg"], 2)


def deficit_stop_waist_cm(p):
    return round(0.50 * p["cm"], 1)


def caffeine_cutoff_h_before_bed(p):
    return 10 if p.get("sleep_h", 7) <= 7 else 8


# ==================================================== volume and sessions

def volume_bounds(p):
    """Weekly sets per muscle: the lower end of the useful range, and the cap.

    The cap used to key on training age alone, so a 68-year-old with one year
    of training and a 25-year-old with one year got the identical window, and a
    constructed 68-year-old raised no objection at 20 sets of calves. Recovery
    capacity falls with age independently of experience, so the cap is trimmed
    from 50. Moderate evidence: the direction is well supported, the exact step
    sizes are a judgement.
    """
    ta = p.get("training_age_yrs", 2)
    lo, hi = (6, 14) if ta < 1 else (8, 20) if ta < 3 else (10, 22)
    age = p.get("age", 30)
    if age >= 65:
        hi = min(hi, 14)
    elif age >= 50:
        hi = min(hi, 18)
    return lo, hi


# A muscle a reader names is one bucket, and for two of them that loses the
# thing they actually asked for. "Calves" covers three muscles with different
# functions, trained in different knee positions, one of which had no movement
# in the library at all. "Chest" covers a region a reader can see the difference
# in. So a muscle may decompose, and a size goal may name a region.
#
# Only the muscles anyone has needed split are here. Delts are not, because the
# patterns already separate them: lateral_delt and rear_delt are distinct
# patterns and a set is already counted against one of them.
# Regions share a muscle's weekly set budget, so two names belong in the same
# bucket only when they are the same muscle group working the same joint action.
#
# The tibialis anterior was filed under calves on the reasoning that a plan
# which never names it never trains it. That reasoning was right and the
# placement was wrong: the volume ceiling is per muscle, so six sets of
# dorsiflexion came out of the gastrocnemius and soleus budget, and a plan
# already at the 22 set ceiling could not add the movement it was being told it
# needed without taking it off the muscle it was trying to grow. It is a
# separate muscle group on the other side of the ankle and it gets its own
# 10-to-22 budget. What links the two is BALANCE_PAIRS, at the pattern level,
# which is where the relationship actually lives.
MUSCLE_REGIONS = {
    "calves": ("gastrocnemius", "soleus"),
    "chest": ("upper chest", "mid chest"),
}


def regions_of(muscle):
    return MUSCLE_REGIONS.get(muscle, ())


def muscle_of_region(region):
    for m, rs in MUSCLE_REGIONS.items():
        if region in rs:
            return m
    return None


# What a tape measure can actually read on a body.
#
# The document told a reader to measure his deltoids, his upper chest and his
# tibialis anterior with a tape, monthly, same spot each time. There is no such
# measurement. A tape reads the girth of a limb or a torso circumference; it
# cannot read one head of a muscle or one part of a chest, and asking for a
# number nobody can take is worse than asking for nothing, because the reader
# either invents it or decides the plan was not written for him.
#
# Everything else gets a photograph in the same light and pose, which is the
# readout that does exist for a region.
TAPE_SITES = ("calves", "biceps", "triceps", "quads", "hamstrings", "chest",
              "glutes")


def tape_and_photo(names):
    """Split measurement targets into what a tape reads and what it cannot."""
    tape = [n for n in names if n in TAPE_SITES]
    photo = [n for n in names if n not in TAPE_SITES]
    return tape, photo


# Patterns that oppose each other, and how far apart their weekly set counts
# may drift before it is worth saying out loud.
#
# This exists because a reader said that building a calf is not only about the
# calf, that everything has to move in sync. The strong form of that -- that a
# muscle will not grow unless its antagonist is trained -- has no support and no
# rule here asserts it. What is defensible is that a joint with one side trained
# and the other ignored is worth a sentence, and that ankle dorsiflexion range
# limits how deep the plantarflexors can be loaded.
#
# So this reports and never enforces. The band is deliberately wide: it catches
# one side being ignored, not a fine ratio, because no source gives a ratio.
BALANCE_PAIRS = (
    (("plantarflexion", "plantarflexion_bent"), ("dorsiflexion",)),
    (("knee_extension",), ("knee_flexion",)),
    (("horizontal_push",), ("horizontal_pull",)),
)

BALANCE_BAND = 3.0


GOAL_WANTS = ("fat_loss", "size", "strength", "endurance")

# What each goal actually causes. Written here, printed in the document, so a
# goal cannot be accepted and quietly ignored -- which is what the deleted
# `enhanced` field did. A `want` with no entry here is refused at load.
GOAL_EFFECT = {
    "fat_loss":  "protein floor raised, loss rate capped, and the plan refused "
                 "if it does not actually feed below maintenance",
    "size":      "more weekly sets than the general minimum, and the muscle "
                 "trained at least twice a week",
    "strength":  "the lift is named in the measure table; no set, rep or "
                 "calorie number changes because of it",
    "endurance": "at least 150 minutes a week of continuous aerobic activity, "
                 "which is a general health minimum and not preparation for any "
                 "particular event",
}


def check_goals(p):
    """A goal must be one the engine has a rule for, or it is refused.

    `size` and `strength` name a thing; `fat_loss` and `endurance` name none.
    An unknown want, or a missing `of`, means the document would print a goal
    the engine did nothing about.
    """
    for g in p.get("goals", []):
        w = g.get("want")
        if w not in GOAL_WANTS:
            raise ValueError(
                f"unknown goal '{w}'. Known goals: {', '.join(GOAL_WANTS)}.")
        if w in ("size", "strength") and not g.get("of"):
            raise ValueError(f"a '{w}' goal must name what it is of.")
        if w in ("fat_loss", "endurance") and g.get("of"):
            raise ValueError(f"a '{w}' goal takes no 'of'; got '{g['of']}'.")
    return True


ENUMS = {
    "job":          ("desk", "shift", "physical", "travel"),
    "storage":      ("none", "insulated", "insulated_gelpack", "fridge"),
    "cooking_fat":  ("measured", "light", "typical_home", "heavy"),
    "gym_traffic":  ("empty", "shared", "busy"),
    "menstrual_status": ("cycling", "irregular", "absent_3_months_plus",
                         "hormonal_contraception", "perimenopausal",
                         "postmenopausal"),
    "sex":          ("m", "f"),
}


def check_enums(p):
    """An unrecognised value used to fall through to a default and say nothing.

    `job="nurse"` took the desk multiplier, printed a desk calorie number, and
    then died with a bare KeyError in the ledger two hundred lines later.
    `storage="cool box"` silently took the shortest food-safety limit. The
    pattern for refusing an unknown value already existed in check_goals and
    check_roles; it was applied to two of five enums.
    """
    bad = {k: p[k] for k, allowed in ENUMS.items()
           if p.get(k) is not None and p[k] not in allowed}
    if bad:
        raise ValueError("unrecognised value: " + ", ".join(
            f"{k}={v!r} (expected one of {', '.join(ENUMS[k])})"
            for k, v in sorted(bad.items())))
    return True


def size_goals(p):
    """Muscles carrying a size goal. Empty list, never a KeyError."""
    return [g["of"] for g in p.get("goals", []) if g["want"] == "size"]


def strength_goals(p):
    """Lifts carrying a strength goal. Named in the measure table, nowhere else."""
    return [g["of"] for g in p.get("goals", []) if g["want"] == "strength"]


def tracked_lifts(p, plan, n=2):
    """Which lifts the measure table tells the reader to watch.

    This used to be the fixed string "incline press and leg press", which is a
    claim about a plan the engine had not read: swap in a plan containing
    neither and the document still told the reader to track them. A strength
    goal names its own lift; otherwise the heaviest-volume compound lifts in the
    plan stand in, because those are the ones whose top set moves first.
    """
    named = [l for l in strength_goals(p)]
    if named:
        return named
    load = {}
    for exs in plan["week"].values():
        for e in exs:
            if e.get("also"):            # compound: it spills onto other muscles
                load[e["name"]] = load.get(e["name"], 0) + e["sets"]
    return [k for k, _ in sorted(load.items(), key=lambda x: -x[1])[:n]]


def priority_min_sets(p):
    return volume_bounds(p)[0] + 2


# Seconds per working set including rest. The first version used 165 s, which
# assumes an empty gym and no interruptions. A shared gym is not that.
SEC_PER_SET = {"empty": 165, "shared": 200, "busy": 240}
WARMUP_SEC = 480


def sec_per_set(p):
    return SEC_PER_SET.get(p.get("gym_traffic", "shared"), 200)


# A paired set alternates with another exercise that uses a different muscle
# and a different station, so its rest is spent working rather than waiting.
PAIRED_FACTOR = 0.65


def session_minutes(p, total_sets, paired_sets=0):
    solo = total_sets - paired_sets
    sec = sec_per_set(p)
    return (WARMUP_SEC + solo * sec + paired_sets * sec * PAIRED_FACTOR) / 60


# ==================================================== endocrine

def _rfm(p):
    """Relative fat mass: 64 - 20 * height/waist, +12 for women.

    Woolcott & Bergman 2018, derived and validated on NHANES. One formula, one
    place: it used to be inline in fat_free_mass_kg, and the band below would
    have been a second copy of it.
    """
    rfm = 64 - 20 * (p["cm"] / p["waist_cm"]) + (12 if p.get("sex") == "f" else 0)
    return min(max(rfm, 3.0), 60.0)


# Interquartile precision of relative fat mass against DXA, in percentage
# points of body fat, from the validation set of the paper the formula comes
# from. There is no single headline error figure: median bias is under one
# point, but an individual estimate is fairly described as this far out.
#
# Recorded per sex because the paper reports it per sex. Rounding both to a
# single 5 was close enough to be harmless and wrong enough to be worth not
# doing.
RFM_PRECISION_POINTS = {"m": 4.2, "f": 4.9}


def fat_free_mass_kg(p):
    """Estimated from height and waist, which the engine already holds.

    An estimate, not a measurement. Everything it feeds carries its error bar:
    see fat_free_mass_band, and evidence.may_block.
    """
    return round(p["kg"] * (1 - _rfm(p) / 100), 1)


def fat_free_mass_band(p):
    """The same estimate at both ends of its own precision.

    Returns (low, high) in kg -- low from the fattest end of the band, high
    from the leanest. Anything that compares a number against fat-free mass has
    to be evaluated at both ends, because a verdict that flips across the band
    is not a verdict.
    """
    err = RFM_PRECISION_POINTS["f" if p.get("sex") == "f" else "m"]
    base = _rfm(p)
    lo = round(p["kg"] * (1 - min(base + err, 60.0) / 100), 1)
    hi = round(p["kg"] * (1 - max(base - err, 3.0) / 100), 1)
    return lo, hi


# kcal per kg of fat-free mass per day, by sex.
#
# 30 is the women's figure (Loucks & Thuma 2003, luteinising hormone pulsatility
# in 29 regularly menstruating women). It was applied to men as well, and for
# one male profile it set the floor at 91 per cent of maintenance:
# the plan could lose 0.15 kg a week, which across 24 weeks does not reach the
# waist at which the same plan says to stop dieting. The loss-rate cap never got
# a say. No male threshold has been established; in men, four days at 15 kcal
# per kg did not move testosterone (Koehler 2016), and the IOC consensus places
# any male threshold below the female one (Mountjoy 2023). 25 is the
# conservative top of that range. It is still a floor, still enforced, and still
# judged at the leaner end of the fat-free-mass band, so it cannot reopen the
# 974-calorie case the single figure was introduced to stop.
EA_FLOOR = {"f": 30, "m": 25}


def ea_floor(p):
    return EA_FLOOR["f" if p.get("sex") == "f" else "m"]

# Calories in a kilogram of bodyweight, for turning a deficit into a rate of
# loss. Used by the loss-rate cap, so the cap is only ever as good as this is.
ENERGY_PER_KG_KCAL = 7700

# The measure table's bodyweight trigger. These were three literals inside an
# f-string in render.py, so the registry never saw them and the document
# printed them as though somebody had measured them.
#
# They were also absolute, and that was the real defect: "under 0.2 kg a week,
# remove 150 calories" fires on a plan DESIGNED to lose 0.15 kg a week, and the
# 150 it then removes takes the intake below the floor the same document prints
# two sections earlier. A trigger has to be read against the rate the plan is
# aiming at, and the action has to stop at the floor.
RATE_MISS_SHARE = 0.5           # of the planned rate, before the plan is slow
RATE_OVERSHOOT_SHARE = 2.0      # of the planned rate, before it is too fast
RATE_STEP_KCAL = 150            # how much to move intake by, either way

# Below this there is no instruction worth printing. The first version of this
# returned whatever room was left above the floor, which for one plan was 33
# calories -- a number nobody can act on and which reads as precision the
# engine does not have. Under this much room the answer is to add movement.
RATE_STEP_MIN_KCAL = 50


def rate_band_kg(planned_kg_per_week, cap_kg=None):
    """(slow below this, fast above this) for a plan aiming at `planned`.

    The fast side never sits above `cap_kg`, the loss-rate cap. Twice a plan
    aiming at 0.4 kg is 0.8, and a document telling a reader to act only past
    0.8 let him lose 0.7 a week against a cap of 0.61 with nothing said.

    Rounded to a tenth of a kilogram because that is what a bathroom scale and
    a seven-day average can tell apart. Three decimal places on a rate derived
    from an estimated maintenance figure is precision nobody has.
    """
    r = abs(planned_kg_per_week)
    fast = round(r * RATE_OVERSHOOT_SHARE, 1)
    if cap_kg is not None:
        fast = min(fast, cap_kg)
    return round(r * RATE_MISS_SHARE, 1), fast


def rate_step_down_kcal(weekly_intake_kcal, p):
    """How much may actually come off, which is never past the intake floor.

    Returns 0 when there is not enough room to be worth an instruction.
    """
    room = weekly_intake_kcal - lowest_intake_kcal(p)
    if room < RATE_STEP_MIN_KCAL:
        return 0
    return int(min(RATE_STEP_KCAL, room))

# Cooked rice is held to a shorter limit than other carried food whatever the
# ambient temperature, because the organism of concern survives cooking as a
# spore and its toxin is not destroyed by reheating.
RICE_HOLD_LIMIT_H = 4


def activity_kcal(p, acts):
    """Calories a day from everything that is not the gym, averaged over a week.

    Priced additively rather than folded into the activity factor's training-day
    term. That term is a band, not a price -- it credits one gym session with
    about 740 calories a week, which reproduces the standard multiplier table
    and bundles general activity level. Adding swims to it over-credits by
    roughly three times, and a `days` value above 7 makes the weekly average
    arithmetic weight the rest day negatively.

    `met - 1` removes the resting metabolism already counted in BMR. `in_steps`
    keeps walking out, because the step count already prices it.
    """
    # `in_steps` marks activity the daily step count already prices, so listing
    # it would charge it twice -- but only while the step count is doing the
    # pricing. Once a measured maintenance figure replaces the formula there is
    # no step term, and the list holds only what was ADDED since measuring, so
    # nothing is skipped. Without this, a 30 minute walk someone is starting
    # today priced at zero, which is the opposite of the advice.
    measured = bool(p.get("measured_tdee_kcal"))
    total = 0.0
    for a in p.get("activities", []) or []:
        lib = acts[a["do"]]
        if lib.get("in_steps") and not measured:
            continue
        # Inside the measured figure already. Priced at zero, but still in the
        # list, because it is still something the reader has to keep doing and
        # it still counts towards the aerobic floor.
        if measured and a.get("already_measured"):
            continue
        total += (lib["met"] - 1) * 3.5 * p["kg"] / 200 * a["minutes"] * a["times"]
    return round(total / 7, 1)


def aerobic_minutes(p, acts):
    """Weekly minutes of continuous aerobic work. Stop-start sport does not count."""
    return sum(a["minutes"] * a["times"] for a in p.get("activities", []) or []
               if acts[a["do"]].get("aerobic"))


AEROBIC_FLOOR_MIN = 150     # WHO and ACSM weekly public-health minimum


def check_activities(p, acts):
    """An activity the library does not know is a data error, and raises.

    The library is closed on purpose. Without it the engine could accept any
    activity anyone names and would then have to price it, which is the
    "recommend anything in the world" failure. Raising rather than reporting
    matches check_goals and check_roles: nothing downstream can price an
    activity it has never heard of, so there is no point continuing.
    """
    unknown = [a["do"] for a in p.get("activities", []) or [] if a["do"] not in acts]
    if unknown:
        raise ValueError(
            "not in the activity library: " + ", ".join(sorted(unknown))
            + ". Add it to data/activities.json with a MET value and what it "
              "aggravates, or drop it. Nothing can be checked about an activity "
              "the library does not know.")
    return True


def activity_conflicts(p, acts):
    """A named activity an injury rules out.

    Reported rather than raised: the activity is real and known, and whether to
    drop it is a judgement about this plan. It is a refusal severity because
    doing it is the wrong call, not a slightly worse one.
    """
    out = []
    injuries = [i.lower() for i in p.get("injuries", [])]
    for a in p.get("activities", []) or []:
        for bad in acts[a["do"]].get("aggravates", []):
            if any(bad in i for i in injuries):
                out.append(("refusal", f"{a['do']} is wrong for '{bad}'. It was "
                                       f"named as something to do, and it is "
                                       f"the first thing to drop."))
    return out


def energy_availability(p, intake_kcal):
    """Intake minus the cost of training, per kg of fat-free mass.

    The engine's only brake on how hard someone diets was 0.75 per cent of
    bodyweight a week. Across plausible profiles that cap permits a deficit
    deeper than 25 per cent of maintenance for most people of either sex. What
    differs by sex is the consequence, not the threshold: menstrual function
    and bone in women, androgen output in men.

    Returns (kcal per kg FFM, fat-free mass). Both are printed, because the
    estimate is rough enough that the reader deserves to see it.
    """
    ffm = fat_free_mass_kg(p)
    return round((intake_kcal - training_cost_kcal(p)) / ffm, 1), ffm


# Resistance training's energy cost as a MET value.
#
# This was a bare 5 inside training_cost_kcal. 5.0 is the Compendium of Physical
# Activities figure for code 02052 -- weight training focused on squats and
# deadlifts, slow or explosive effort. The code that matches what this engine
# actually prescribes, multiple exercises at 8 to 15 repetitions and varied
# resistance, is 02054 at 3.5. Vigorous powerlifting and bodybuilding, 02050,
# is 6.0.
#
# Pricing a mixed session at 5.0 overstated its cost by about 40 per cent. That
# overstatement is subtracted inside energy_availability and added inside
# lowest_intake_kcal, so it made every plan look harsher on energy than it was
# and pushed the intake floor up with it.
RESISTANCE_MET = 3.5


def training_cost_kcal(p):
    """What the gym sessions cost, averaged over the whole week.

    `met - 1` for the same reason activity_kcal subtracts it: the resting
    metabolism underneath that hour is already counted in maintenance, and
    counting it twice prices an hour of lifting as though the person would
    otherwise have stopped existing for an hour.

    The two functions that price activity disagreed about this. activity_kcal
    netted the resting term out and this one did not, so the same quantity was
    priced two ways in the same module -- the same defect as the egg priced
    twice in one food file, and it survived longer because nothing compares the
    two.
    """
    return ((RESISTANCE_MET - 1) * 3.5 * p["kg"] / 200
            * p["minutes"] * p["days"]) / 7


def lowest_intake_kcal(p):
    """The least this person may eat before energy availability breaks.

    The binding floor on intake, and the one the audit enforces. The document
    used to quote 75 per cent of maintenance here instead, which for one
    profile is 318 calories lower -- so it named a figure the engine would have
    refused, and a reader who followed the document would have been turned
    down by the plan built from it.

    It then happened a second time, from the other end. The audit was changed
    to judge energy availability at the leaner end of the fat-free-mass error
    bar, because the precautionary end of a safety band is the harsh end, and
    this function was left reading the point estimate. The gap is about a
    hundred calories: the document printed a floor the audit would refuse. The
    two have to be computed the same way or the engine disagrees with its own
    instructions, so this reads the same end.
    """
    return ea_floor(p) * fat_free_mass_band(p)[1] + training_cost_kcal(p)


def hormone_factors(p, fat_g, kcal):
    """What this plan does and does not do to the reader's hormones.

    This was `androgen_factors` and it ran for everyone. A 52-year-old woman
    received four paragraphs about her own testosterone, including the line
    about aromatase converting it to estradiol, while the section that should
    have mentioned her life stage did not exist. The male branch below is
    unchanged -- it was well tiered and useful. It is now one branch.
    """
    out = []
    t = tdee(p)

    # ---- true for everyone
    if p.get("sleep_h", 7) < 7:
        out.append(("strong", f"Sleeping {p['sleep_h']} h. Short sleep is the "
                    "largest modifiable factor in this list, for recovery and "
                    "for hormonal output in both sexes."))
    # Compared against the enforced intake floor, not against a separate 75
    # per cent of maintenance. Those were two definitions of "too deep", and
    # once the gym cost was repriced they disagreed: for two example profiles
    # the floor the document names as a minimum fell BELOW the line the same
    # document calls too deep, so a reader eating exactly the stated minimum
    # tripped a warning printed four pages earlier.
    floor = lowest_intake_kcal(p)
    if kcal < floor:
        out.append(("strong", f"Eating {kcal:.0f} kcal against {t:.0f} kcal "
                    f"leaves less than {ea_floor(p)} calories per kg of fat-free "
                    f"mass after training is paid for. The floor for you is "
                    f"{floor:.0f} a day. Raise calories."))
    out.append(("strong", "Resistance training moves hormones for under an hour "
                "after a session. It does not change resting levels."))

    if p.get("sex") == "f":
        st = p.get("menstrual_status")
        if st in ("cycling", "irregular", "absent_3_months_plus"):
            out.append(("strong", "Energy availability is the variable that "
                        "matters most here. Eating too little for too long "
                        "disturbs the menstrual cycle and suppresses bone "
                        "formation, and it does so before bodyweight shows it."))
        if st == "absent_3_months_plus":
            out.append(("strong", "Periods absent for three months or more. "
                        "This needs a clinician before any deficit continues."))
        elif st == "irregular":
            out.append(("moderate", "Irregular periods while in a deficit are "
                        "worth raising with a clinician rather than waiting."))
        if st == "perimenopausal":
            out.append(("strong", "Cycle length and sleep both vary through "
                        "perimenopause. The deload spacing in this plan is "
                        "already shortened by your age and your sleep."))
        if st == "postmenopausal":
            out.append(("moderate", "Bone is the live issue after menopause. "
                        "Progressive loading of the hips and spine is part of "
                        "why this plan is built around compound lifts."))
            out.append(("strong", "Calcium and vitamin D intake matter more "
                        "than any training variable for bone here."))
        out.append(("strong", "This plan makes no claim about raising or "
                    "lowering estradiol or progesterone. Nothing in it is "
                    "timed to a cycle phase."))
    else:
        if fat_g / p["kg"] < 0.5:
            out.append(("moderate", f"Fat at {fat_g/p['kg']:.2f} g/kg. Below "
                        "0.5 g/kg testosterone falls modestly."))
        r = p["waist_cm"] / p["cm"]
        if r >= 0.50:
            out.append(("strong", f"Waist to height {r:.2f}. Adipose tissue "
                        "contains aromatase, which converts testosterone to "
                        "estradiol. Losing the fat is the hormonal "
                        "intervention."))
        out.append(("moderate", "Alcohol suppresses testosterone "
                    "dose-dependently."))
    return out


# ==================================================== food safety

def carried_hold_limit_h(p):
    """Hours a perishable carried meal stays safe.

    Was computed inline in two places -- audit.py and ledger.py -- so the plan
    and its own explanation could disagree after a one-line edit to either.
    """
    if p["storage"] == "fridge":
        return 24
    if p["storage"] == "insulated_gelpack":
        return 8
    base = 6 if p["ambient_c"] < 22 else 4 if p["ambient_c"] < 27 else 2
    return base + (2 if p["storage"] == "insulated" else 0)


def chilled(p):
    """Actively cooled, which is what lifts the tighter cap on cooked rice."""
    return p["storage"] in ("fridge", "insulated_gelpack")


# ==================================================== body composition

# Waist as a share of height. NICE NG246: under 0.5 healthy, 0.5 to 0.59
# increased risk, 0.6 and above high risk. Named rather than inline so the
# registry can read the boundaries back and the document cannot drift from them.
WAIST_HEIGHT_BANDS = (0.5, 0.6)


def waist_height_flag(p):
    raised, high = WAIST_HEIGHT_BANDS
    r = p["waist_cm"] / p["cm"]
    return (r, "high") if r >= high else (r, "raised") if r >= raised else (r, "ok")


# Healthy body-fat bands by sex and age, from Gallagher 2000, which derives
# them by anchoring body fat to the body mass index range 18.5 to 25.
#
# Two defects, found one after the other. The women's band read 18 to 30
# against a source measuring 21.0 to 32.9, so its floor sat three points low.
# Then the corrected band was applied at every age, and the document printed
# the twenty-to-thirty-nine figures to a 72-year-old under the words "healthy
# body fat for you". The source reports bands by age because body fat rises
# with age at a constant body mass index; reading only `sex` threw that away.
BODYFAT_BANDS = {
    "m": ((40, (8, 20)), (60, (11, 22)), (200, (13, 25))),
    "f": ((40, (21, 33)), (60, (23, 34)), (200, (24, 36))),
}


def healthy_bodyfat_range(p):
    """The band for this reader's sex and age, not for a 30-year-old."""
    age = p.get("age", 30)
    for upper, band in BODYFAT_BANDS["f" if p.get("sex", "m") == "f" else "m"]:
        if age < upper:
            return band
    raise ValueError("no body-fat band for this age")


# ==================================================== injuries

INJURY_MAP = {
    "lumbar disc": [
        ("conventional deadlift", "loads a flexed lumbar spine at maximal load"),
        ("barbell back squat", "spinal compression early in a return to training"),
        ("bent-over row", "holds the spine in the position being avoided"),
        ("sit-up", "loaded spinal flexion"),
        ("crunch", "loaded spinal flexion"),
        ("russian twist", "loaded rotation under flexion"),
        ("good morning", "long lever on a flexed spine"),
    ],
    "sciatica": [
        ("conventional deadlift", "spinal loading with nerve involvement"),
        ("good morning", "long lever on a flexed spine"),
        ("sit-up", "loaded spinal flexion"),
    ],
    "shoulder impingement": [
        ("overhead barbell press", "drives the arm through the painful arc"),
        ("upright row", "internal rotation under load at shoulder height"),
        ("behind-neck", "extreme external rotation under load"),
    ],
    "rotator cuff": [
        ("upright row", "impinges the cuff tendons"),
        ("behind-neck", "extreme external rotation under load"),
    ],
    "patellofemoral": [
        ("sissy squat", "high patellofemoral compression at deep knee flexion"),
        ("deep leg press", "knee flexion beyond comfortable range under load"),
    ],
    # A symptom, not a diagnosis. Every other key here names something a
    # clinician has already identified, so a person reporting pain nobody has
    # examined got no exclusions at all and a line saying nothing was excluded.
    # That is a worse answer than a precaution: the exclusions cost a few
    # movements for a few weeks, and loading a knee that turns out to be
    # structurally damaged does not come back.
    "knee pain": [
        ("sissy squat", "high compression at deep knee flexion"),
        ("deep leg press", "knee flexion beyond comfortable range under load"),
        ("barbell back squat", "loads the knee through full range before the "
                               "pain has been explained"),
        ("leg extension", "resistance applied at the knee itself, through the "
                          "range where the pain is reported"),
        ("high impact jumping", "repeated impact on a joint that already hurts"),
    ],
    "hip impingement": [
        ("deep leg press", "hip flexion past the point of impingement"),
        ("deep squat", "hip flexion past the point of impingement"),
    ],
    "wrist": [
        ("straight-bar curl", "forced wrist supination under load"),
        ("front squat", "extreme wrist extension in the rack position"),
    ],
    "pelvic floor": [
        ("valsalva", "raises intra-abdominal pressure against the pelvic floor"),
        ("heavy deadlift", "loads the pelvic floor under maximal bracing"),
        ("high impact jumping", "repeated downward loading of the pelvic floor"),
    ],
    "hernia": [
        ("valsalva", "intra-abdominal pressure"),
        ("heavy deadlift", "intra-abdominal pressure"),
    ],
}


def banned_movements(p):
    out, seen, uniq = [], set(), []
    for inj in p.get("injuries", []):
        for key, moves in INJURY_MAP.items():
            if key in str(inj).lower():
                out.extend(moves)
    for m, why in out:
        if m not in seen:
            uniq.append((m, why))
            seen.add(m)
    return uniq


# Keys above that name a symptom rather than something a clinician has
# identified. They exclude movements, and they still produce a referral,
# because an exclusion list is a holding position and not an answer.
PRECAUTIONARY_INJURIES = ("knee pain",)


def undiagnosed_injuries(p):
    return [i for i in p.get("injuries", [])
            if any(k in str(i).lower() for k in PRECAUTIONARY_INJURIES)]


def unmapped_injuries(p):
    return [i for i in p.get("injuries", [])
            if not any(k in str(i).lower() for k in INJURY_MAP)]


# ==================================================== micronutrients

# The first element is what a reader should see, not an internal key. An
# earlier version printed "epa_dha:" straight into the document.
PATTERN_RISK = [
    ("Vitamin B12", {"dairy", "egg", "meat", "fish"},
     "Nothing in this food pattern carries B12."),
    ("Omega-3, the EPA and DHA kind", {"fish", "algae"},
     "No preformed EPA or DHA here. The plant form converts at a few per cent, "
     "so a capsule or two fish meals a week is the fix."),
    ("Iron, the kind from meat", {"meat", "fish"},
     "No heme iron here. Plant iron absorbs better alongside vitamin C and "
     "worse alongside a large dose of calcium in the same meal."),
    ("Calcium", {"dairy", "fortified"},
     "No substantial calcium source in this pattern."),
]


def micronutrient_flags(pattern_tags):
    tags = set(pattern_tags)
    out = [(k, msg) for k, need, msg in PATTERN_RISK if not (tags & need)]
    out.append(("Vitamin D", "Not reliably present in any diet, and it depends "
                "on sun exposure rather than food. Get a 25(OH)D blood test, "
                "then dose to the result."))
    return out


# ==================================================== referrals

def refer_out(p):
    out = []
    if p.get("chest_tissue_unassessed"):
        # The earlier wording said glandular tissue "does not respond at any
        # body fat level", which reads as nothing can be done about it. Fat
        # loss is what it does not respond to. Whether anything else helps
        # depends on how long it has been there, and that is not a question
        # this engine can answer.
        out.append("Male chest tissue is either subcutaneous fat, which "
                   "responds to a deficit, or glandular, which does not reduce "
                   "with fat loss however lean you get. A clinician "
                   "distinguishes them by examination, and the options for "
                   "glandular tissue depend on how long it has been present, "
                   "so an early examination is worth more than a later one. "
                   "Establish which it is before setting a goal on it.")
    if p.get("sleep_h", 7) < 6:
        out.append("Under 6 h of sleep is a medical question before it is a "
                   "training one. No diet compensates for it.")
    for inj in undiagnosed_injuries(p):
        out.append(f"'{inj}' describes a symptom, not a diagnosis. The "
                   f"movements that load it have been held back as a "
                   f"precaution, which is a holding position and not a "
                   f"finding. Get it examined, and treat the exclusions as "
                   f"lasting until someone has.")
    for inj in unmapped_injuries(p):
        out.append(f"'{inj}' is not in the injury map, so nothing was excluded "
                   f"for it. Have a clinician review the plan.")
    return out
