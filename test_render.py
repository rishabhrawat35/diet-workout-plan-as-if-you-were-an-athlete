"""
Tests that read the rendered document.

Every defect these cover shipped in a document a person was meant to cook from,
and every one passed the existing 71 tests, because no test had ever looked at
what the output said. The numbers were right the whole time. The sentences were
not.

    python3 -m unittest test_render -v
"""
import json, os, re, subprocess, sys, unittest
import audit, units

HERE = os.path.dirname(os.path.abspath(__file__))
FOODS, INGREDIENTS = audit.load_foods(
    os.path.join(HERE, "data/foods-india-egg-dairy.json"),
    os.path.join(HERE, "data/ingredients.json"))
RAW_FOODS = {k: v for k, v in json.load(
    open(os.path.join(HERE, "data/foods-india-egg-dairy.json"))).items()
    if not k.startswith("_")}


class FoodData(unittest.TestCase):
    """The keys used to carry a quantity, which is what produced '3 x egg white 1'."""

    def test_no_food_name_contains_a_digit_or_a_comma(self):
        for name in FOODS:
            self.assertNotRegex(name, r"[0-9,]", f"'{name}' has a quantity or a "
                                                 f"comma in its name")

    def test_every_food_declares_a_unit_and_five_macros(self):
        for name, f in FOODS.items():
            self.assertIn("unit", f, name)
            self.assertEqual(len(f["per"]), 5, name)
            for v in f["per"]:
                self.assertGreaterEqual(v, 0, name)

    def test_per_unit_macros_are_internally_consistent(self):
        """kcal must be within 12% of 4/9/4 on the macros, or a number is wrong.

        The skip below used to be `k < 5` for every food, which excused every
        per-gram and per-millilitre entry in the file, because a gram of anything
        is under 5 kcal. A per-gram vector is just a scaled serving, so its ratio
        is as meaningful as any other; only a whole serving that is genuinely near
        zero, like a cup of black coffee, is exempt.

        This is not the check that caught paneer. Paneer's old vector was
        internally consistent to within 0.4% -- calories and fat were understated
        together, so the arithmetic agreed with itself while both numbers were
        wrong. Only the description gave it away, which is `check_composition`'s
        job, not this one. The skip was a real hole regardless, and is closed here.
        """
        for name, f in FOODS.items():
            k, p, fa, c, _ = f["per"]
            if k < 5 and f["unit"] not in ("g", "ml"):
                continue
            implied = p * 4 + fa * 9 + c * 4
            self.assertLess(abs(implied - k) / k, 0.12,
                            f"{name}: {k} kcal but macros imply {implied:.1f}")


    def test_a_per_gram_food_does_not_claim_a_per_serving_quantity(self):
        """paneer said "pan tossed with 1 tsp oil" while priced by the gram."""
        import coherence
        self.assertTrue(coherence.check_composition(FOODS))

        planted = dict(FOODS)
        planted["raw paneer"] = dict(FOODS["raw paneer"],
                                 made_of="full fat paneer, pan tossed with 1 tsp oil")
        with self.assertRaises(ValueError) as e:
            coherence.check_composition(planted)
        self.assertIn("1 tsp", str(e.exception))


