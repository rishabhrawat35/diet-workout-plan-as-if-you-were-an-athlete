"""
Physiology and intake tests.

The first group exists because the engine once read a person's sex and never
used it, assumed a cooking-fat practice, assumed an ambient temperature, and
reported its missing intake through a print statement rather than refusing.

    python3 -m unittest discover -p 'test_*.py'
"""
import unittest, subprocess, sys, os, json, tempfile
import physio as P, blocks, myths

HERE = os.path.dirname(os.path.abspath(__file__))


def person(**kw):
    d = dict(sex="m", age=30, kg=80.0, cm=178.0, waist_cm=95.0, sleep_h=7.0,
             training_age_yrs=5, medically_cleared=True,
             detrained=False, gym_traffic="shared", pregnant=False,
             postpartum_weeks=False, menstrual_status="cycling",
             job="desk", steps=9000, days=5, minutes=60,
             equipment=["cable stack"], injuries=[], goals=[{"want": "size", "of": "calves"}],
             ambient_c=23, storage="insulated_gelpack", hold_hours=6,
             protein_sources=["egg"], cooking_fat="typical_home",
             eating_occasions=6, activities=[])
    d.update(kw); return d


class IntakeGate(unittest.TestCase):
    def test_complete_profile_passes(self):
        self.assertTrue(P.require_context(person()))

    def test_every_required_field_is_load_bearing(self):
        """Two of these are asked only of women, so the fixture is run as both."""
        for sex in ("m", "f"):
            for f in P.required_for(person(sex=sex)):
                d = person(sex=sex); d[f] = None
                with self.assertRaises(P.IntakeIncomplete,
                                       msg=f"{f} not enforced for sex={sex}"):
                    P.require_context(d)

    def test_required_and_the_keys_the_code_reads_agree(self):
        """The one axis that had no coverage, which is where the bugs were.

        Every other enforcement mechanism in this engine fires on something the
        code can enumerate from itself: ledger.NARRATED enumerates functions,
        test_severity enumerates severity strings, contract.ALL enumerates
        document sections. REQUIRED was a hand-maintained list calibrated
        against the intake script rather than against what the modules read.

        Both halves of this test have a real defect behind them. `detrained`
        was read and not gated, so omitting it silently removed the four-week
        ramp. `eating_occasions` and `protein_sources` were gated and read
        nowhere, so the intake refused to run without an answer it then threw
        away.
        """
        import re
        mods = ("physio.py", "audit.py", "coherence.py", "blocks.py",
                "render.py", "ledger.py", "myths.py", "units.py")
        pat = re.compile(r"""p(?:rof)?\s*(?:\[\s*["'](\w+)["']\s*\]"""
                         r"""|\.get\(\s*["'](\w+)["'])""")
        read = set()
        for m in mods:
            with open(os.path.join(HERE, m)) as fh:
                for a, b in pat.findall(fh.read()):
                    read.add(a or b)

        known = set(P.REQUIRED) | set(P.NOT_GATED)
        ungated = sorted(read - known)
        self.assertEqual(ungated, [], "profile keys read but neither required "
                                      "nor listed in physio.NOT_GATED with a "
                                      "reason: " + ", ".join(ungated))

        unread = sorted(set(P.REQUIRED) - read)
        self.assertEqual(unread, [], "required fields that no module reads, so "
                                     "the intake refuses to run without an "
                                     "answer it then ignores: "
                                     + ", ".join(unread))

    def test_a_measured_maintenance_figure_overrides_the_formula(self):
        """The formula was 17% wrong for a real person. A measurement beats it."""
        p = person()
        formula = P.tdee(p)
        self.assertGreater(formula, 2000)
        self.assertEqual(P.tdee(dict(p, measured_tdee_kcal=2183)), 2183.0)
        # activity added since the measurement is added on top of it
        acts = {"walking, hills": {"met": 6.0, "aerobic": True, "aggravates": []}}
        q = dict(p, measured_tdee_kcal=2183,
                 activities=[{"do": "walking, hills", "minutes": 30, "times": 7}])
        self.assertGreater(P.tdee(q, acts), 2183.0)
        self.assertEqual(P.tdee(dict(p, measured_tdee_kcal=None)), formula)
        self.assertEqual(P.tdee(p), formula, "absent must leave the formula alone")

    def test_a_man_is_not_asked_whether_he_is_pregnant(self):
        self.assertNotIn("pregnant", P.required_for(person(sex="m")))
        self.assertIn("pregnant", P.required_for(person(sex="f")))

    def test_the_gate_raises_it_does_not_report(self):
        d = person(); d["equipment"] = None
        self.assertTrue(P.missing_context(d))
        self.assertRaises(P.IntakeIncomplete, P.require_context, d)


