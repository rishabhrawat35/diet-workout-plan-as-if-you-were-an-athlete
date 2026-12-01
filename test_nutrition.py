"""
Where the food numbers come from.

Four macro vectors in the food file were wrong at once: dry fruits claimed 700
kcal per 100 g for a mix that comes to 505, roti stated a 30 g atta roti while
describing a 35 g one, rice stated 54 g of raw rice while describing 50, and
curd stated the calories of 100 g while describing 150.

All four passed the energy-identity test, which is the only check the file had.
That test asks whether kcal agrees with 4/9/4 on the macros; a vector invented
self-consistently agrees with itself perfectly. Dry fruits was out by 39 per
cent and the identity reported 5.7, inside any tolerance anyone would set.

So the first test here is the one that matters: it asserts the identity CANNOT
find this class of error, so nobody tightens it and believes the problem solved.

    python3 -m unittest test_nutrition -v
"""
import copy, os, unittest
import audit, nutrition

HERE = os.path.dirname(os.path.abspath(__file__))
FOODS, ING = audit.load_foods(
    os.path.join(HERE, "data/foods-india-egg-dairy.json"),
    os.path.join(HERE, "data/ingredients.json"))


class WhyTheIdentityIsNotEnough(unittest.TestCase):

    def test_a_wrong_vector_can_satisfy_the_energy_identity(self):
        """The defect that shipped, reconstructed.

        The old dry fruits vector. Its calories were 39 per cent above what its
        own ingredients come to, and 4/9/4 on its macros lands within 6 per cent
        of its stated calories. Any tolerance loose enough to allow egg white
        (10.6 per cent out, because egg protein's Atwater factor is 4.36 and not
        4) is loose enough to pass this.
        """
        k, p, f, c, fb = 7.0, 0.175, 0.5, 0.55, 0.125
        implied = 4 * p + 9 * f + 4 * c
        self.assertLess(abs(implied - k) / k, 0.12,
                        "the identity should have passed this vector")
        real = nutrition.derive(FOODS["dry fruits"]["derived_from"], ING)
        self.assertGreater((k - real[0]) / real[0], 0.3,
                           "and the vector should have been a third too high")


class Provenance(unittest.TestCase):

    def test_every_food_is_derived_or_names_its_source(self):
        for name, f in FOODS.items():
            if f.get("derived_from"):
                continue
            self.assertTrue(f.get("source"),
                            f"{name} states its own vector and does not say "
                            f"where the numbers came from")

    def test_a_food_with_neither_is_refused(self):
        planted = copy.deepcopy(FOODS)
        planted["roti"] = {"unit": "roti", "tags": []}
        with self.assertRaises(ValueError) as e:
            nutrition.resolve(planted, ING)
        self.assertIn("no macro vector", str(e.exception))

    def test_a_food_with_both_is_refused(self):
        """Two sources for one number is the defect, not a convenience."""
        planted = copy.deepcopy(FOODS)
        planted["roti"] = dict(planted["roti"], per=[100, 3.2, 0.6, 20, 2.5])
        with self.assertRaises(ValueError) as e:
            nutrition.resolve(planted, ING)
        self.assertIn("both", str(e.exception))

    def test_an_asserted_vector_without_a_source_is_refused(self):
        planted = copy.deepcopy(FOODS)
        planted["banana"] = {"unit": "medium", "per": [105, 1.3, 0.3, 27, 3.1]}
        with self.assertRaises(ValueError) as e:
            nutrition.resolve(planted, ING)
        self.assertIn("where the numbers came from", str(e.exception))

    def test_a_recipe_naming_an_unknown_ingredient_is_refused(self):
        with self.assertRaises(ValueError) as e:
            nutrition.derive([["ghee", 10]], ING)
        self.assertIn("ingredient table", str(e.exception))

    def test_every_ingredient_names_its_source(self):
        for name, i in ING.items():
            self.assertTrue(i.get("source"), f"{name} has no source")
            self.assertEqual(len(i["per"]), 5, name)


