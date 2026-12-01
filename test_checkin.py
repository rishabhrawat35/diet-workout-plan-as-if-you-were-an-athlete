"""
What the weekly history will and will not support.

The property worth protecting: nothing in here may ever become a reason the
engine decides something on its own. Every finding is a flag, because the
history is evidence about the evidence.

    python3 -m unittest test_checkin -v
"""
import json, os, tempfile, unittest
import checkin, evidence
import checkin as C

W = lambda d, kg, done, planned=5, **kw: dict(
    date=d, kg=kg, waist_cm=88.0, sessions_done=done,
    sessions_planned=planned, **kw)


class Loading(unittest.TestCase):

    def test_a_missing_file_is_an_empty_history_not_an_error(self):
        self.assertEqual(checkin.load("checkins/nobody-at-all.json"), [])
        self.assertEqual(checkin.load(None), [])

    def test_rows_come_back_oldest_first_whatever_order_they_were_written(self):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            json.dump([W("2026-11-16", 71.4, 1), W("2026-11-09", 72.4, 5)], f)
        try:
            rows = checkin.load(path)
            self.assertEqual([r["date"] for r in rows],
                             ["2026-11-09", "2026-11-16"])
        finally:
            os.unlink(path)

    def test_the_default_path_sits_beside_the_profile(self):
        self.assertEqual(checkin.default_path("profiles/private-me.json"),
                         os.path.join("checkins", "private-me.json"))


class Adherence(unittest.TestCase):

    def test_it_counts_only_the_trailing_weeks(self):
        rows = [W(f"2026-0{i}-01", 72.0, 5) for i in range(1, 6)] + \
               [W("2026-06-01", 72.0, 0)]
        done, planned, share = checkin.adherence(rows, weeks=3)
        self.assertEqual((done, planned), (10, 15))
        self.assertAlmostEqual(share, 10 / 15)

    def test_nothing_planned_is_not_zero_adherence(self):
        """A share of 0.0 would read as "did none of it". None reads as "there
        was nothing to do", which is a different thing and must not raise."""
        rows = [dict(date="2026-01-01", kg=72.0,
                     sessions_done=0, sessions_planned=0)]
        self.assertIsNone(checkin.adherence(rows)[2])
        self.assertEqual(checkin.problems(rows), [])

    def test_a_missed_block_is_reported(self):
        rows = [W("2026-11-09", 72.4, 1), W("2026-11-16", 72.0, 2),
                W("2026-11-23", 72.0, 1)]
        kinds = [k for k, _ in checkin.problems(rows)]
        self.assertIn("flag", kinds)
        msg = " ".join(m for _, m in checkin.problems(rows))
        self.assertIn("4 of 15", msg)
        self.assertIn("cannot separate", msg)

    def test_a_followed_block_is_not_reported(self):
        rows = [W("2026-11-09", 72.4, 5), W("2026-11-16", 72.0, 5),
                W("2026-11-23", 80.8, 4)]
        self.assertEqual(checkin.problems(rows, plan_days=5), [])


class WeightIsNotAlwaysEvidence(unittest.TestCase):

    def test_an_excluded_weight_leaves_the_trend_but_stays_in_the_count(self):
        rows = [W("2026-11-09", 72.4, 5), W("2026-11-16", 71.4, 5,
                                            ignore_weight="fever, four days")]
        self.assertEqual(len(checkin.weighed(rows)), 1)
        self.assertEqual(checkin.adherence(rows)[0], 10)

    def test_an_absent_weight_is_not_a_loss_of_everything(self):
        rows = [W("2026-11-09", 72.4, 5),
                dict(date="2026-11-16", sessions_done=5, sessions_planned=5)]
        self.assertIsNone(checkin.rate_kg_per_week(rows))

    def test_one_usable_row_is_not_a_trend(self):
        self.assertIsNone(checkin.rate_kg_per_week([W("2026-11-09", 72.4, 5)]))
        self.assertIsNone(checkin.rate_kg_per_week([]))

    def test_a_rate_is_per_week_not_per_history(self):
        rows = [W("2026-11-02", 73.0, 5), W("2026-11-09", 72.5, 5),
                W("2026-11-16", 72.0, 5)]
        self.assertAlmostEqual(checkin.rate_kg_per_week(rows), -0.5)

    def test_no_weight_anywhere_is_said_out_loud(self):
        rows = [dict(date=f"2026-11-{d}", sessions_done=5, sessions_planned=5)
                for d in ("09", "16", "23")]
        msg = " ".join(m for _, m in checkin.problems(rows))
        self.assertIn("no trend to read", msg)


class NothingHereDecidesAnything(unittest.TestCase):

    def test_every_problem_is_advisory(self):
        import severity
        cases = ([W("2026-11-09", 72.4, 0), W("2026-11-16", 72.0, 0),
                  W("2026-11-23", 72.0, 0)],
                 [W("2026-11-09", 72.4, 1, planned=3)],
                 [dict(date="2026-11-09", sessions_done=1, sessions_planned=5)])
        for rows in cases:
            for level, _ in checkin.problems(rows, plan_days=5):
                self.assertIn(level, severity.ADVISES,
                              f"{level} from a check-in would block a hand-over")

    def test_the_adherence_floor_can_never_block(self):
        self.assertFalse(evidence.may_block("ADHERENCE_FLOOR"))
        self.assertEqual(evidence.RULES["ADHERENCE_FLOOR"]["tier"], "weak")

    def test_a_stale_session_count_is_noticed_in_either_direction(self):
        rows = [W("2026-11-09", 72.4, 3, planned=3)]
        msg = " ".join(m for _, m in checkin.problems(rows, plan_days=5))
        self.assertIn("out of date", msg)