class Energy(unittest.TestCase):
    def test_bmr_differs_by_sex_by_exactly_166(self):
        self.assertAlmostEqual(P.bmr(person(sex="m")) - P.bmr(person(sex="f")), 166)

    def test_activity_factor_tracks_the_standard_table(self):
        for kw, want in [(dict(job="desk", days=0, steps=4000), 1.20),
                         (dict(job="desk", days=3, steps=6000), 1.375),
                         (dict(job="desk", days=5, steps=9000), 1.55),
                         (dict(job="physical", days=6, steps=12000), 1.90)]:
            self.assertLess(abs(P.activity_factor(person(**kw)) - want), 0.06)

    def test_home_cooking_costs_more_than_measured(self):
        gap = P.cooking_fat_g(person(cooking_fat="typical_home")) - \
              P.cooking_fat_g(person(cooking_fat="measured"))
        self.assertGreaterEqual(gap * 9 * 2, 100, "the error that was missed was ~210 kcal")


class ActivityAlreadyInTheMeasurement(unittest.TestCase):
    """The field prices energy and counts aerobic minutes. Deleting an entry to
    fix the first breaks the second: someone who walks every day comes out at
    zero aerobic minutes against a 150 minute floor."""

    ACTS = {"walking, brisk": {"met": 4.3, "aerobic": True, "in_steps": True,
                               "aggravates": []}}

    def walker(self, **kw):
        a = dict(do="walking, brisk", minutes=30, times=7)
        a.update(kw)
        return person(activities=[a], measured_tdee_kcal=2192)

    def test_an_already_measured_activity_is_priced_at_zero(self):
        self.assertEqual(
            P.activity_kcal(self.walker(already_measured=True), self.ACTS), 0.0)

    def test_an_added_activity_is_priced(self):
        self.assertGreater(P.activity_kcal(self.walker(), self.ACTS), 100)

    def test_it_still_counts_towards_the_aerobic_floor(self):
        mins = P.aerobic_minutes(self.walker(already_measured=True), self.ACTS)
        self.assertEqual(mins, 210)
        self.assertGreaterEqual(mins, P.AEROBIC_FLOOR_MIN)

    def test_the_flag_does_nothing_without_a_measured_figure(self):
        """With no measurement there is no figure for the activity to be inside
        of, and the in_steps rule is what applies."""
        p = self.walker(already_measured=True)
        p.pop("measured_tdee_kcal")
        self.assertEqual(P.activity_kcal(p, self.ACTS), 0.0)
        p2 = dict(p, activities=[dict(p["activities"][0], do="stair climbing")])
        acts = dict(self.ACTS, **{"stair climbing": {"met": 8.8, "aerobic": True,
                                                     "aggravates": []}})
        self.assertGreater(P.activity_kcal(p2, acts), 0)

    def test_the_tdee_drops_by_the_amount_it_was_double_counting(self):
        base = P.tdee(self.walker(), self.ACTS)
        fixed = P.tdee(self.walker(already_measured=True), self.ACTS)
        self.assertEqual(round(fixed), 2192)
        self.assertGreater(base - fixed, 100)


class Protein(unittest.TestCase):
    def test_deficit_floor_meets_the_breakpoint(self):
        self.assertAlmostEqual(P.protein_target_g(person(), True)[0] / 80, 1.9, places=2)

    def test_older_adults_need_more_not_less(self):
        self.assertGreater(P.protein_target_g(person(age=65), True)[0],
                           P.protein_target_g(person(age=30), True)[0])

    def test_distribution_needs_enough_sittings_not_all(self):
        self.assertTrue(P.distribution_ok([60, 34, 25, 33, 25, 2], person())[0])
        self.assertFalse(P.distribution_ok([150, 10, 10, 5, 5], person())[0])


