"""
A record of what the engine decided, written as it decides.

The version this replaces re-derived the explanations at render time from the
profile. Three things were wrong with that. It reported only decisions someone
had written a paragraph for, so a rule with no paragraph was silently absent.
It could not say what was rejected, which is the part worth reading. And a rule
could change without its explanation changing, with nothing to notice.

The rules in physio.py stay pure. A function that writes to a log while it
computes is harder to trust, not easier, and purity is what makes them
testable. What makes this a record rather than a reconstruction is the coverage
test: every public rule must appear in NARRATED, so adding a rule without
narrating it fails the build. The enforcement is the mechanism, not the storage.
"""

import physio

# Raw profile keys must never reach the page. This has leaked twice.
COOKING_WORDS = {"measured": "with the oil measured out",
                 "light": "light on oil",
                 "typical_home": "the way a home kitchen normally does",
                 "heavy": "generous with oil"}
STORAGE_WORDS = {"none": "nothing to keep it cool",
                 "insulated": "an insulated bag",
                 "insulated_gelpack": "an insulated bag with a frozen gel pack",
                 "fridge": "a fridge"}
JOB_WORDS = {"desk": "desk", "shift": "shift-work", "physical": "physical",
             "travel": "travelling"}
GYM_WORDS = {"empty": "usually empty", "shared": "shared", "busy": "busy"}


class Entry:
    __slots__ = ("area", "chose", "because", "rejected", "rule")

    def __init__(self, area, chose, because, rejected="", rule=""):
        self.area, self.chose, self.because = area, chose, because
        self.rejected, self.rule = rejected, rule


# Every physio rule that decides something a reader would ask about. The test
# in test_ledger.py compares this against what physio.py actually exposes.
# Functions that are not decisions and are deliberately not narrated. Listing
# them is what stops "not narrated" and "forgotten" looking the same.
# Functions that decide nothing: they gate, or they read a field back out.
# A rule that picks a number must be narrated; these pick none.
NOT_DECISIONS = {"missing_context", "require_context",
                 "check_goals", "check_enums", "check_activities",
                 "activity_conflicts", "required_for",
                 "size_goals", "strength_goals",
                 # A component of energy_availability and lowest_intake_kcal,
                 # extracted so the two price training identically. It picks
                 # no number of its own.
                 "training_cost_kcal",
                 # The error bar on fat_free_mass_kg, which is narrated. It
                 # restates that estimate at both ends and picks no number of
                 # its own.
                 "fat_free_mass_band",
                 # Vocabulary readers. They look a name up in MUSCLE_REGIONS
                 # and pick no number of their own.
                 "regions_of", "muscle_of_region"}

NARRATED = {
    "bmr", "activity_factor", "tdee", "cooking_fat_g",
    "lowest_intake_kcal", "ea_floor",
    "in_deficit", "tracked_lifts", "protein_target_g", "fat_floor_g", "dose_g", "fibre_target_g", "fluid_ml",
    "deload_every_weeks", "diet_break_due_weeks", "max_weekly_loss_kg",
    "rate_band_kg", "rate_step_down_kcal", "tape_and_photo",
    "deficit_stop_waist_cm", "caffeine_cutoff_h_before_bed",
    "volume_bounds", "priority_min_sets", "sec_per_set", "session_minutes",
    "banned_movements", "waist_height_flag", "healthy_bodyfat_range",
    "carried_hold_limit_h", "chilled",
    "life_stage_stop", "micronutrient_flags", "hormone_factors",
    "energy_availability", "fat_free_mass_kg", "activity_kcal",
    "aerobic_minutes",
    "unmapped_injuries", "undiagnosed_injuries", "refer_out", "distribution_ok",
}


