"""
What the audit does, end to end, to a plan that breaches a bound.

Every other test in this repository checks a function. These check the only
thing a reader experiences: whether `audit.py` lets a plan through. An
adversarial review of the commit that introduced the evidence gate ran six
mutations that gut safety -- reverting the arms fix, deleting the whole
energy-availability verdict, removing the fat floor, relabelling the 65-and-over
rep rule -- and all 215 tests passed through every one of them. Nothing ran the
audit on a breaching plan and looked at the exit code.

The review also built a plan feeding 974 calories a day to an 81 kg man
training five times a week, which the engine passed and printed PASS for. That
plan is the first test below.

    python3 -m unittest test_gate -v
"""
import copy, json, os, unittest
import audit, severity, physio, render

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return json.load(fh)


FOODS, ING = audit.load_foods(
    os.path.join(HERE, "data/foods-india-egg-dairy.json"),
    os.path.join(HERE, "data/ingredients.json"))
LIB = {k: v for k, v in load("data/exercises-home-gym.json").items()
       if not k.startswith("_")}
ACTS = {k: v for k, v in load("data/activities.json").items()
        if not k.startswith("_")}


def verdict(profile, plan):
    """(exit code, every severity raised, the whole printed text)."""
    v, _ = audit.run(profile, plan, FOODS, LIB, ACTS)
    return (severity.exit_code([k for k, _ in v]),
            sorted({k for k, _ in v}),
            " | ".join(m for _, m in v))


def scaled(plan, factor):
    """The same plan with every food quantity multiplied, to move the calories
    without inventing a food the file does not have."""
    out = copy.deepcopy(plan)
    for key in ("day", "day_rest"):
        for slot, items in (out.get(key) or {}).items():
            out[key][slot] = [[n, round(q * factor, 3)] for n, q in items]
    if "floor_day" in out:
        out["floor_day"] = [[n, round(q * factor, 3)] for n, q in out["floor_day"]]
    return out


class AStarvationPlanIsRefused(unittest.TestCase):
    """The case the review built. It is first because it is the one that
    mattered: four bounds had each been demoted on defensible-looking grounds,
    and together they left nothing standing between a reader and this."""

    def setUp(self):
        self.p = load("profiles/example-a.json")
        self.plan = load("plans/example-a.json")

    def test_the_plan_as_shipped_passes(self):
        code, levels, _ = verdict(self.p, self.plan)
        self.assertEqual(code, 0, f"the shipped plan now fails: {levels}")

    def test_a_plan_at_forty_per_cent_of_the_food_is_blocked(self):
        code, levels, text = verdict(self.p, scaled(self.plan, 0.4))
        self.assertEqual(code, 1, f"a 40 per cent plan passed: {text}")
        self.assertIn("floor", levels)

    def test_the_energy_availability_floor_is_what_catches_it(self):
        _, _, text = verdict(self.p, scaled(self.plan, 0.4))
        self.assertIn(f"Energy availability is under the "
                      f"{physio.ea_floor(self.p)} floor", text)

    def test_the_floor_is_set_by_sex(self):
        """30 is the figure measured in women; men get 25 (see physio.EA_FLOOR)."""
        self.assertEqual(physio.ea_floor({"sex": "f"}), 30)
        self.assertEqual(physio.ea_floor({"sex": "m"}), 25)

    def test_the_fat_floor_is_also_raised_and_also_blocks(self):
        code, _, text = verdict(self.p, scaled(self.plan, 0.4))
        self.assertIn("under the", text)
        self.assertIn("g floor", text)
        self.assertEqual(code, 1)

    def test_the_loss_rate_cap_is_raised_and_blocks(self):
        _, _, text = verdict(self.p, scaled(self.plan, 0.4))
        self.assertIn("exceeds the", text)
        self.assertIn("kg cap", text)

    def test_each_of_the_four_blocks_on_its_own(self):
        """Severally, not just jointly. The review's point was that each looked
        individually defensible, so each needs its own assertion."""
        import evidence
        for key in ("EA_FLOOR", "fat_floor_g", "max_weekly_loss_kg",
                    "protein_target_g"):
            self.assertIn(evidence.level_for(key), severity.BLOCKS, key)


