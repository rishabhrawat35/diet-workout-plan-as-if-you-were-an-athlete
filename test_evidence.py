"""
The provenance registry may not fall behind the code.

Three guarantees, and the second is the one that matters: a new threshold added
to physio.py or coherence.py fails the build until somebody records where its
number came from, or states in writing that it is not a threshold.

Without that, this registry decays into documentation -- accurate on the day it
was written and quietly wrong six commits later, which is worse than having
none, because the document prints it as though it were current.

    python3 -m unittest test_evidence -v
"""
import re, os, unittest
import evidence, physio, coherence, checkin, severity

HERE = os.path.dirname(os.path.abspath(__file__))
MODULES = (physio, coherence, checkin)
TIERS = ("strong", "moderate", "weak")
FIELDS = ("label", "tier", "source", "population", "estimate")

# A bare number, not part of an identifier, an attribute or a string.
NUM = re.compile(r"(?<![\w.\"'])\d+\.?\d*(?![\w.\"'])")


def returns_a_number(path):
    """Public functions in `path` whose return statement carries a literal.

    A crude proxy for "this function decides a number", and deliberately so: it
    reads the source rather than the registry, so it cannot be satisfied by
    editing the registry alone.
    """
    out, cur = set(), None
    for line in open(os.path.join(HERE, path), encoding="utf-8"):
        m = re.match(r"def (\w+)\(", line)
        if m:
            cur = m.group(1)
        s = line.strip()
        if cur and not cur.startswith("_") and s.startswith("return ") and NUM.search(s):
            out.add(cur)
    return out


def numeric_constants():
    """Public UPPER_CASE names holding a number, or a container of numbers."""
    out = set()
    for mod in MODULES:
        for n, val in vars(mod).items():
            if not n.isupper() or n.startswith("_"):
                continue
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                out.add(n)
                continue
            inner = (list(val.values()) if isinstance(val, dict)
                     else list(val) if isinstance(val, (list, tuple)) else [])
            if inner and all(isinstance(x, (int, float)) and not isinstance(x, bool)
                             for x in inner):
                out.add(n)
    return out


class EveryEntryIsComplete(unittest.TestCase):

    def test_no_field_is_missing_or_blank(self):
        for key, r in evidence.RULES.items():
            for f in FIELDS:
                self.assertIn(f, r, f"{key} has no {f}")
            for f in ("label", "source", "population"):
                self.assertTrue(str(r[f]).strip(), f"{key} has an empty {f}")
            self.assertIsInstance(r["estimate"], bool, f"{key}: estimate is not a bool")

    def test_every_tier_is_one_of_the_three(self):
        for key, r in evidence.RULES.items():
            self.assertIn(r["tier"], TIERS, f"{key} has tier {r['tier']!r}")

    def test_a_population_is_not_quietly_omitted(self):
        """"None" is a real answer for a bookkeeping constant. An empty one is
        not, and neither is a restatement of the source."""
        for key, r in evidence.RULES.items():
            self.assertNotEqual(r["population"].strip().lower(), r["source"].strip().lower(),
                                f"{key}: population just repeats the source")


class EveryLabelIsForAReader(unittest.TestCase):
    """The document prints these. An earlier version of this engine printed
    "epa_dha:" into a finished plan, which is why the label is a field rather
    than a prettified key."""

    def test_no_label_is_a_code_identifier(self):
        for key, r in evidence.RULES.items():
            self.assertNotIn("_", r["label"], f"{key}: {r['label']!r} reads as code")
            self.assertFalse(r["label"].isupper(), f"{key}: {r['label']!r} reads as code")

    def test_every_label_starts_as_a_sentence_would(self):
        for key, r in evidence.RULES.items():
            self.assertTrue(r["label"][0].isupper(), f"{key}: {r['label']!r}")
            self.assertFalse(r["label"].endswith("."), f"{key}: labels are not sentences")

    def test_no_two_thresholds_share_a_label(self):
        seen = {}
        for key, r in evidence.RULES.items():
            self.assertNotIn(r["label"], seen,
                             f"{key} and {seen.get(r['label'])} share a label")
            seen[r["label"]] = key