class Sessions(unittest.TestCase):
    def test_a_shared_gym_costs_more_than_an_empty_one(self):
        self.assertGreater(P.sec_per_set(person(gym_traffic="shared")),
                           P.sec_per_set(person(gym_traffic="empty")))

    def test_pairing_buys_real_capacity(self):
        solo = P.session_minutes(person(), 18, 0)
        paired = P.session_minutes(person(), 18, 7)
        self.assertLess(paired, solo)
        self.assertLess(paired, 61)


class Injuries(unittest.TestCase):
    def test_lumbar_history_bans_spinal_loading(self):
        m = [x for x, _ in P.banned_movements(person(injuries=["lumbar disc"]))]
        self.assertIn("conventional deadlift", m)
        self.assertIn("sit-up", m)

    def test_unmapped_injuries_are_referred_not_swallowed(self):
        p = person(injuries=["torn meniscus"])
        self.assertEqual(P.banned_movements(p), [])
        self.assertTrue(any("torn meniscus" in r for r in P.refer_out(p)))

    def test_undiagnosed_pain_excludes_and_still_refers(self):
        """Every other key in the map names a diagnosis, so someone reporting
        pain nobody has examined got no exclusions and a line telling them so.
        It now gets both: the movements are held, and the referral stands."""
        p = person(injuries=["knee pain under load, undiagnosed"])
        m = [x for x, _ in P.banned_movements(p)]
        self.assertIn("leg extension", m)
        self.assertIn("deep leg press", m)
        self.assertTrue(any("symptom, not a diagnosis" in r
                            for r in P.refer_out(p)))

    def test_a_diagnosis_is_not_told_to_go_and_get_diagnosed(self):
        p = person(injuries=["patellofemoral pain syndrome, diagnosed 2024"])
        self.assertIn("sissy squat", [x for x, _ in P.banned_movements(p)])
        self.assertFalse(any("symptom, not a diagnosis" in r
                             for r in P.refer_out(p)))

    def test_the_chest_referral_does_not_say_nothing_can_be_done(self):
        """It said glandular tissue "does not respond at any body fat level",
        which a reader takes as untreatable. Fat loss is what it does not
        respond to."""
        r = " ".join(P.refer_out(person(chest_tissue_unassessed=True)))
        self.assertIn("does not reduce with fat loss", r)
        self.assertNotIn("does not respond at any body fat level", r)
        self.assertIn("examination", r)


class Refusals(unittest.TestCase):
    def test_minors_pregnancy_postpartum_and_uncleared_elderly(self):
        for kw in (dict(age=16), dict(pregnant=True), dict(postpartum_weeks=6),
                   dict(age=70, medically_cleared=False)):
            self.assertIsNotNone(P.life_stage_stop(person(**kw)), kw)

    def test_a_normal_adult_passes(self):
        self.assertIsNone(P.life_stage_stop(person()))