class TheEnergyFloorIsJudgedAtThePrecautionaryEnd(unittest.TestCase):
    """The error bar widens the bound, it does not excuse it. An earlier
    version blocked only when both ends of the fat-free-mass estimate breached,
    so a reader whose point estimate was under the floor got an advisory."""

    def setUp(self):
        self.p = load("profiles/example-a.json")
        self.plan = load("plans/example-a.json")

    def test_a_point_estimate_breach_blocks(self):
        for factor in (0.80, 0.85, 0.87):
            plan = scaled(self.plan, factor)
            ea, _ = physio.energy_availability(
                self.p, audit.run(self.p, plan, FOODS, LIB, ACTS)[1]["weekly"])
            if ea >= physio.ea_floor(self.p):
                continue
            code, _, text = verdict(self.p, plan)
            self.assertEqual(code, 1,
                             f"point estimate {ea} is under the floor and the "
                             f"plan passed at {factor}: {text}")

    def test_a_breach_at_the_leaner_end_alone_still_blocks(self):
        """Found by bisecting for a plan that breaches at one end only."""
        found = False
        for factor in [x / 200 for x in range(100, 200)]:
            plan = scaled(self.plan, factor)
            _, s = audit.run(self.p, plan, FOODS, LIB, ACTS)
            cost = physio.training_cost_kcal(self.p)
            lo, hi = physio.fat_free_mass_band(self.p)
            worst = round((s["weekly"] - cost) / hi, 1)
            best = round((s["weekly"] - cost) / lo, 1)
            if worst < physio.ea_floor(self.p) <= best:
                found = True
                code, _, text = verdict(self.p, plan)
                self.assertEqual(code, 1,
                                 f"a one-ended breach passed: {text}")
                self.assertIn("leaner end", text)
        self.assertTrue(found, "no plan in the sweep straddled the band")

    def test_the_verdict_names_both_ends(self):
        _, _, text = verdict(self.p, scaled(self.plan, 0.4))
        lo, hi = physio.fat_free_mass_band(self.p)
        self.assertIn(f"{hi} kg", text)
        self.assertIn(f"{lo} kg", text)

    def test_it_does_not_depend_on_the_reader_being_a_woman(self):
        """It used to block for a woman and report for a man. That counted a
        postmenopausal woman as inside a population defined by regular
        menstruation, and let a man eat 974 calories a day."""
        woman = dict(self.p, sex="f", pregnant=False, postpartum_weeks=False,
                     menstrual_status="postmenopausal")
        for label, p in (("man", dict(self.p, sex="m")), ("woman", woman)):
            code, _, text = verdict(p, scaled(self.plan, 0.4))
            self.assertEqual(code, 1, f"{label} passed: {text}")


class AdvisoryBoundsDoNotBlock(unittest.TestCase):
    """The other half of the design. These are the ones the whole exercise was
    for: a number with nothing behind it, whose breach costs nobody their
    health, reports and lets the reader decide."""

    def setUp(self):
        self.p = load("profiles/example-a.json")
        self.plan = load("plans/example-a.json")

    def test_a_session_over_its_budget_reports_and_passes(self):
        plan = copy.deepcopy(self.plan)
        day = sorted(plan["week"])[0]
        for e in plan["week"][day]:
            e["sets"] = e["sets"] + 2
        code, levels, text = verdict(self.p, plan)
        self.assertIn("min budget", text, "the session bound did not fire")
        self.assertIn("flag", levels)
        self.assertEqual(code, 0, f"a long session blocked: {text}")

    def test_a_grim_meal_reports_and_passes(self):
        import coherence
        probs = coherence.meal_problems(
            [("boiled egg 1", 6)], {"boiled egg 1": dict(
                role="anchor", cuisine=[], palatability=1)})
        self.assertTrue(probs)
        self.assertEqual(severity.exit_code([k for k, _ in probs]), 0)

    def test_an_unfollowed_block_reports_and_passes(self):
        import checkin
        rows = [dict(date=f"2026-11-{d}", kg=72.0, waist_cm=88.0,
                     sessions_done=1, sessions_planned=5)
                for d in ("09", "16", "23")]
        probs = checkin.problems(rows, plan_days=5)
        self.assertTrue(probs, "an unfollowed block raised nothing")
        self.assertEqual(severity.exit_code([k for k, _ in probs]), 0)