def build(p, plan, day_kcal, weekly_kcal, deficit, tdee, violations=()):
    """Every decision, in the order it shapes the plan."""
    # tdee is passed in, not recomputed. Recomputing it here called
    # physio.tdee(p) without the activity library, so the ledger said 2183
    # while the same document's summary said 2346, and the two deficits it
    # printed disagreed by 164 calories a day.
    e = []
    add = lambda *a, **k: e.append(Entry(*a, **k))

    # ---------------------------------------------------------------- energy
    add("Energy", f"{day_kcal:.0f} calories on a training day",
        (f"Your requirement is {tdee:.0f} calories: {p['measured_tdee_kcal']:.0f} "
         f"measured, plus what you do outside the gym. The formula is not used "
         f"here."
         if p.get("measured_tdee_kcal") else
         f"Your requirement is {tdee:.0f} calories: a basal rate of "
         f"{physio.bmr(p):.0f} multiplied by {physio.activity_factor(p)} for a "
         f"{JOB_WORDS[p['job']]} job, {p['days']} training days and "
         f"{p['steps']} steps a day.") +
        f" Eating {day_kcal:.0f} is a {tdee - day_kcal:.0f} calorie deficit, "
        f"which is {(tdee - weekly_kcal) * 7 / 7700:.2f} kg a week across the "
        f"whole week.",
        f"Not lower. The cap is {physio.max_weekly_loss_kg(p)} kg a week, which "
        f"is 0.75 per cent of your bodyweight, and below "
        f"{physio.lowest_intake_kcal(p):.0f} calories a day the energy left "
        f"after training falls under {physio.ea_floor(p)} per kg of fat-free mass, "
        f"which is where menstrual function and bone formation are affected "
        f"in women and androgen output in men.",
        "physio.tdee, physio.max_weekly_loss_kg, physio.lowest_intake_kcal, physio.ea_floor")

    planned = (tdee - weekly_kcal) * 7 / physio.ENERGY_PER_KG_KCAL
    slow, fast = physio.rate_band_kg(planned, physio.max_weekly_loss_kg(p))
    step = physio.rate_step_down_kcal(weekly_kcal, p)
    add("Energy", f"Act on the scale below {slow:g} or above {fast:g} kg a week",
        f"This plan aims at {planned:.2f} kg a week, so the trigger is half "
        f"that on one side and twice it on the other, rounded to a tenth of a "
        f"kilogram, which is what a scale and a seven-day average can tell "
        f"apart."
        + (f" Below the lower figure, take {step} calories off."
           if step else
           " Below the lower figure there is nothing to take off: this plan is "
           "already within 50 calories of the lowest intake it allows, so the "
           "only lever left is movement."),
        "Not a fixed 0.2 kg a week. That version fired on any plan aiming at "
        "less than 0.2, which is every plan where the energy floor is doing "
        "the limiting, and the 150 calories it removed took the intake below "
        "the floor this document prints elsewhere.",
        "physio.rate_band_kg, physio.rate_step_down_kcal")

    fat_g = physio.cooking_fat_g(p)
    add("Energy", f"{fat_g} g of oil counted in every cooked dish",
        f"You said your kitchen cooks {COOKING_WORDS[p['cooking_fat']]}.",
        f"Not the 5 g a measured teaspoon holds. Across two cooked dishes that "
        f"assumption is worth {(fat_g - 5) * 9 * 2:.0f} calories a day, about "
        f"half the deficit, and it is invisible on the plate.",
        "physio.cooking_fat_g")

    # ---------------------------------------------------------------- macros
    pf, pt = physio.protein_target_g(p, deficit)
    add("Protein", f"{pf} g floor, {pt} g target",
        (f"Your plan feeds less than you burn, and in a deficit the "
         f"fat-free-mass response rises linearly to at least 1.9 g per kg with "
         f"no plateau found. At {p['kg']:.0f} kg that is {pf} g."
         if deficit else
         f"Your plan feeds at or above what you burn, so the floor is the "
         f"maintenance one of 1.6 g per kg. At {p['kg']:.0f} kg that is {pf} g."),
        f"Not the 1.6 g per kg that applies at maintenance. The effect is "
        f"stronger for men and for programmes past four weeks, and this runs 24.",
        "physio.protein_target_g")

    add("Protein", f"{physio.dose_g(p)} g in one sitting",
        f"Past roughly 0.4 g per kg in a single meal the muscle-building "
        f"response saturates. At {p['kg']:.0f} kg that is {physio.dose_g(p)} g.",
        "Not every feeding needs to reach it. Three sittings clearing it is the "
        "requirement; the smaller ones are not meant to.",
        "physio.dose_g, physio.distribution_ok")

    add("Fat", f"{physio.fat_floor_g(p)} g floor",
        f"0.6 g per kg. Below it testosterone falls modestly.",
        "", "physio.fat_floor_g")

    add("Fibre and fluid",
        f"{physio.fibre_target_g(day_kcal)} g fibre, {physio.fluid_ml(p)} ml water",
        f"14 g of fibre per 1000 calories, and 33 ml of water per kg with "
        f"{'an extra 500 ml for the heat and ' if p['ambient_c'] >= 30 else ''}"
        f"500 ml for training.",
        "", "physio.fibre_target_g, physio.fluid_ml")

    # -------------------------------------------------------------- recovery
    gap, brk = physio.deload_every_weeks(p), physio.diet_break_due_weeks(p)
    would = []
    if p["age"] < 40:
        would.append("6 weeks if you were over 40, 5 if over 55")
    if p.get("sleep_h", 7) >= 6.5:
        would.append("5 weeks if you slept under 6.5 hours")
    add("Recovery", f"A rest week every {gap} weeks",
        f"From age {p['age']}, {p.get('training_age_yrs')} years of training and "
        f"{p.get('sleep_h')} hours of sleep.",
        ("It would be " + ", and ".join(would) + ".") if would else "",
        "physio.deload_every_weeks")

    add("Recovery", f"The diet break sits on the rest week at or after week {brk}",
        f"You need a break from the deficit by week {brk} and a rest week every "
        f"{gap} weeks.",
        "Not on its own week. Left independent they land apart, which means "
        "eating at maintenance during a hard week and dieting through an easy "
        "one.", "physio.diet_break_due_weeks, blocks.calendar")

    add("Recovery", f"Last caffeine {physio.caffeine_cutoff_h_before_bed(p)} "
                    f"hours before bed",
        f"Caffeine has a half life near 5 hours and you sleep {p.get('sleep_h')} "
        f"hours, which leaves no room for a late dose.",
        "", "physio.caffeine_cutoff_h_before_bed")

    # ---------------------------------------------------------------- volume
    lo, hi = physio.volume_bounds(p)
    add("Volume", f"No muscle above {hi} sets a week",
        f"From {p.get('training_age_yrs')} years of consistent training. "
        f"Beginners grow on less and tolerate less. The {lo} set figure is the "
        f"lower end of the useful range, not a requirement: a muscle worked "
        f"indirectly by other lifts can sit below it.",
        _below_the_range(plan, lo),
        "physio.volume_bounds")

    if physio.size_goals(p):
        add("Volume", f"At least {physio.priority_min_sets(p)} sets for "
                      f"{', '.join(physio.size_goals(p))}",
            f"You set a size goal on them. This is the one set floor the "
            f"engine enforces, and it is {physio.priority_min_sets(p) - lo} "
            f"sets above the lower end of the general range.",
            "A muscle named as a goal and trained at the bottom of the range "
            "was a goal in the intent only.",
            "physio.priority_min_sets")

    add("Sessions", f"A set costs {physio.sec_per_set(p)} seconds",
        f"You described the gym as {GYM_WORDS[p.get('gym_traffic', 'shared')]}.",
        f"Not the {physio.SEC_PER_SET['empty']} seconds an empty gym allows. "
        f"Two exercises alternated cost {physio.PAIRED_FACTOR} of that each, "
        f"which is how {p['minutes']} minutes holds the listed volume.",
        "physio.sec_per_set, physio.session_minutes")

    # -------------------------------------------------------------- injuries
    banned = physio.banned_movements(p)
    if banned:
        add("Injuries", f"{len(banned)} movements removed",
            "; ".join(f"no {m}, which {why}" for m, why in banned[:3])
            + (f"; and {len(banned) - 3} more" if len(banned) > 3 else "") + ".",
            "Not listed as cautions. A caution in a document is not a decision.",
            "physio.banned_movements")
    if not banned and not physio.unmapped_injuries(p):
        # Without this entry the contract has no `contraindicated` mark, and a
        # person who reported no injuries could not get a document at all --
        # audit passed with zero violations and render raised Incomplete. Every
        # shipped profile had an injury, so no test saw it.
        add("Injuries", "Nothing was excluded",
            "You reported no injuries, so no movement was removed from the plan.",
            "Not silence. A plan that excluded nothing should say so.",
            "physio.banned_movements")
    for inj in physio.undiagnosed_injuries(p):
        add("Injuries", f"'{inj}' was treated as a precaution",
            "It names a symptom rather than a diagnosis, so the movements that "
            "load it were held back without anything having been established.",
            "The exclusions are a holding position and last until it is "
            "examined. Loading a joint that turns out to be damaged is not "
            "recoverable; a few weeks without those movements is.",
            "physio.undiagnosed_injuries")
    for inj in physio.unmapped_injuries(p):
        add("Injuries", f"'{inj}' was not planned around",
            "It is not in the injury map, so no movement was excluded for it.",
            "Have a clinician review the plan rather than assume it is covered.",
            "physio.unmapped_injuries")

    # ------------------------------------------------------------- logistics
    limit = physio.carried_hold_limit_h(p)
    add("Food safety", f"Carried food eaten within {limit} hours",
        f"At {p['ambient_c']} C with {STORAGE_WORDS[p['storage']]}, and you hold "
        f"lunch for {p['hold_hours']} hours.",
        "Cooked rice is capped tighter unless it is actively chilled, because "
        "the spores that matter survive cooking.",
        "physio.carried_hold_limit_h, physio.chilled")

    lifts = physio.tracked_lifts(p, plan)
    add("Measurement", f"Track the top set on {', '.join(lifts)}",
        (f"You set a strength goal on {', '.join(lifts)}."
         if physio.strength_goals(p) else
         f"No strength goal was set, so the two compound lifts carrying the most "
         f"sets in your own plan stand in. Their top set moves before anything "
         f"else does."),
        "These are read out of the plan. The previous version named two fixed "
        "lifts, which was a claim about a plan the engine had not looked at.",
        "physio.tracked_lifts")

    ea, ffm = physio.energy_availability(p, weekly_kcal)
    add("Energy availability", f"{ea} kcal per kg of fat-free mass a day",
        f"Intake less the cost of training, over an estimated {ffm} kg of "
        f"fat-free mass. Under {physio.ea_floor(p)} is where menstrual function "
        f"and bone formation are affected in women and androgen output in men.",
        "The fat-free mass figure comes from height and waist and carries "
        "about 5 percentage points of error, so this is a flag with its "
        "working shown, not a refusal.",
        "physio.energy_availability, physio.fat_free_mass_kg")

    if p.get("measured_tdee_kcal"):
        add("Energy", f"{p['measured_tdee_kcal']:.0f} calories is a measured "
                      f"figure, not a calculated one",
            "You ate a known average for several weeks and the scale decided "
            "what your maintenance is. That replaces the formula entirely.",
            "The formula is kept out of it. It was wrong by 17 per cent here, "
            "most of it in the term that credits calories for training days.",
            "physio.tdee")

    # ---------------------------------------------------------- body and sex
    r, flag = physio.waist_height_flag(p)
    bf_lo, bf_hi = physio.healthy_bodyfat_range(p)
    add("Body composition", f"Stop the deficit at "
                            f"{physio.deficit_stop_waist_cm(p):g} cm",
        f"Your waist-to-height ratio is {r:.2f} ({flag}); 0.50 is the guideline "
        f"for both sexes. Healthy body fat for you is {bf_lo} to {bf_hi} per cent.",
        "Waist-to-height rather than BMI, because BMI counts muscle as excess.",
        "physio.waist_height_flag, physio.healthy_bodyfat_range")

    sized = physio.size_goals(p)
    if sized:
        tape, photo = physio.tape_and_photo(sized)
        add("Body composition",
            ("Tape " + ", ".join(tape) if tape else "Nothing here takes a tape")
            + ("; photograph " + ", ".join(photo) if photo else ""),
            "A tape reads the girth of a limb or a torso. It cannot read one "
            "head of a muscle or one part of a chest, so the parts it cannot "
            "reach get a monthly photograph in the same light and pose "
            "instead.",
            "Not a tape on everything. The earlier version asked for a monthly "
            "tape measurement of the deltoids and the upper chest, which is "
            "not a measurement anyone can take, and a number nobody can take "
            "is worse than no number.",
            "physio.tape_and_photo")

    # ------------------------------------------------------------ what fired
    if violations:
        add("Checks", f"{len(violations)} problems were found and fixed",
            "; ".join(f"[{k}] {m}" for k, m in violations[:5])
            + (f"; and {len(violations) - 5} more" if len(violations) > 5 else "."),
            "", "audit.py")
    else:
        add("Checks", "The plan passed every check on this run",
            "Nothing in this plan broke a rule the checker enforces.", "", "audit.py")

    return e