class Blocks(unittest.TestCase):
    def test_the_diet_break_lands_on_a_deload(self):
        p = person(detrained=True)
        rows = blocks.calendar(p, 2300, P.tdee(p))
        br = [r for r in rows if r.get("diet_break")]
        self.assertEqual(len(br), 1)
        self.assertEqual(br[0]["kind"], "deload",
                         "diet break must coincide with a deload, not float free")

    def test_a_deload_week_is_eaten_above_the_deficit(self):
        p = person()
        rows = blocks.calendar(p, 2300, P.tdee(p))
        dl = [r for r in rows if r["kind"] == "deload" and not r.get("diet_break")]
        self.assertTrue(all(r["kcal"] > 2300 for r in dl))

    def test_the_calendar_covers_every_week_exactly_once(self):
        p = person(detrained=True)
        rows = blocks.calendar(p, 2300, P.tdee(p))
        weeks = [w for r in rows for w in range(r["from"], r["to"] + 1)]
        self.assertEqual(weeks, list(range(1, 25)))

    def test_every_block_kind_carries_an_instruction(self):
        """A block label the reader cannot act on is a claim the plan does not back.

        The calendar printed "reintroduction" for four weeks and "build" for the
        rest, and no instruction anywhere in the document differed between them.
        """
        import itertools
        kinds = set()
        for age, ta, sleep, detr, inj in itertools.product(
                (18, 30, 55, 79), (0, 1, 3, 10), (5.0, 6.4, 7.0, 9.0),
                (True, False), ([], ["lumbar disc"])):
            p = person(age=age, training_age_yrs=ta, sleep_h=sleep,
                       detrained=detr, injuries=inj)
            kinds |= {r["kind"] for r in blocks.calendar(p, 2300, P.tdee(p))}
        missing = kinds - set(blocks.BLOCK_INSTRUCTION)
        self.assertEqual(missing, set(),
                         f"block kinds with no instruction: {sorted(missing)}")
        unused = set(blocks.BLOCK_INSTRUCTION) - kinds
        self.assertEqual(unused, set(),
                         f"instructions for kinds nothing emits: {sorted(unused)}")

    def test_every_calendar_build_can_produce_holds_its_invariants(self):
        """These were runtime checks in blocks.problems until they were moved here.

        They were checking the output of blocks.build against properties build
        guarantees by construction, so at runtime they could never fire -- a
        sweep of 10,416 profiles raised nothing. As tests they are worth
        keeping: they are what would catch a future edit to build. The sweep is
        trimmed here to the axes build actually branches on.
        """
        import itertools
        seen = 0
        for age, ta, sleep, detr, inj in itertools.product(
                (18, 30, 55, 79), (0, 1, 3, 10), (5.0, 6.4, 7.0, 9.0),
                (True, False), ([], ["lumbar disc"])):
            p = person(age=age, training_age_yrs=ta, sleep_h=sleep,
                       detrained=detr, injuries=inj)
            rows = blocks.calendar(p, 2300, P.tdee(p))
            seen += 1
            kinds = [r["kind"] for r in rows]
            self.assertIn("deload", kinds, p)
            if detr or inj:
                self.assertIn("reintroduction", kinds, p)
            self.assertTrue(any(r.get("diet_break") for r in rows), p)
            for r in rows:
                if r.get("diet_break"):
                    self.assertEqual(r["kind"], "deload", p)
            self.assertEqual(sum(r["to"] - r["from"] + 1 for r in rows), 24, p)
            gap, run = P.deload_every_weeks(p), 0
            for r in rows:
                if r["kind"] == "deload":
                    run = 0
                elif r["kind"] != "reintroduction":
                    run += r["to"] - r["from"] + 1
                    self.assertLessEqual(run, gap, p)
        self.assertEqual(seen, 256)


