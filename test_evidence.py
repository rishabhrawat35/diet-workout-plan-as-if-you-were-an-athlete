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
import evidence, physio, coherence, checkin, audit, severity, nutrition

HERE = os.path.dirname(os.path.abspath(__file__))
MODULES = (physio, coherence, checkin, audit, nutrition)
TIERS = ("strong", "moderate", "weak")
FIELDS = ("label", "tier", "source", "population", "estimate",
          "harm", "sourced")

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
        for path in ("physio.py", "coherence.py", "checkin.py", "audit.py",
                     "nutrition.py"):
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
        for path in ("physio.py", "coherence.py", "checkin.py", "audit.py",
                     "nutrition.py"):
            live |= returns_a_number(path)
        for mod in MODULES:
            live |= {n for n in vars(mod) if not n.startswith("_")}
        stale = self.known() - live - set(evidence.NOT_A_CODE_NAME)
        self.assertEqual(stale, set(),
            f"sourced or excused but gone from the code: {sorted(stale)}")

    def test_a_key_with_no_code_name_says_why(self):
        """A registry key is normally the name of the thing holding the number,
        which is what stops an entry outliving its code. The exceptions are
        spelled out so the exemption cannot grow quietly."""
        for key, why in evidence.NOT_A_CODE_NAME.items():
            self.assertIn(key, evidence.RULES, f"{key} is not a threshold")
            self.assertTrue(str(why).strip(), f"{key} is excused without a reason")

    def test_every_excuse_gives_a_reason(self):
        for key, why in evidence.NOT_A_THRESHOLD.items():
            self.assertTrue(str(why).strip(), f"{key} is excused without a reason")


class WhatAThresholdIsAllowedToDo(unittest.TestCase):
    """The rule that connects provenance to the gate, on two axes.

    The first version of this was evidence alone: a bound was enforced only if
    its number was anchored and its input measured. An adversarial review built
    a plan feeding 974 calories a day to an 81 kg man training five times a
    week, with 8 g of fat and energy availability of 13 against a floor of 30,
    and the engine printed PASS. Every bound that would have caught it had been
    demoted for thin provenance.

    So consequence is the second axis, and these tests pin both halves.
    """

    def test_a_weak_bound_blocks_only_when_being_wrong_is_harmful(self):
        for key, r in evidence.RULES.items():
            if not evidence.bounds(key) or r["tier"] != "weak":
                continue
            if evidence.may_block(key):
                self.assertEqual(r["harm"], "severe",
                                 f"{key} is weak, harmless and still blocks")

    def test_a_bound_resting_on_an_estimate_blocks_only_when_harmful(self):
        for key, r in evidence.RULES.items():
            if not evidence.bounds(key) or not r["estimate"]:
                continue
            if evidence.may_block(key):
                self.assertEqual(r["harm"], "severe",
                                 f"{key} rests on an estimate, is not severe, "
                                 f"and still blocks")

    def test_nothing_unsourced_blocks_without_saying_it_is_a_precaution(self):
        for key in evidence.unsourced():
            if evidence.bounds(key) and evidence.may_block(key):
                self.assertIn("precaution", evidence.role(key),
                              f"{key} has no source, blocks, and the document "
                              f"does not say it is a precaution")

    def test_every_severe_bound_is_enforced(self):
        """The whole point of the second axis. If a severe bound ever stops
        blocking, something has been reasoned around."""
        for key, r in evidence.RULES.items():
            if evidence.bounds(key) and r["harm"] == "severe":
                self.assertTrue(evidence.may_block(key),
                                f"{key} is marked severe and does not block")

    def test_the_four_energy_bounds_all_block(self):
        """These are the four the review got past together. Named explicitly,
        because the failure was that each looked defensible on its own."""
        for key in ("EA_FLOOR", "fat_floor_g", "max_weekly_loss_kg",
                    "protein_target_g"):
            self.assertTrue(evidence.may_block(key), f"{key} no longer blocks")
            self.assertIn(evidence.level_for(key), severity.BLOCKS)

    def test_demotion_only_applies_to_a_severity_that_blocks(self):
        """A bound raised at an advisory severity by design keeps it. Demoting
        `distribution` to `flag` would relabel a check without changing
        anything, and the document would then disagree with the audit."""
        for key, r in evidence.RULES.items():
            if not evidence.bounds(key):
                continue
            if r["raises"] not in severity.BLOCKS:
                self.assertEqual(evidence.level_for(key), r["raises"],
                                 f"{key} was demoted from an advisory level")

    def test_level_for_returns_the_default_for_something(self):
        """The first version of level_for had an unreachable branch: every key
        it was called with had may_block False, so the severity it was given
        was never used. That is this repository's signature defect -- a check
        that cannot fire -- and it shipped in the commit that caught the
        seventh instance."""
        blocking = [k for k in evidence.RULES
                    if evidence.bounds(k) and evidence.may_block(k)]
        self.assertTrue(blocking, "level_for can only ever return flag")
        for k in blocking:
            self.assertEqual(evidence.level_for(k), evidence.RULES[k]["raises"])

    def test_asking_an_input_what_it_raises_is_an_error(self):
        with self.assertRaises(KeyError):
            evidence.level_for("bmr")

    def test_the_demoted_level_exists_to_receive_them(self):
        self.assertIn("flag", severity.ADVISES)
        self.assertNotIn("flag", severity.BLOCKS)

    def test_food_safety_qualifies_on_both_axes(self):
        """It used to need a written exemption, because the gate was decided by
        evidence alone and the entry had to explain why it refused anyway."""
        for key in ("carried_hold_limit_h", "RICE_HOLD_LIMIT_H"):
            r = evidence.RULES[key]
            self.assertEqual(r["tier"], "strong")
            self.assertFalse(r["estimate"])
            self.assertEqual(r["harm"], "severe")
            self.assertEqual(evidence.level_for(key), "safety")


