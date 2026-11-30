"""
The severity ordering is the design, so it gets a test of its own.

Kept from test_loop.Precedence when the unused resolve.py loop was deleted. The
ordering survived that deletion because it was the only part of the file the
engine ever used.

    python3 -m unittest test_severity -v
"""
import re, os, unittest
import severity

HERE = os.path.dirname(os.path.abspath(__file__))


class Ordering(unittest.TestCase):

    def test_the_order_is_the_one_the_design_intends(self):
        R = severity.RANK
        self.assertLess(R["refusal"], R["safety"])
        self.assertLess(R["safety"], R["floor"])
        self.assertLess(R["floor"], R["coherence"])
        self.assertLess(R["coherence"], R["palatability"])

    def test_safety_outranks_everything_except_a_refusal(self):
        """Derived from PRECEDENCE, not a hardcoded list. The first version
        named the levels and broke when one was removed."""
        R = severity.RANK
        for level in severity.PRECEDENCE:
            if level in ("refusal", "safety"):
                continue
            self.assertLess(R["safety"], R[level],
                            f"{level} must never outrank food safety")

    def test_rank_covers_precedence_exactly(self):
        self.assertEqual(set(severity.RANK), set(severity.PRECEDENCE))
        self.assertEqual(len(severity.RANK), len(severity.PRECEDENCE))


class Vocabulary(unittest.TestCase):
    """Nothing may raise a severity the ordering does not know about.

    This is the check that was missing when a volume ceiling breach was raised
    as 'variety' and nobody noticed for weeks.
    """

    # physio.py is deliberately absent. It returns evidence tiers
    # ("strong", "moderate", "weak") in the same tuple shape, and those are not
    # severities. Scanning it produced a false positive on the first run.
    ENGINE = ("audit.py", "coherence.py", "blocks.py")

    def raised(self):
        """Severities the engine can produce.

        Two sources now. Literals at the call sites, as before -- and the
        evidence registry, because a bound's severity moved there so the gate
        and the document could not disagree. Scanning only the literals made
        `flag` look unreachable the moment the last literal that raised it was
        replaced by a registry lookup, which would have failed the build for
        the opposite of the real reason.
        """
        import evidence
        out = set()
        for f in self.ENGINE:
            with open(os.path.join(HERE, f)) as fh:
                src = fh.read()
            out |= set(re.findall(r'(?:v|out)\.append\(\(\s*"(\w+)"', src))
        for key in evidence.RULES:
            if evidence.bounds(key):
                out.add(evidence.level_for(key))
                out.add(evidence.RULES[key]["raises"])
        return out

    def test_every_raised_severity_is_in_precedence(self):
        unknown = self.raised() - set(severity.PRECEDENCE)
        self.assertEqual(unknown, set(),
                         f"raised but not ranked: {sorted(unknown)}")

    def test_no_ranked_severity_is_unreachable(self):
        unused = set(severity.PRECEDENCE) - self.raised()
        self.assertEqual(unused, set(),
                         f"ranked but nothing raises it: {sorted(unused)}. "
                         f"Remove it or wire the check that should raise it.")


class WhatALevelDoes(unittest.TestCase):
    """The ordering says which problem to fix first. These say which ones may
    ship, which for two months nothing did: audit.py exited 1 on any violation
    at all, and the ranking was used only to sort the printout.
    """

    def test_every_level_belongs_to_exactly_one_group(self):
        for level in severity.PRECEDENCE:
            groups = [n for n, m in severity.GROUPS.items() if level in m]
            self.assertEqual(len(groups), 1,
                             f"{level} is in {groups}; it must be in exactly one")

    def test_the_groups_cover_precedence_and_nothing_else(self):
        covered = set()
        for members in severity.GROUPS.values():
            covered |= set(members)
        self.assertEqual(covered, set(severity.PRECEDENCE))

    def test_nothing_blocking_ranks_below_something_advisory(self):
        """If an advisory level ever outranked a blocking one, the printed order
        would put the thing you must fix underneath the thing you may ignore."""
        R = severity.RANK
        worst_block = max(R[k] for k in severity.BLOCKS)
        best_advice = min(R[k] for k in severity.ADVISES)
        self.assertLess(worst_block, best_advice)

    def test_a_grim_meal_no_longer_blocks_a_hand_over(self):
        self.assertEqual(severity.exit_code(["palatability"]), 0)
        self.assertEqual(severity.exit_code(["coherence", "distribution"]), 0)
        self.assertEqual(severity.exit_code(["flag"]), 0)

    def test_a_floor_still_blocks(self):
        self.assertEqual(severity.exit_code(["floor"]), 1)
        self.assertEqual(severity.exit_code(["palatability", "floor"]), 1)
        self.assertEqual(severity.exit_code(["safety"]), 1)
        self.assertEqual(severity.exit_code(["refusal"]), 1)

    def test_an_empty_violation_list_proceeds(self):
        self.assertEqual(severity.exit_code([]), 0)

    def test_exit_two_is_not_reachable_from_a_violation(self):
        """Exit 2 means refer out, and it belongs to physio.life_stage_stop,
        which audit.py acts on before it collects any violations. A gym missing
        a cable stack raises `refusal` and must not come out looking like a
        pregnancy."""
        self.assertNotIn(2, {severity.exit_code([k]) for k in severity.PRECEDENCE})

    def test_every_level_has_a_group_name(self):
        for level in severity.PRECEDENCE:
            self.assertIn(severity.group(level), severity.GROUPS)

    def test_an_unknown_level_is_an_error_not_a_default(self):
        with self.assertRaises(KeyError):
            severity.group("vibes")

    def test_both_verdicts_are_spelled_out(self):
        self.assertEqual(set(severity.VERDICT), {0, 1})
        for text in severity.VERDICT.values():
            self.assertTrue(text.strip())