class Wording(unittest.TestCase):

    def say(self, name, q):
        return units.amount(name, q, FOODS[name])

    def test_a_count_never_appears_twice(self):
        self.assertEqual(self.say("egg white", 3), "3 egg whites")
        self.assertEqual(self.say("roti", 2), "2 roti")
        self.assertEqual(self.say("boiled egg", 6), "6 boiled eggs")

    def test_weights_read_as_weights(self):
        self.assertEqual(self.say("raw paneer", 50), "50 g raw paneer")
        self.assertEqual(self.say("high-protein milk", 250), "250 ml high-protein milk")

    def test_fractions_are_fractions_not_decimals(self):
        self.assertEqual(self.say("rice", 0.5), "½ katori rice")
        self.assertNotIn("0.5", self.say("rice", 0.5))
        self.assertNotIn(" x ", self.say("rice", 0.5))

    def test_singular_and_plural_both_read_correctly(self):
        self.assertEqual(self.say("roti", 1), "1 roti")
        self.assertEqual(self.say("banana", 1), "1 medium banana")
        self.assertEqual(self.say("banana", 2), "2 medium bananas")
        self.assertEqual(self.say("whey in water", 2), "2 scoops whey in water")

    def test_a_name_is_never_pluralised_unless_it_declares_a_plural(self):
        for n in ("sabji", "dal", "curd", "raw paneer", "rice"):
            self.assertNotIn(n + "s", self.say(n, 2), f"{n} was pluralised")

    def test_nothing_renders_with_a_multiplier(self):
        for name, f in FOODS.items():
            for q in (0.5, 1, 2, 3, 50, 250):
                self.assertNotIn(" x ", units.amount(name, q, f))


class RenderedDocument(unittest.TestCase):
    """Read the file that gets printed."""

    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, "render.py",
                        "--profile", "profiles/example-a.json",
                        "--plan", "plans/example-a.json",
                        "--out", "example-a-plan.md"],
                       cwd=HERE, capture_output=True, text=True, check=True)
        with open(os.path.join(HERE, "example-a-plan.md")) as fh:
            cls.doc = fh.read()

    def cells(self, label):
        """Every item row as its four raw cells, which now show the working."""
        seg = self.doc.split(f"**{label}**")[1].split("**Whole day**")[0]
        out = []
        for line in seg.split("\n"):
            if not line.startswith("|") or "**" in line or "---" in line or "Time |" in line:
                continue
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(c) >= 6 and c[2]:
                out.append(c[2:6])
        return out

    @staticmethod
    def _value(cell):
        """The number a cell asserts: the right of '=' where it shows working."""
        return float(cell.split("=")[-1].strip())

    def rows(self, label):
        return [[self._value(c) for c in row] for row in self.cells(label)]

    def whole_day(self, label):
        line = self.doc.split(f"**{label}**")[1].split("**Whole day**")[1].split("\n")[0]
        return [float(c.strip().strip("*")) for c in line.strip().strip("|").split("|")
                if c.strip()]

    def test_the_printed_columns_add_up(self):
        """A reader with a calculator must get the printed total."""
        for label in ("Training day", "Rest day"):
            items = self.rows(label)
            for i, what in enumerate(("kcal", "protein", "fat", "carbs")):
                got = round(sum(r[i] for r in items), 1)
                want = self.whole_day(label)[i]
                self.assertAlmostEqual(got, want, places=1,
                    msg=f"{label} {what}: rows sum to {got}, total says {want}")

    def test_every_cell_that_shows_its_working_is_arithmetically_right(self):
        """A reader asked for the calculation, not just the answer. A printed
        multiplication that does not come out is worse than no multiplication,
        so each one is evaluated and compared with the total beside it."""
        FRACTION = {"\u00bd": 0.5, "\u00bc": 0.25, "\u00be": 0.75,
                    "\u2153": 1/3, "\u2154": 2/3}

        def qty(text):
            text = text.strip()
            whole = ""
            while text and text[0].isdigit() or text[:1] == ".":
                whole += text[0]; text = text[1:]
            n = float(whole) if whole else 0.0
            for glyph, val in FRACTION.items():
                if glyph in text:
                    n += val
            return n

        checked = 0
        for label in ("Training day", "Rest day"):
            for row in self.cells(label):
                for cell in row:
                    if "=" not in cell:
                        continue
                    left, right = cell.split("=")
                    q_text, per = left.split("x")
                    got = qty(q_text) * float(per.strip())
                    want = float(right.strip())
                    places = 1 if "." in right else 0
                    self.assertAlmostEqual(round(got, places), want, places=1,
                        msg=f"{label}: '{cell}' does not come out")
                    checked += 1
        self.assertGreater(checked, 20,
                           "no cells showed their working, so nothing was checked")

    def test_the_header_matches_the_table(self):
        m = re.search(r"(\d+) calories \| ([\d.]+) g protein \| ([\d.]+) g fat "
                      r"\| (\d+) g carbohydrate", self.doc)
        self.assertIsNotNone(m, "header line not found")
        self.assertEqual([float(m.group(i)) for i in (1, 2, 3, 4)],
                         self.whole_day("Training day"),
                         "the header and the table disagree")

    def test_both_days_are_shown(self):
        self.assertIn("**Training day**", self.doc)
        self.assertIn("**Rest day**", self.doc)

    def test_the_document_has_no_quantity_artefacts(self):
        body = self.doc
        for bad in (" x roti", " x egg white", "0.5 x", " x boiled egg", " x paneer"):
            self.assertNotIn(bad, body, f"'{bad}' is back")

    def test_every_food_row_names_what_it_is_made_of_or_needs_nothing(self):
        composites = [n for n, f in FOODS.items() if f["unit"] == "serving"]
        for n in composites:
            self.assertIn("made_of", FOODS[n], f"{n} is a dish with no recipe")
            self.assertIn(FOODS[n]["made_of"], self.doc)

    def test_the_rest_day_instructions_are_derived_not_written(self):
        with open(os.path.join(HERE, "plans/example-a.json")) as fh:
            plan = json.load(fh)
        self.assertNotIn("rest_day_changes", plan,
                         "prose instructions can contradict the data")
        self.assertIn("day_rest", plan)

    def test_no_raw_data_key_leaks_into_prose(self):
        for key in ("insulated_gelpack", "typical_home", "day_rest", "made_of"):
            self.assertNotIn(key, self.doc, f"raw key '{key}' is in the document")