class GoalsOnlyTighten(unittest.TestCase):
    """A goal may add a bound. It may never remove one.

    This is the whole safety boundary of personalisation. Without it, a goal
    field is a place for a user to talk the engine out of its own floors --
    declare the right thing and the protein floor, the loss rate cap or an
    injury contraindication quietly stops applying.

    The first version of this test was vacuous, and was caught by planting a
    goal that raised the loss rate cap to 99 kg a week: the test passed. It ran
    only against the two shipped profiles, neither of which trips the loss cap,
    so there was no violation for the planted goal to remove. A monotonicity
    test proves nothing unless the baseline actually contains the violations a
    goal could loosen. Hence the stress cases below, and
    `test_every_protected_severity_is_actually_represented`, which fails if the
    baseline stops covering them.
    """

    # profile overrides -> a baseline that trips a different family of bounds
    CASES = {
        "clean":  dict(),
        "unsafe": dict(_profile="example-b"),
        "starve": dict(kg=110.0, steps=25000, days=6),
    }

    def _violations(self, overrides, goals):
        import audit
        strip = lambda d: {k: v for k, v in d.items() if not k.startswith("_")}
        o = dict(overrides)
        name = o.pop("_profile", "example-a")
        p = audit.load(os.path.join(HERE, f"profiles/{name}.json"))
        plan = audit.load(os.path.join(HERE, "plans/example-a.json"))
        foods = audit.load_foods(os.path.join(HERE, "data/foods-india-egg-dairy.json"),
                                 os.path.join(HERE, "data/ingredients.json"))[0]
        lib = strip(audit.load(os.path.join(HERE, "data/exercises-home-gym.json")))
        v, _ = audit.run(dict(p, goals=goals, **o), plan, foods, lib)
        return set(v)

    GOALS = ({"want": "size", "of": "calves"},
             {"want": "size", "of": "chest"},
             {"want": "fat_loss"},
             {"want": "endurance"},
             {"want": "strength", "of": "leg press"})

    def test_adding_a_goal_never_removes_a_violation(self):
        for case, overrides in self.CASES.items():
            none = self._violations(overrides, [])
            for goal in self.GOALS:
                got = self._violations(overrides, [goal])
                self.assertTrue(none <= got,
                                f"{case} with {goal} lost: {sorted(none - got)}")
            both = self._violations(overrides, list(self.GOALS))
            self.assertTrue(none <= both, f"{case} with all goals lost violations")

    def test_every_protected_severity_is_actually_represented(self):
        """Without this the test above can pass by having nothing to lose."""
        seen = set()
        for overrides in self.CASES.values():
            seen |= {k for k, _ in self._violations(overrides, [])}
        # `energy` was in this list and is no longer reachable from a profile
        # override. The only checks that still raise it are arithmetic
        # contradictions -- macros that do not sum to the calorie total, and
        # printed rows that do not add to the stated meal total -- and those
        # are properties of the food data, not of the profile or the goals. No
        # goal can create one and no goal can remove one, so asserting a
        # baseline raises it would be a check that cannot fire, which is the
        # defect class this repository has recorded six times.
        #
        # `flag` has replaced it, and it matters more than `energy` ever did:
        # it is where the energy-availability floor, the loss-rate cap, the fat
        # floor and the session-length bound now live, all four of them
        # reachable from a profile and all four of them things a goal must not
        # be able to talk the engine out of.
        for needed in ("safety", "floor", "flag", "distribution"):
            self.assertIn(needed, seen,
                          f"no baseline case raises '{needed}', so a goal that "
                          f"removed one would not be noticed")


class WeekOverrides(unittest.TestCase):
    """A block that states its own training week is audited like any other.

    The point of the extraction: an override that escaped the checks would be a
    prescription nobody audited, reaching a reader with the authority of one
    that was.
    """

    def setUp(self):
        import audit
        self.audit = audit
        self.p = audit.load(os.path.join(HERE, "profiles/example-a.json"))
        self.plan = audit.load(os.path.join(HERE, "plans/example-a.json"))
        self.foods = audit.load_foods(
            os.path.join(HERE, "data/foods-india-egg-dairy.json"),
            os.path.join(HERE, "data/ingredients.json"))[0]
        self.lib = {k: v for k, v in audit.load(
            os.path.join(HERE, "data/exercises-home-gym.json")).items()
            if not k.startswith("_")}

    def run_with(self, overrides):
        plan = dict(self.plan, week_overrides=overrides)
        v, _ = self.audit.run(self.p, plan, self.foods, self.lib)
        return v

    def test_a_plan_with_no_overrides_is_unchanged(self):
        base, _ = self.audit.run(self.p, self.plan, self.foods, self.lib)
        self.assertEqual(self.run_with({}), base)
        self.assertEqual(self.run_with(None), base)

    def test_an_exercise_the_library_does_not_know_is_caught_in_an_override(self):
        v = self.run_with({"deload": {"D1": [
            dict(name="zercher good morning", muscle="back", sets=3, reps="8-10")]}})
        msg = " ".join(m for k, m in v if k == "refusal")
        self.assertIn("zercher good morning", msg)
        self.assertIn("deload week", msg, "the override is not identified")

    def test_volume_past_the_ceiling_is_caught_in_an_override(self):
        v = self.run_with({"deload": {"D1": [
            dict(name="standing calf raise", muscle="calves", sets=40, reps="8-12")]}})
        msg = " ".join(m for k, m in v if k == "floor")
        self.assertIn("deload week", msg)
        self.assertIn("ceiling", msg)

    def test_a_block_kind_the_calendar_does_not_have_is_refused(self):
        v = self.run_with({"peaking": {"D1": [
            dict(name="leg press", muscle="quads", sets=3, reps="8-10")]}})
        msg = " ".join(m for k, m in v if k == "refusal")
        self.assertIn("peaking", msg)
        self.assertIn("reintroduction", msg, "the legal kinds are not listed")

    def test_a_legal_override_raises_nothing_of_its_own(self):
        base, _ = self.audit.run(self.p, self.plan, self.foods, self.lib)
        v = self.run_with({"deload": self.plan["week"]})
        extra = [m for k, m in v if "deload week" in m]
        self.assertEqual(extra, [], f"a copy of the audited week complained: {extra}")

    def test_the_override_does_not_change_the_reported_weekly_sets(self):
        """The summary numbers describe the full-volume week. An override is a
        different week, not extra volume in this one."""
        _, base = self.audit.run(self.p, self.plan, self.foods, self.lib)
        plan = dict(self.plan, week_overrides={"deload": self.plan["week"]})
        _, s = self.audit.run(self.p, plan, self.foods, self.lib)
        self.assertEqual(s["sets"], base["sets"])