class TheProseCannotDriftFromTheCode(unittest.TestCase):
    """The source and note fields restate about a dozen live numbers. A review
    changed four of the constants, found the suite green, and found the document
    still printing the old figures as current."""

    def test_every_threshold_can_be_read_back_or_says_why_not(self):
        import json
        p = json.load(open(os.path.join(HERE, "profiles/example-a.json")))
        for key in evidence.RULES:
            if evidence.live_value(key, p) is None:
                self.assertIn(key, evidence.NO_SINGLE_VALUE,
                              f"{key}'s value cannot be read back and nothing "
                              f"says why")
                self.assertTrue(evidence.NO_SINGLE_VALUE[key].strip())

    def test_nothing_is_excused_that_can_in_fact_be_read(self):
        import json
        p = json.load(open(os.path.join(HERE, "profiles/example-a.json")))
        for key in evidence.NO_SINGLE_VALUE:
            self.assertIn(key, evidence.RULES, f"{key} is not a threshold")
            self.assertIsNone(evidence.live_value(key, p),
                              f"{key} is excused and its value reads fine")

    def test_the_document_prints_the_number_in_force(self):
        """The test that catches the drift. Changing a constant without
        changing the entry's prose is fine; the document shows both."""
        import json, subprocess, sys, tempfile
        out = os.path.join(tempfile.mkdtemp(), "a.md")
        subprocess.run([sys.executable, "render.py",
                        "--profile", "profiles/example-a.json",
                        "--plan", "plans/example-a.json", "--out", out],
                       cwd=HERE, check=True, capture_output=True)
        doc = open(out, encoding="utf-8").read()
        p = json.load(open(os.path.join(HERE, "profiles/example-a.json")))
        for key in evidence.RULES:
            value = evidence.live_value(key, p)
            if value is None:
                continue
            self.assertIn(f"In force for you: {value}", doc,
                          f"{key}: the document does not print its live value "
                          f"{value!r}")


class WhatTheSourcingFound(unittest.TestCase):
    """Pinned so a later edit that quietly re-sources a number shows up in the
    diff rather than only in the registry."""

    REVISED = ("RESISTANCE_MET", "dose_g", "healthy_bodyfat_range",
               "MIN_TOP_REPS_65", "deficit_stop_waist_cm")

    def test_every_revised_entry_records_its_history(self):
        for key in self.REVISED:
            note = evidence.RULES[key]["note"]
            self.assertTrue(
                any(w in note for w in ("CORRECTED", "RESTORED", "CHANGED",
                                        "NOT A DEMOTION")),
                f"{key} was revised and its entry does not say so")

    def test_the_corrections_are_actually_in_the_code(self):
        """The companion to the one above, which only reads prose."""
        old = dict(kg=72.0, cm=168.0, waist_cm=88.0, age=70, sex="m",
                   days=5, minutes=60)
        self.assertEqual(physio.dose_g(old), round(0.55 * 72),
                         "the older-adult dose is not 0.55 g/kg")
        self.assertEqual(physio.dose_g(dict(old, age=30)), round(0.4 * 72))
        self.assertEqual(physio.RESISTANCE_MET, 3.5)
        self.assertEqual(physio.healthy_bodyfat_range(dict(sex="f", age=30)), (21, 33))
        self.assertEqual(physio.healthy_bodyfat_range(dict(sex="f", age=72)), (24, 36),
                         "the body-fat band still ignores age")
        self.assertEqual(coherence.MIN_TOP_REPS_65, 6)

    def test_the_rep_rule_fires_on_the_top_of_the_range_not_the_bottom(self):
        """The demotion of this rule rested on reading the predicate backwards.
        A range of 6 to 12 must not fire; one of 3 to 5 must."""
        week = {"D1": [dict(name="leg press", muscle="quads", sets=3, reps="6-12")]}
        self.assertEqual(coherence.rep_range_problems(week, 70), [])
        week["D1"][0]["reps"] = "3-5"
        out = coherence.rep_range_problems(week, 70)
        self.assertEqual([k for k, _ in out], ["refusal"])

    def test_at_least_a_quarter_of_the_thresholds_are_weak(self):
        """A tripwire against upgrading tiers without finding sources. Loose
        enough that genuinely sourcing things does not fail the build."""
        weak = sum(1 for r in evidence.RULES.values() if r["tier"] == "weak")
        self.assertGreaterEqual(weak, len(evidence.RULES) // 4)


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
        allowed = ("enforced", "reported, not enforced",
                   "enforced as a precaution, not because the number is firm")
        for key in evidence.RULES:
            if evidence.bounds(key):
                self.assertIn(evidence.role(key), allowed)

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