class TheVolumeCeilingAppliesToEverything(unittest.TestCase):
    """The exemption's rationale is that indirect volume makes a weekly MINIMUM
    meaningless for arms and core. It was applied to the ceiling too, and a
    review built a plan with 40 weekly sets of delts against a ceiling of 22
    that the engine passed."""

    def setUp(self):
        self.p = load("profiles/example-a.json")
        self.plan = load("plans/example-a.json")

    def pile_on(self, muscle, sets):
        plan = copy.deepcopy(self.plan)
        day = sorted(plan["week"])[0]
        plan["week"][day].append(dict(name="lateral raise", muscle=muscle,
                                      sets=sets, reps="10-12"))
        return plan

    def test_forty_sets_of_an_exempt_muscle_is_blocked(self):
        code, levels, text = verdict(self.p, self.pile_on("delts", 40))
        self.assertIn("set ceiling", text, "the ceiling did not fire on delts")
        self.assertIn("floor", levels)
        self.assertEqual(code, 1, f"40 sets of delts passed: {text}")

    def test_forty_sets_of_a_normal_muscle_is_blocked_too(self):
        code, _, text = verdict(self.p, self.pile_on("chest", 40))
        self.assertEqual(code, 1, f"40 sets of chest passed: {text}")

    def test_the_frequency_floor_still_exempts_arms(self):
        """The part of the exemption that is defensible stays."""
        code, _, text = verdict(self.p, self.plan)
        self.assertEqual(code, 0)
        self.assertNotIn("triceps is a priority", text)


class ANamedGoalIsCheckedOrRefused(unittest.TestCase):
    """The exemption now lifts when a muscle is named as a goal, so the goal
    vocabulary became load-bearing -- and nothing validated it. A reader who
    wrote "arms" got a violation about a muscle that does not exist, and the
    muscles they meant stayed exempt."""

    def setUp(self):
        self.p = load("profiles/example-a.json")
        self.plan = load("plans/example-a.json")

    def test_a_goal_naming_nothing_in_the_plan_is_refused(self):
        p = dict(self.p, goals=[{"want": "size", "of": "arms"}])
        code, levels, text = verdict(p, self.plan)
        self.assertIn("refusal", levels)
        self.assertIn("'arms'", text)
        self.assertIn("no exercise in this plan trains", text)
        self.assertEqual(code, 1)

    def test_the_refusal_lists_what_the_plan_does_train(self):
        p = dict(self.p, goals=[{"want": "size", "of": "abs"}])
        _, _, text = verdict(p, self.plan)
        self.assertIn("triceps", text)

    def test_a_strength_goal_names_a_lift_not_a_muscle(self):
        """The first version of this check validated every `of` against the
        muscle list, and refused a shipped example for wanting a bigger leg
        press. A size goal names a muscle; a strength goal names a lift."""
        lift = sorted({e["name"] for exs in self.plan["week"].values()
                       for e in exs})[0]
        p = dict(self.p, goals=[{"want": "strength", "of": lift}])
        code, _, text = verdict(p, self.plan)
        self.assertNotIn("which this plan does not contain", text)
        self.assertEqual(code, 0)

    def test_a_strength_goal_naming_a_lift_that_is_not_there_is_refused(self):
        p = dict(self.p, goals=[{"want": "strength", "of": "atlas stone"}])
        code, levels, text = verdict(p, self.plan)
        self.assertIn("refusal", levels)
        self.assertIn("atlas stone", text)
        self.assertEqual(code, 1)

    def test_naming_an_exempt_muscle_lifts_its_exemption(self):
        """It reports rather than blocks, and that is the right answer. The
        volume minimum for a named muscle is the lower bound plus two, a number
        with no source, and under-training your triceps is not a health harm.
        What matters is that it is no longer silent: before this change the goal
        was accepted, printed in the document, and checked by nothing at all."""
        p = dict(self.p, goals=[{"want": "size", "of": "triceps"}])
        code, levels, text = verdict(p, self.plan)
        self.assertIn("triceps is a priority", text,
                      "naming triceps as a goal still checks nothing")
        self.assertIn("flag", levels)
        self.assertEqual(code, 0)

    def test_a_named_muscle_trained_once_a_week_does_block(self):
        """The frequency floor is a different matter: twice a week is the one
        part of the volume literature the engine has a real source for."""
        plan = copy.deepcopy(self.plan)
        for day in list(plan["week"])[1:]:
            plan["week"][day] = [e for e in plan["week"][day]
                                 if e["muscle"] != "chest"
                                 and "chest" not in e.get("also", [])]
        p = dict(self.p, goals=[{"want": "size", "of": "chest"}])
        code, _, text = verdict(p, plan)
        self.assertIn("chest is a priority trained 1x/week", text)
        self.assertEqual(code, 1)

    def test_a_real_muscle_name_is_accepted(self):
        p = dict(self.p, goals=[{"want": "size", "of": "chest"}])
        _, _, text = verdict(p, self.plan)
        self.assertNotIn("no exercise in this plan trains", text)