class TheRegistryCannotFallBehind(unittest.TestCase):

    def known(self):
        return set(evidence.RULES) | set(evidence.NOT_A_THRESHOLD)

    def test_every_numeric_constant_is_classified(self):
        missing = numeric_constants() - self.known()
        self.assertEqual(missing, set(),
            f"these constants hold a number and nothing says where it came "
            f"from: {sorted(missing)}. Add an entry to evidence.RULES, or to "
            f"NOT_A_THRESHOLD with the reason it is not one.")

    def test_every_function_that_returns_a_number_is_classified(self):
        found = set()
        for path in ("physio.py", "coherence.py", "checkin.py"):
            found |= returns_a_number(path)
        missing = found - self.known()
        self.assertEqual(missing, set(),
            f"these functions return a number and nothing says where it came "
            f"from: {sorted(missing)}. Add an entry to evidence.RULES, or to "
            f"NOT_A_THRESHOLD with the reason it is not one.")

    def test_the_two_sets_do_not_overlap(self):
        both = set(evidence.RULES) & set(evidence.NOT_A_THRESHOLD)
        self.assertEqual(both, set(), f"classified twice: {sorted(both)}")

    def test_nothing_is_sourced_that_no_longer_exists(self):
        live = numeric_constants()
        for path in ("physio.py", "coherence.py", "checkin.py"):
            live |= returns_a_number(path)
        for mod in MODULES:
            live |= {n for n in vars(mod) if not n.startswith("_")}
        stale = self.known() - live
        self.assertEqual(stale, set(),
            f"sourced or excused but gone from the code: {sorted(stale)}")

    def test_every_excuse_gives_a_reason(self):
        for key, why in evidence.NOT_A_THRESHOLD.items():
            self.assertTrue(str(why).strip(), f"{key} is excused without a reason")


class WhatAThresholdIsAllowedToDo(unittest.TestCase):
    """The rule that connects provenance to the gate.

    This is the point of the whole registry: a number with nothing behind it
    may be printed, and may not refuse a person's plan.
    """

    def test_a_weak_threshold_can_never_block(self):
        for key, r in evidence.RULES.items():
            if r["tier"] == "weak":
                self.assertFalse(evidence.may_block(key),
                                 f"{key} is weak and still blocks a hand-over")

    def test_a_threshold_resting_on_an_estimate_can_never_block(self):
        for key, r in evidence.RULES.items():
            if r["estimate"]:
                self.assertFalse(evidence.may_block(key),
                                 f"{key} compares against an estimate and still "
                                 f"blocks; it cannot tell a breach from its own "
                                 f"error bar")

    def test_nothing_unsourced_blocks(self):
        for key in evidence.unsourced():
            self.assertFalse(evidence.may_block(key),
                             f"{key} has no identifiable source and still blocks")

    def test_the_demoted_level_exists_to_receive_them(self):
        self.assertIn("flag", severity.ADVISES)
        self.assertNotIn("flag", severity.BLOCKS)

    def test_food_safety_is_the_documented_exception(self):
        """It is the one threshold that is neither a judgement nor an estimate,
        and its entry has to say so, because a reader comparing may_block
        against what the engine does would otherwise find a contradiction."""
        r = evidence.RULES["carried_hold_limit_h"]
        self.assertTrue(evidence.may_block("carried_hold_limit_h"))
        self.assertIn("refuses", r["note"])