def _below_the_range(plan, lo):
    """The muscles this plan leaves under the useful range, read off the plan.

    This sentence used to be typed in: it claimed "this plan gives triceps 5.5
    direct sets on purpose" while the plan gave triceps ZERO direct sets and
    5.5 of half-weight credit from pressing. A reader counted the exercises,
    found no triceps work at all, and the document was asserting a number about
    a plan it had not looked at. So it is computed now, and the distinction
    between a muscle trained lightly on purpose and one with no direct work at
    all is stated rather than blurred.
    """
    direct, indirect = {}, {}
    for exs in plan["week"].values():
        for e in exs:
            direct[e["muscle"]] = direct.get(e["muscle"], 0) + e["sets"]
            for m in e.get("also", []):
                indirect[m] = indirect.get(m, 0) + e["sets"] * 0.5
    under = []
    for m in sorted(set(direct) | set(indirect)):
        tot = direct.get(m, 0) + indirect.get(m, 0)
        if tot < lo:
            under.append((m, direct.get(m, 0), indirect.get(m, 0), tot))
    if not under:
        return (f"Not a floor on every muscle, and this plan happens to keep "
                f"every muscle at or above {lo} sets anyway.")
    parts = []
    for m, dd, ii, tot in under:
        if dd == 0:
            parts.append(f"{m} has no direct work at all and {ii:g} sets of "
                         f"half-weight credit from other lifts")
        else:
            parts.append(f"{m} has {dd:g} direct sets and {ii:g} of credit, "
                         f"{tot:g} in all")
    return ("Not a floor on every muscle. Enforcing one would add sets purely "
            "to reach a number. Below the range here: " + "; ".join(parts) + ".")