if __name__ == "__main__":
    unittest.main(verbosity=2)


class RestDayDiff(unittest.TestCase):
    """"Move the shake from 08:00 to 08:00" reached the document, because the
    training day calls that slot "after training" and the rest day calls it
    "morning". Same clock time, so nothing moved."""

    def diff(self, day, rest):
        import render
        return render.rest_day_diff({"day": day, "day_rest": rest}, FOODS)

    def test_a_relabelled_slot_at_the_same_time_is_not_a_move(self):
        out = self.diff({"08:00 after training": [["boiled egg", 2]]},
                        {"08:00 morning": [["boiled egg", 2]]})
        self.assertEqual(out, ["Nothing changes."], out)

    def test_a_real_move_is_still_reported(self):
        out = self.diff({"08:00 after training": [["boiled egg", 2]]},
                        {"17:00 office": [["boiled egg", 2]]})
        self.assertTrue(any("Move" in x and "08:00" in x and "17:00" in x
                            for x in out), out)


class RotationList(unittest.TestCase):
    """The document told a reader to rotate their sabji in a plan with no
    sabji in it, because the list was built from the food file rather than the
    plan."""

    def test_it_only_offers_foods_the_plan_serves(self):
        import audit, coherence, os, subprocess, sys
        subprocess.run([sys.executable, "render.py",
                        "--profile", "profiles/example-d-72f.json",
                        "--plan", "plans/example-d.json",
                        "--out", "/tmp/rot.md"],
                       cwd=HERE, capture_output=True, check=True)
        doc = open("/tmp/rot.md").read()
        if "Rotate freely within:" not in doc:
            return
        line = doc.split("Rotate freely within:")[1].split("\n")[0]
        plan = audit.load(os.path.join(HERE, "plans/example-d.json"))
        served = {n for _, _, n, _ in coherence._every_serving(plan)}
        for name, f in FOODS.items():
            if f.get("category") and name not in served:
                self.assertNotIn(name, line,
                                 f"{name} is offered and the plan never serves it")