class WhatTheSourcingFound(unittest.TestCase):
    """Pinned so a later edit that quietly re-sources a number is visible in
    the diff rather than only in the registry."""

    def test_the_four_corrections_are_recorded(self):
        for key in ("dose_g", "healthy_bodyfat_range", "RESISTANCE_MET"):
            self.assertIn("CORRECTED", evidence.RULES[key]["note"],
                          f"{key} was corrected and its entry does not say so")
        for key in ("MIN_TOP_REPS_65", "deficit_stop_waist_cm"):
            self.assertIn("DEMOTED", evidence.RULES[key]["note"])

    def test_the_corrections_are_actually_in_the_code(self):
        p = dict(kg=80.0, cm=168.0, waist_cm=94.0, age=70, sex="m",
                 days=5, minutes=60)
        self.assertEqual(physio.dose_g(p), 32, "the 0.55 dose is back")
        self.assertEqual(physio.healthy_bodyfat_range(dict(sex="f")), (21, 33))
        self.assertEqual(physio.RESISTANCE_MET, 3.5)

    def test_at_least_a_third_of_the_thresholds_are_weak(self):
        """Not an aspiration -- a tripwire. If this ever reads as mostly strong,
        somebody has upgraded tiers without finding new sources."""
        weak = sum(1 for r in evidence.RULES.values() if r["tier"] == "weak")
        self.assertGreaterEqual(weak, len(evidence.RULES) // 3)


class AnInputIsNotABound(unittest.TestCase):
    """The document prints what each threshold does. It printed "Error bar on
    that fat-free mass estimate -- can stop the plan", which is not true of
    anything: an input cannot be breached."""

    def test_every_non_bound_is_a_threshold_that_exists(self):
        self.assertTrue(set(evidence.NOT_A_BOUND) <= set(evidence.RULES),
                        f"not in RULES: "
                        f"{sorted(set(evidence.NOT_A_BOUND) - set(evidence.RULES))}")

    def test_an_input_is_never_described_as_enforceable(self):
        for key in evidence.NOT_A_BOUND:
            self.assertIn("not a bound", evidence.role(key))

    def test_every_bound_says_whether_it_is_enforced(self):
        for key in evidence.RULES:
            if evidence.bounds(key):
                self.assertIn(evidence.role(key), ("enforced", "reported, not enforced"))

    def test_the_audit_never_asks_whether_an_input_blocks(self):
        """level_for() is called with a threshold key. Calling it with an input
        would be asking whether a MET value can be breached."""
        src = open(os.path.join(HERE, "audit.py"), encoding="utf-8").read()
        asked = set(re.findall(r'level_for\(\s*"(\w+)"', src))
        self.assertTrue(asked, "nothing calls level_for; the gate is unwired")
        inputs = asked & set(evidence.NOT_A_BOUND)
        self.assertEqual(inputs, set(),
                         f"the audit asks whether these inputs block: {sorted(inputs)}")

    def test_everything_the_audit_asks_about_is_in_the_registry(self):
        src = open(os.path.join(HERE, "audit.py"), encoding="utf-8").read()
        asked = set(re.findall(r'level_for\(\s*"(\w+)"', src))
        self.assertTrue(asked <= set(evidence.RULES),
                        f"asked about but unsourced: {sorted(asked - set(evidence.RULES))}")


class NoCodeIdentifierReachesTheReader(unittest.TestCase):
    """Three leaked on the first render: a function name, a module-level rule
    name and a snake_case key, all inside prose a reader was shown. An earlier
    version of this engine printed "epa_dha:" into a finished plan, so this is
    the same defect returning through a new door."""

    FIELDS = ("label", "source", "population", "note")

    def test_no_snake_case_identifier_appears_in_reader_facing_text(self):
        bad = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
        for key, r in evidence.RULES.items():
            for f in self.FIELDS:
                hits = bad.findall(str(r.get(f, "")))
                self.assertEqual(hits, [], f"{key}.{f} contains {hits}")

    def test_no_call_syntax_appears_in_reader_facing_text(self):
        for key, r in evidence.RULES.items():
            for f in self.FIELDS:
                self.assertNotIn("()", str(r.get(f, "")), f"{key}.{f} names a function")

    def test_no_screaming_case_constant_appears_in_reader_facing_text(self):
        bad = re.compile(r"\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b")
        for key, r in evidence.RULES.items():
            for f in self.FIELDS:
                hits = [h for h in bad.findall(str(r.get(f, "")))
                        if h not in ("RED_S",)]
                self.assertEqual(hits, [], f"{key}.{f} contains {hits}")

    def test_the_excuse_reasons_are_prose_too(self):
        """These are not rendered today. They are one copy-paste away from it."""
        for key, why in evidence.NOT_A_THRESHOLD.items():
            self.assertNotIn("()", str(why), f"{key} names a function")