def maintenance_lines(p, tdee):
    """How the maintenance figure was arrived at, as document bullets.

    One function, because this was printed in two places and fixed in one. On
    9 October the Energy entry below was corrected to say that a measured
    figure replaces the formula. The same facts are also listed in the
    document's "Where the numbers come from" section, which kept printing

        Basal rate 1759 calories
        Activity multiplier 1.45
        Total daily requirement 2354 calories

    for a person whose maintenance never went through that formula: 1759 x 1.45
    is 2551. One document said the formula was not used and then set out its
    parts, and a reader multiplying them got a third number. The fix landed in
    one printer and not the other because nothing tied them together.
    """
    if p.get("measured_tdee_kcal"):
        added = tdee - float(p["measured_tdee_kcal"])
        return [f"Maintenance {tdee:.0f} calories, measured rather than "
                f"calculated: {float(p['measured_tdee_kcal']):.0f} from your own "
                f"weight and intake over five weeks, plus {added:.0f} for what "
                f"you added outside the gym afterwards.",
                f"The Mifflin-St Jeor equation and its activity multiplier are "
                f"not used for you. They would have said "
                f"{physio.bmr(p) * physio.activity_factor(p):.0f}, which is "
                f"{physio.bmr(p) * physio.activity_factor(p) - tdee:+.0f} against "
                f"what you actually burn."]
    formula = physio.bmr(p) * physio.activity_factor(p)
    lines = [f"Basal rate {physio.bmr(p):.0f} calories, from the Mifflin-St Jeor "
             f"equation using sex, weight, height and age.",
             f"Activity multiplier {physio.activity_factor(p)}, built from a "
             f"{JOB_WORDS[p['job']]} job, {p['days']} training days and "
             f"{p['steps']} steps a day, giving {formula:.0f}."]
    # Anything the person listed outside the gym is priced and added on top of
    # the formula. Without this line the document showed a basal rate and a
    # multiplier whose product was 71 calories short of the requirement printed
    # beside them, and a reader with a calculator found the gap.
    added = tdee - formula
    if abs(added) >= 1:
        lines.append(f"What you listed outside the gym adds {added:+.0f}, "
                     f"for {tdee:.0f}.")
    return lines