class Myths(unittest.TestCase):
    def test_banned_claims_are_caught(self):
        self.assertEqual(len(myths.scan(["4 sets of calf raises",
                                         "this meal targets belly fat"])), 1)

    def test_a_clean_plan_scans_clean(self):
        self.assertEqual(myths.scan(["incline dumbbell press", "1 katori dal"]), [])

    def test_every_myth_has_a_confidence_and_an_answer(self):
        for src in (myths.DIET, myths.TRAINING):
            for claim, (conf, ans) in src.items():
                self.assertIn(conf, ("strong", "moderate", "weak"))
                self.assertTrue(ans.strip())

    def test_the_topics_actually_raised_are_covered(self):
        joined = " ".join({**myths.DIET, **myths.TRAINING}).lower()
        for topic in ("night", "cortisol", "soy", "region", "genetic", "calves"):
            self.assertIn(topic, joined, f"no standing answer covering {topic}")


class NoPersona(unittest.TestCase):
    """Nothing in the engine may be shaped around one individual."""

    # Every tracked file that could carry a person's details, worked out from
    # the repository rather than listed by hand.
    #
    # The list used to be hardcoded, and three things escaped it: DEFECTS.md,
    # which had the name of the person the plan was built for; nutrition.py and
    # checkdoc.py, added later and never added here; and the shipped example
    # profiles, which carried the same vertebral levels this test bans. A scope
    # that has to be remembered is a scope that goes stale, so it is derived.
    @staticmethod
    def _tracked():
        out = subprocess.run(["git", "ls-files"], cwd=HERE,
                             capture_output=True, text=True)
        if out.returncode != 0:
            return []
        keep = []
        for f in out.stdout.split():
            if f.endswith((".py", ".md", ".json")):
                keep.append(f)
        return keep

    # The terms themselves are NOT in this file, and the exemption that used to
    # let them be is gone with them.
    #
    # For three months this class held them as a literal tuple: a name, an
    # employer, a home city, a local brand and two vertebral levels, published
    # in a public repository by the test whose whole purpose is keeping them
    # out of one. The tracked scope deliberately skipped `test_*` files with
    # the comment "the tests name what they ban, necessarily", which exempted
    # the one file that was leaking. It is the defect class this repository
    # tracks, in its purest form: the check that protects something was
    # implemented by publishing it.
    #
    # They now live in privacy-terms.txt and privacy-handle.txt, both
    # gitignored, one term per line. A clean clone has neither, so the scan has
    # nothing to look for and says so instead of passing silently, and
    # `test_the_scanner_catches_a_planted_term` proves the mechanism works for
    # everyone regardless.
    TERMS_FILE = "privacy-terms.txt"
    HANDLE_FILE = "privacy-handle.txt"

    @classmethod
    def _terms(cls, name):
        path = os.path.join(HERE, name)
        if not os.path.exists(path):
            return ()
        with open(path, encoding="utf-8") as fh:
            return tuple(l.strip().lower() for l in fh if l.strip()
                         and not l.startswith("#"))

    @staticmethod
    def _hits(text, terms):
        low = text.lower()
        return [t for t in terms if t in low]

    def test_the_scan_covers_every_tracked_file(self):
        """If this finds nothing to scan, the test above proves nothing."""
        files = self._tracked()
        self.assertGreater(len(files), 20,
                           "the file list came back empty or tiny, so the "
                           "privacy scan was not actually looking at anything")
        for expected in ("physio.py", "render.py", "DEFECTS.md", "README.md",
                         "nutrition.py", "checkdoc.py"):
            self.assertIn(expected, files, f"{expected} is not being scanned")

    def test_no_private_identifier_appears_anywhere(self):
        terms = self._terms(self.TERMS_FILE)
        if not terms:
            self.skipTest(f"no {self.TERMS_FILE}; nothing to scan for. Write "
                          f"one term per line to scan this checkout.")
        for f in self._tracked():
            with open(os.path.join(HERE, f), encoding="utf-8") as fh:
                hits = self._hits(fh.read(), terms)
            self.assertEqual(hits, [], f"{hits} found in {f}")

    def test_the_repo_handle_stays_out_of_the_code(self):
        terms = self._terms(self.HANDLE_FILE)
        if not terms:
            self.skipTest(f"no {self.HANDLE_FILE}; nothing to scan for.")
        for f in [c for c in self._tracked() if c != "README.md"]:
            with open(os.path.join(HERE, f), encoding="utf-8") as fh:
                hits = self._hits(fh.read(), terms)
            self.assertEqual(hits, [], f"{hits} found in {f}; only README may "
                                       f"carry the repository URL")

    def test_the_scanner_catches_a_planted_term(self):
        """The mechanism, verified without a term list.

        A clean clone skips the two scans above, so without this the privacy
        check would be untested for everyone but the one person holding the
        list. The planted term is synthetic, so it can never match a real one.
        """
        planted = "qzprivatesentinelzq"
        fd, path = tempfile.mkstemp(suffix=".py", dir=HERE)
        try:
            with os.fdopen(fd, "w") as fh:
                fh.write(f"# {planted.upper()} appears here\n")
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(self._hits(fh.read(), (planted,)), [planted],
                                 "the scanner missed a term planted in a file")
            self.assertEqual(self._hits("nothing to see", (planted,)), [],
                             "the scanner reported a term that is not there")
        finally:
            os.unlink(path)

    def test_the_term_files_are_not_tracked(self):
        """Writing the list back into the repository is the original defect."""
        out = subprocess.run(["git", "ls-files"], cwd=HERE,
                             capture_output=True, text=True)
        tracked = out.stdout.split()
        for name in (self.TERMS_FILE, self.HANDLE_FILE):
            self.assertNotIn(name, tracked,
                             f"{name} is tracked; the scan would publish the "
                             f"very terms it exists to keep out")

    # test_no_module_hardcodes_a_bodyweight_or_measurement was here. It banned
    # three numeric literals -- one person's weight, waist and height -- by
    # writing all three into this file, publishing them exactly as the word
    # list above published his employer. They are lines in privacy-terms.txt
    # now and the scan above covers them, so this is one list and one check
    # rather than three lists and two checks.
    #
    # Widening that scan to test files found the same three numbers sitting in
    # fixtures written the same day the word list was fixed, which is the
    # argument for the wider scope in one line.
    #
    # The first draft of this comment quoted all three numbers while explaining
    # that they must not be quoted, and the widened scan caught that too.

    def test_shipped_profiles_carry_no_real_name(self):
        for n in ("example-a", "example-b"):
            with open(os.path.join(HERE, "profiles", n + ".json")) as fh:
                p = json.load(fh)
            self.assertTrue(p["name"].lower().startswith("example"))

    def test_the_engine_runs_a_completely_different_person(self):
        """A 52 year old woman, 3 days, busy gym, no cold storage, hot climate."""
        with open(os.path.join(HERE, "profiles/example-b.json")) as fh:
            b = json.load(fh)
        self.assertIsNone(P.life_stage_stop(b))
        with open(os.path.join(HERE, "profiles/example-a.json")) as fh:
            a = json.load(fh)
        self.assertNotEqual(P.protein_target_g(b, True), P.protein_target_g(a, True))
        self.assertLess(P.deload_every_weeks(b), 8)
        self.assertIn("overhead barbell press",
                      [m for m, _ in P.banned_movements(b)])