class MadeOfAgreesWithTheRecipe(unittest.TestCase):
    """roti described 35 g of atta and priced 30. The sentence the reader
    checks and the numbers the engine uses have to be the same food."""

    import re
    GRAMS = re.compile(r"(\d+(?:\.\d+)?)\s*g\b")

    def test_a_gram_weight_in_the_sentence_appears_in_the_recipe(self):
        for name, f in FOODS.items():
            recipe = f.get("derived_from")
            if not recipe or f["unit"] in ("g", "ml"):
                continue
            said = [float(x) for x in self.GRAMS.findall(f.get("made_of", "") or "")]
            if not said:
                continue
            used = [g for _, g in recipe]
            for g in said:
                self.assertIn(g, used,
                              f"{name}: the sentence says {g:g} g and the recipe "
                              f"uses {used}")


class IngredientArithmetic(unittest.TestCase):

    def test_a_recipe_is_the_sum_of_its_parts(self):
        got = nutrition.derive([["almonds", 50], ["dates", 50]], ING)
        a, d = ING["almonds"]["per"], ING["dates"]["per"]
        for i in range(5):
            self.assertAlmostEqual(got[i], (a[i] + d[i]) / 2, places=2)

    def test_a_per_gram_food_is_its_ingredient_over_a_hundred(self):
        self.assertAlmostEqual(FOODS["raw paneer"]["per"][0],
                               ING["paneer, full fat"]["per"][0] / 100, places=3)

    def test_the_yeast_scoop_matches_the_label(self):
        """The label states a 39 g scoop with 31.2 g protein. That is the one
        figure in it that is not derived, so it is the one worth asserting."""
        self.assertAlmostEqual(FOODS["yeast protein in water"]["per"][1], 31.2,
                               places=1)


if __name__ == "__main__":
    unittest.main()


class TheTableHasToAddUp(unittest.TestCase):
    """A day-level reconciliation of macros against the calorie total used to
    block at ENERGY severity. Both sides were summed over the same foods by the
    same code, so the only thing that could make them differ was the Atwater
    factor each reference figure was computed with -- it could not catch a
    typo, and it did block a day holding enough almonds, walnuts or tofu."""

    def table(self, **kw):
        t = {"almonds": {"per": [579, 21.2, 49.9, 21.6, 12.5], "source": "x"},
             "dates": {"per": [282, 2.5, 0.4, 75.0, 8.0], "source": "x"},
             "tofu, firm": {"per": [144, 17.3, 8.7, 2.8, 2.3], "source": "x"}}
        t.update(kw)
        return t

    def test_the_real_table_passes(self):
        ing = nutrition.load_ingredients(
            os.path.join(HERE, "data/ingredients.json"))
        self.assertEqual(nutrition.energy_inconsistent(ing), [])

    def test_atwater_specific_figures_are_not_errors(self):
        """Nuts come out about 7 per cent below 4/9/4 and dates about 11,
        because the factors reference tables use are specific to the food."""
        self.assertEqual(nutrition.energy_inconsistent(self.table()), [])

    def test_a_transposed_fat_column_is_caught(self):
        bad = self.table(**{"cooking oil": {"per": [884, 0, 10.0, 0],
                                            "source": "x"}})
        names = [n for n, _, _ in nutrition.energy_inconsistent(bad)]
        self.assertIn("cooking oil", names)

    def test_a_small_figure_is_not_judged_by_a_percentage_of_itself(self):
        """Five per cent of 25 calories is one calorie, which rounding alone
        can produce, so the allowance has a floor in calories."""
        bad = self.table(**{"cucumber": {"per": [15, 0.7, 0.1, 3.6],
                                         "source": "x"}})
        self.assertEqual(nutrition.energy_inconsistent(bad), [])

    def test_a_bad_table_stops_the_load_rather_than_being_reported(self):
        import audit, tempfile, json as _json
        ing = _json.load(open(os.path.join(HERE, "data/ingredients.json")))
        ing["cooking oil"]["per"][2] = 10.0
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            _json.dump(ing, fh)
            path = fh.name
        with self.assertRaises(ValueError) as e:
            audit.load_foods(os.path.join(HERE, "data/foods-india-egg-dairy.json"),
                             path)
        self.assertIn("does not add up", str(e.exception))
        os.unlink(path)