class Narration(unittest.TestCase):

    def test_no_history_means_no_section(self):
        self.assertEqual(checkin.lines([]), [])

    def test_an_exclusion_states_its_reason(self):
        rows = [W("2026-11-09", 72.4, 5),
                W("2026-11-16", 71.4, 5, ignore_weight="fever, four days")]
        text = " ".join(checkin.lines(rows))
        self.assertIn("fever, four days", text)
        self.assertIn("excluded from the trend", text)

    def test_every_line_is_a_whole_sentence(self):
        rows = [W("2026-11-09", 72.4, 5), W("2026-11-16", 71.9, 3)]
        for line in checkin.lines(rows):
            self.assertTrue(line.endswith("."), f"not a sentence: {line!r}")
            self.assertEqual(line, line.strip())


class LoadIsTheOnlyRecordOfProgression(unittest.TestCase):
    """The progression rule was an instruction nothing could check: the plan
    said add weight when the top of the rep range is reached, and no later run
    could tell whether that had happened. One number per lift per week can."""

    ROWS = [W("2026-11-02", 73.0, 5, lifts={"leg press": 120, "incline machine press": 30}),
            W("2026-11-09", 72.5, 5, lifts={"leg press": 125, "incline machine press": 30}),
            W("2026-11-16", 72.0, 5, lifts={"leg press": 130, "incline machine press": 30})]

    def test_a_lift_that_moved_reports_how_far(self):
        self.assertEqual(checkin.load_change_kg(self.ROWS, "leg press"), 10.0)

    def test_a_lift_that_did_not_move_reports_zero_not_nothing(self):
        self.assertEqual(checkin.load_change_kg(self.ROWS, "incline machine press"), 0.0)

    def test_one_reading_is_not_a_trend(self):
        self.assertIsNone(checkin.load_change_kg(self.ROWS[:1], "leg press"))

    def test_a_lift_nobody_recorded_is_not_an_error(self):
        self.assertIsNone(checkin.load_change_kg(self.ROWS, "hammer curl, dumbbells"))

    def test_a_flat_lift_is_reported_when_the_sessions_happened(self):
        msg = " ".join(m for _, m in checkin.problems(
            self.ROWS, plan_days=5, lifts=("leg press", "incline machine press")))
        self.assertIn("incline machine press", msg)
        self.assertNotIn("leg press (", msg, "a lift that went up was called stalled")

    def test_a_flat_lift_is_not_reported_when_the_block_was_not_trained(self):
        """A weight that did not move in a block that was half trained was not
        tested. Reporting it as a stall would be reading a result out of an
        experiment nobody ran."""
        rows = [dict(r, sessions_done=1) for r in self.ROWS]
        msg = " ".join(m for _, m in checkin.problems(
            rows, plan_days=5, lifts=("incline machine press",)))
        self.assertNotIn("did not go up", msg)
        self.assertIn("cannot separate", msg)

    def test_no_tracked_lifts_means_no_stall_check(self):
        self.assertEqual(checkin.problems(self.ROWS, plan_days=5, lifts=()), [])

    def test_the_narration_names_each_lift_and_its_change(self):
        text = " ".join(checkin.lines(self.ROWS))
        self.assertIn("leg press: +10.0 kg", text)
        self.assertIn("incline machine press: unchanged", text)

    def test_a_stall_is_advisory_like_everything_else_here(self):
        import severity
        for level, _ in checkin.problems(self.ROWS, plan_days=5,
                                         lifts=("incline machine press",)):
            self.assertIn(level, severity.ADVISES)


class AnAbsentCountIsNotZero(unittest.TestCase):
    """The module's rule is that an absent field is absent. `adherence` read
    sessions_done with a default of 0, so a row carrying a plan of five and no
    count came out as nought out of five -- the same answer as a week nobody
    trained, and that is the first row anybody writes."""

    ROW = {"date": "2026-03-09", "kg": 74.5, "waist_cm": 88.0,
           "sessions_planned": 5}

    def test_a_row_with_no_count_does_not_read_as_zero_sessions(self):
        done, planned, share = C.adherence([self.ROW])
        self.assertEqual((done, planned), (0, 0))
        self.assertIsNone(share)

    def test_it_does_not_trip_the_adherence_floor(self):
        msgs = " ".join(m for _, m in C.problems([self.ROW], plan_days=5))
        self.assertNotIn("cannot separate", msgs)

    def test_it_says_adherence_is_unknown_rather_than_low(self):
        msgs = " ".join(m for _, m in C.problems([self.ROW], plan_days=5))
        self.assertIn("unknown rather than low", msgs)

    def test_a_recorded_zero_still_counts_as_zero(self):
        row = dict(self.ROW, sessions_done=0)
        done, planned, share = C.adherence([row])
        self.assertEqual((done, planned, share), (0, 5, 0.0))
        msgs = " ".join(m for _, m in C.problems([row], plan_days=5))
        self.assertIn("cannot separate", msgs)

    def test_an_unknown_week_is_not_evidence_that_lifts_were_tested(self):
        rows = [dict(self.ROW, date="2026-11-22", lifts={"leg press": 200.0}),
                dict(self.ROW, lifts={"leg press": 200.0})]
        msgs = " ".join(m for _, m in C.problems(rows, lifts=("leg press",)))
        self.assertNotIn("did not go up", msgs)