class Skill(unittest.TestCase):
    """The skill file is the only entry point most people will ever use."""

    def setUp(self):
        with open(os.path.join(HERE, "SKILL.md")) as fh:
            self.s = fh.read()

    def test_it_has_frontmatter_with_a_name_and_description(self):
        self.assertTrue(self.s.startswith("---"))
        head = self.s.split("---")[1]
        self.assertIn("name:", head)
        self.assertIn("description:", head)

    def test_it_tells_claude_not_to_guess_the_intake(self):
        low = self.s.lower()
        self.assertIn("do not guess", low)

    def test_every_command_it_gives_actually_runs(self):
        import re
        for cmd in re.findall(r"python3 (\w+\.py)", self.s):
            self.assertTrue(os.path.exists(os.path.join(HERE, cmd)),
                            f"SKILL.md references {cmd}, which does not exist")

    def test_it_names_the_private_prefix_that_gitignore_protects(self):
        self.assertIn("private-", self.s)
        with open(os.path.join(HERE, ".gitignore")) as fh:
            self.assertIn("private-", fh.read())

    def test_it_carries_the_refusal_rule(self):
        for t in ("18", "pregnant", "postpartum", "65"):
            self.assertIn(t, self.s)


class EndToEnd(unittest.TestCase):
    """Rendered once here, because two of these tests used to depend on which
    order unittest happened to run them in: one wrote the document and the
    other read it, and alphabetically the reader ran first. It passed on a
    second run and failed on a clean checkout."""

    DOC = os.path.join(HERE, "example-a-plan.md")

    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, "render.py",
                        "--profile", "profiles/example-a.json",
                        "--plan", "plans/example-a.json",
                        "--out", "example-a-plan.md"],
                       cwd=HERE, capture_output=True, text=True, check=True)

    def doc(self):
        with open(self.DOC) as fh:
            return fh.read()

    def sh(self, *a):
        return subprocess.run([sys.executable, *a], cwd=HERE,
                              capture_output=True, text=True)

    def test_the_shipped_plan_passes_every_check(self):
        r = self.sh("audit.py", "--profile", "profiles/example-a.json",
                    "--plan", "plans/example-a.json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_minor_is_refused_with_exit_code_2(self):
        with open(os.path.join(HERE, "profiles/example-a.json")) as fh:
            p = json.load(fh)
        p["age"] = 16
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            json.dump(p, f)
        try:
            r = self.sh("audit.py", "--profile", path, "--plan", "plans/example-a.json")
            self.assertEqual(r.returncode, 2)
            self.assertIn("REFUSED", r.stdout)
        finally:
            os.unlink(path)

    def test_a_gym_without_the_equipment_refuses_the_exercise(self):
        with open(os.path.join(HERE, "profiles/example-a.json")) as fh:
            p = json.load(fh)
        p["equipment"] = ["dumbbells"]
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            json.dump(p, f)
        try:
            r = self.sh("audit.py", "--profile", path, "--plan", "plans/example-a.json")
            self.assertEqual(r.returncode, 1)
            self.assertIn("REFUSAL", r.stdout)
        finally:
            os.unlink(path)

    def test_the_document_carries_every_required_heading(self):
        doc = self.doc()
        for h in ("## Every week", "## Every day you train", "## Supplements",
                  "## The 24 weeks", "## Measure", "# Appendix"):
            self.assertIn(h, doc, f"missing {h}")

    def test_the_body_carries_no_banned_claim(self):
        body = self.doc().split("# Appendix")[0]
        self.assertEqual(myths.scan(body.splitlines()), [])

    def test_the_body_carries_no_reasoning(self):
        """Reasoning belongs in the appendix. The body is instructions."""
        body = self.doc().split("# Appendix")[0].lower()
        for w in ("because", "meta-analys", "evidence", "the reason"):
            self.assertNotIn(w, body, f"'{w}' is justification; move it below")


class TheFastTriggerStopsAtTheCap(unittest.TestCase):
    def test_twice_the_rate_is_capped(self):
        self.assertEqual(P.rate_band_kg(0.40, 0.61), (0.2, 0.61))
        self.assertEqual(P.rate_band_kg(0.15, 0.61), (0.1, 0.3))


if __name__ == "__main__":
    unittest.main(verbosity=2)