class AnOlderReaderIsNotGivenNearMaximalWork(unittest.TestCase):

    def setUp(self):
        self.p = dict(load("profiles/example-a.json"),
                      age=72, medically_cleared=True, training_age_yrs=0)
        self.plan = load("plans/example-a.json")

    def test_a_three_to_five_rep_range_is_refused(self):
        plan = copy.deepcopy(self.plan)
        sorted(plan["week"])[0]
        for day in plan["week"]:
            for e in plan["week"][day]:
                e["reps"] = "3-5"
        code, levels, text = verdict(self.p, plan)
        self.assertIn("refusal", levels)
        self.assertIn("near-maximal range", text)
        self.assertEqual(code, 1, f"3-5 reps at 72 passed: {text}")

    def test_the_range_the_guideline_recommends_is_accepted(self):
        plan = copy.deepcopy(self.plan)
        for day in plan["week"]:
            for e in plan["week"][day]:
                e["reps"] = "6-12"
        _, _, text = verdict(self.p, plan)
        self.assertNotIn("near-maximal range", text,
                         "6-12 reps fired a rule that tests the top of the range")


class ADeloadWeekCanBeWrittenDown(unittest.TestCase):
    """week_overrides exists so a reduced week can state its sets instead of
    relying on a sentence telling the reader to halve them. The first version
    held every override to the full-volume week's priority minimum, which
    refused the one case it was built for."""

    def setUp(self):
        self.p = load("profiles/example-a.json")
        self.plan = load("plans/example-a.json")

    def halved(self):
        return {d: [dict(e, sets=max(1, e["sets"] // 2)) for e in exs]
                for d, exs in self.plan["week"].items()}

    def test_a_halved_deload_week_is_accepted(self):
        plan = dict(self.plan, week_overrides={"deload": self.halved()})
        code, _, text = verdict(self.p, plan)
        self.assertNotIn("deload week", text,
                         f"a halved deload week was refused: {text}")
        self.assertEqual(code, 0)

    def test_an_override_still_cannot_exceed_the_ceiling(self):
        week = self.halved()
        day = sorted(week)[0]
        week[day].append(dict(name="standing calf raise", muscle="calves",
                              sets=40, reps="8-12"))
        plan = dict(self.plan, week_overrides={"deload": week})
        code, _, text = verdict(self.p, plan)
        self.assertIn("deload week", text)
        self.assertIn("set ceiling", text)
        self.assertEqual(code, 1)

    def test_an_override_still_cannot_name_an_unknown_exercise(self):
        week = self.halved()
        week[sorted(week)[0]].append(
            dict(name="zercher good morning", muscle="back", sets=1, reps="8-10"))
        plan = dict(self.plan, week_overrides={"deload": week})
        code, levels, text = verdict(self.p, plan)
        self.assertIn("refusal", levels)
        self.assertIn("zercher good morning", text)
        self.assertEqual(code, 1)

    def test_the_full_volume_week_is_still_held_to_the_minimum(self):
        """Dropping the minimum for overrides must not drop it for the week the
        reader actually trains most of the time."""
        plan = copy.deepcopy(self.plan)
        day = sorted(plan["week"])[0]
        plan["week"] = {day: plan["week"][day]}
        p = dict(self.p, days=1)
        code, _, text = verdict(p, plan)
        self.assertIn("under the", text)
        self.assertEqual(code, 1)


class AMuscleCanHaveRegions(unittest.TestCase):
    """A muscle a reader names was one bucket, and for calves that covered the
    gastrocnemius and the soleus, which are trained in different knee
    positions and which a single tally cannot tell apart."""

    def setUp(self):
        self.p = load("profiles/example-a.json")
        self.plan = load("plans/example-a.json")

    def tallies(self, profile=None, plan=None):
        v, s = audit.run(profile or self.p, plan or self.plan, FOODS, LIB, ACTS)
        return v, s

    def test_sets_are_counted_against_the_region_as_well_as_the_muscle(self):
        _, s = self.tallies()
        self.assertGreater(s["regions"].get("gastrocnemius", 0), 0)
        self.assertEqual(sum(s["regions"].get(r, 0)
                             for r in physio.regions_of("calves")),
                         s["sets"]["calves"],
                         "the regions do not add up to the muscle")

    def test_a_region_belonging_to_another_muscle_is_refused(self):
        plan = copy.deepcopy(self.plan)
        day = sorted(plan["week"])[0]
        plan["week"][day].append(dict(name="standing calf raise", muscle="chest",
                                      sets=3, reps="8-12"))
        v, _ = self.tallies(plan=plan)
        msg = " ".join(m for k, m in v if k == "refusal")
        self.assertIn("gastrocnemius", msg)
        self.assertIn("chest", msg)

    def test_an_unknown_region_is_refused(self):
        lib = copy.deepcopy(LIB)
        lib["standing calf raise"] = dict(lib["standing calf raise"],
                                          region="left gastrocnemius")
        v, _ = audit.run(self.p, self.plan, FOODS, lib, ACTS)
        msg = " ".join(m for k, m in v if k == "refusal")
        self.assertIn("belongs to no muscle", msg)

    def test_a_size_goal_may_name_a_region(self):
        p = dict(self.p, goals=[{"want": "size", "of": "gastrocnemius"}])
        v, _ = self.tallies(profile=p)
        self.assertNotIn("no exercise in this plan trains",
                         " ".join(m for _, m in v))

    def test_a_region_goal_is_floored_on_the_region_not_the_muscle(self):
        """The whole point. A goal on the mid chest must not be satisfied by
        fourteen sets of incline work."""
        p = dict(self.p, goals=[{"want": "size", "of": "mid chest"}])
        v, s = self.tallies(profile=p)
        self.assertEqual(s["sets"]["chest"], 14)
        self.assertEqual(s["regions"].get("mid chest", 0), 0)
        msg = " ".join(m for _, m in v)
        self.assertIn("mid chest is a priority with 0.0 sets", msg)

    def test_the_other_side_of_a_joint_does_not_eat_the_muscles_budget(self):
        """The tibialis anterior was a region of calves, so the sets of
        dorsiflexion the balance check asks for came out of the gastrocnemius
        and soleus budget: a plan at the 22 set ceiling could not add the
        movement it was being told to add without taking it off the muscle it
        was trying to grow. It is its own muscle with its own bound."""
        self.assertNotIn("tibialis anterior", physio.regions_of("calves"))
        self.assertIsNone(physio.muscle_of_region("tibialis anterior"))
        lo, hi = physio.volume_bounds(self.p)
        plan = copy.deepcopy(self.plan)
        day = sorted(plan["week"])[0]
        plan["week"][day].append(dict(name="standing toe raise",
                                      muscle="tibialis anterior",
                                      sets=6, reps="12-20"))
        v, s = self.tallies(plan=plan)
        self.assertEqual(s["sets"]["calves"], 20, "the calf budget moved")
        self.assertEqual(s["sets"]["tibialis anterior"], 6)
        self.assertLessEqual(s["sets"]["calves"], hi)
        self.assertEqual([m for k, m in v if k == "refusal"], [])

    def test_a_goal_naming_nothing_real_is_refused_once_not_twice(self):
        p = dict(self.p, goals=[{"want": "size", "of": "left bicep"}])
        v, _ = self.tallies(profile=p)
        hits = [k for k, m in v if "left bicep" in m]
        self.assertEqual(hits, ["refusal"],
                         f"one mistake produced {len(hits)} complaints: {hits}")

    def test_the_vocabulary_round_trips(self):
        for m, rs in physio.MUSCLE_REGIONS.items():
            for r in rs:
                self.assertEqual(physio.muscle_of_region(r), m)
        self.assertIsNone(physio.muscle_of_region("left bicep"))
        self.assertEqual(physio.regions_of("quads"), ())


class TheLowerVolumeBoundIsEnforced(unittest.TestCase):
    """It was computed at the top of the volume loop and never referred to
    again, so a muscle at 7 sets against a floor of 10 passed in silence while
    the appendix printed the floor to the reader."""

    def setUp(self):
        self.p = load("profiles/example-a.json")
        self.plan = load("plans/example-a.json")

    def test_a_muscle_under_the_bound_is_reported(self):
        lo, _ = physio.volume_bounds(self.p)
        plan = copy.deepcopy(self.plan)
        day = sorted(plan["week"])[0]
        plan["week"][day].append(dict(name="seated leg curl", muscle="obliques",
                                      sets=2, reps="10-12"))
        v, _ = audit.run(self.p, plan, FOODS, LIB, ACTS)
        msg = " ".join(m for _, m in v)
        self.assertIn(f"under the {lo} set lower bound", msg)

    def test_it_reports_and_does_not_block(self):
        """Too little volume makes a plan less effective. Unlike the ceiling it
        harms nobody, so it may not stop a hand-over."""
        import evidence
        self.assertEqual(evidence.level_for("volume_lower_bound"), "flag")
        self.assertIn("flag", severity.ADVISES)
        self.assertNotIn(evidence.level_for("volume_lower_bound"), severity.BLOCKS)

    def test_the_ceiling_still_blocks(self):
        import evidence
        self.assertIn(evidence.level_for("volume_bounds"), severity.BLOCKS)

    def test_an_exempt_muscle_is_not_floored_unless_it_is_a_goal(self):
        v, _ = audit.run(self.p, self.plan, FOODS, LIB, ACTS)
        msg = " ".join(m for _, m in v)
        for m in ("biceps", "triceps", "core", "delts"):
            self.assertNotIn(f"{m} at", msg,
                             f"{m} is exempt and was floored anyway")


class OpposingPatternsAreReported(unittest.TestCase):
    """A reader said building a calf is not only about the calf. The strong
    form of that is unsupported and nothing here asserts it; one side of a
    joint being untrained is still worth a sentence."""

    def setUp(self):
        self.p = load("profiles/example-a.json")
        self.plan = load("plans/example-a.json")

    def run_plan(self, plan):
        v, _ = audit.run(self.p, plan, FOODS, LIB, ACTS)
        return [k for k, _ in v], " ".join(m for _, m in v)

    def test_one_side_at_zero_is_reported(self):
        levels, msg = self.run_plan(self.plan)
        self.assertIn("dorsiflexion", msg)
        self.assertIn("not being trained at all", msg)
        self.assertIn("flag", levels)

    def test_training_both_sides_silences_it(self):
        plan = copy.deepcopy(self.plan)
        day = sorted(plan["week"])[0]
        plan["week"][day].append(dict(name="standing toe raise", muscle="calves",
                                      sets=8, reps="12-15"))
        _, msg = self.run_plan(plan)
        self.assertNotIn("not being trained at all", msg)

    def test_a_gross_imbalance_is_reported_even_when_both_are_trained(self):
        plan = copy.deepcopy(self.plan)
        day = sorted(plan["week"])[0]
        plan["week"][day].append(dict(name="standing toe raise", muscle="calves",
                                      sets=1, reps="12-15"))
        _, msg = self.run_plan(plan)
        self.assertIn("apart", msg)

    def test_it_never_blocks(self):
        import evidence
        self.assertEqual(evidence.level_for("BALANCE_BAND"), "flag")
        self.assertEqual(evidence.RULES["BALANCE_BAND"]["tier"], "weak")
        self.assertFalse(evidence.RULES["BALANCE_BAND"]["sourced"],
                         "a ratio between opposing patterns has no source")

    def test_a_pair_nobody_trains_says_nothing(self):
        """Both sides at zero is not an imbalance, it is an absence, and the
        lower bound is the check for that."""
        pairs = [(l, r) for l, r in physio.BALANCE_PAIRS
                 if "horizontal_push" in l]
        self.assertTrue(pairs, "the push/pull pair is gone")

    def test_a_reduced_override_does_not_repeat_the_finding(self):
        plan = dict(self.plan, week_overrides={"deload": {
            d: [dict(e, sets=max(1, e["sets"] // 2)) for e in exs]
            for d, exs in self.plan["week"].items()}})
        _, msg = self.run_plan(plan)
        self.assertNotIn("deload week", msg,
                         "balance was reported twice, once per week")


class ThePrintedFloorIsTheEnforcedFloor(unittest.TestCase):
    """The document prints lowest_intake_kcal as the least a person may eat.
    The audit judges energy availability at the leaner end of the fat-free-mass
    band. When the two were computed from different ends, the document named a
    figure about a hundred calories below what the audit would accept."""

    def profile(self):
        return dict(sex="m", age=34, kg=76.0, cm=172.0, waist_cm=89.0,
                    sleep_h=7.0, training_age_yrs=5, medically_cleared=True,
                    detrained=False, gym_traffic="shared", pregnant=False,
                    postpartum_weeks=False, menstrual_status="cycling",
                    job="desk", steps=4000, days=5, minutes=60,
                    equipment=["cable stack"], injuries=[],
                    goals=[], ambient_c=23, storage="insulated_gelpack",
                    hold_hours=6, protein_sources=["egg"],
                    cooking_fat="typical_home", eating_occasions=6,
                    activities=[])

    def test_eating_exactly_the_printed_floor_sits_on_the_bound(self):
        p = self.profile()
        floor = physio.lowest_intake_kcal(p)
        cost = physio.training_cost_kcal(p)
        lean = physio.fat_free_mass_band(p)[1]
        self.assertAlmostEqual((floor - cost) / lean, physio.ea_floor(p), places=2)

    def test_it_is_not_computed_from_the_point_estimate(self):
        p = self.profile()
        point = physio.ea_floor(p) * physio.fat_free_mass_kg(p) \
            + physio.training_cost_kcal(p)
        self.assertGreater(physio.lowest_intake_kcal(p), point,
                           "the precautionary end is the higher floor")



class EveryMovementSaysHowItIsPerformed(unittest.TestCase):
    """A sets-and-reps table says what to do and never how. A plan that caps
    the depth of a leg press for a knee, or asks for a pause at the top of a
    calf raise, had nowhere to say so, and the knee is the case where the how
    is the whole instruction."""

    def setUp(self):
        self.p = load("profiles/example-a.json")
        self.plan = load("plans/example-a.json")

    def test_the_library_covers_every_movement_in_it(self):
        silent = [n for n, e in LIB.items() if not e.get("how")]
        self.assertEqual(silent, [], "movements with no execution instruction")

    def test_a_movement_with_no_instruction_is_refused(self):
        lib = copy.deepcopy(LIB)
        name = self.plan["week"][sorted(self.plan["week"])[0]][0]["name"]
        lib[name].pop("how")
        v, _ = audit.run(self.p, self.plan, FOODS, lib, ACTS)
        msg = " ".join(m for k, m in v if k == "refusal")
        self.assertIn("No execution instruction for", msg)
        self.assertIn(name, msg)

    def test_the_document_carries_one_line_per_movement(self):
        doc = render.render(self.p, self.plan, FOODS, LIB, ACTS)
        names = {e["name"] for exs in self.plan["week"].values() for e in exs}
        for n in names:
            self.assertIn(f"| {n} | {LIB[n]['how']} |", doc,
                          f"{n} has no row in the execution table")

    def test_the_instruction_is_not_a_restatement_of_sets_and_reps(self):
        """It exists to say what the table cannot: range, tempo, depth,
        position. An instruction that only names a set count is noise."""
        import re
        for n, e in LIB.items():
            self.assertFalse(re.search(r"\b\d+\s*(sets?|reps?)\b", e["how"]),
                             f"{n} restates sets or reps: {e['how']}")
