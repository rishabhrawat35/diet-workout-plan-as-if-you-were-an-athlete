"""
The supplements table against the meals.

This check has been written three times. The first two could not fail. The
first required one food name to contain the other and was asked to pair "whey
in water" with "whey protein". The second matched on a shared distinctive word
and went silent the moment the row was renamed "Protein powder", because both
of those words were on the too-common list and the row had no distinctive word
left. A document then went out stating three different whey doses.

So every test here is a planted contradiction that must be reported, and the
last one is the renaming that killed version two.

    python3 -m unittest test_coherence -v
"""
import copy, os, unittest
import audit, coherence

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    return audit.load(os.path.join(HERE, name))


FOODS = audit.load_foods(os.path.join(HERE, "data/foods-india-egg-dairy.json"),
                         os.path.join(HERE, "data/ingredients.json"))[0]
PLAN = _load("plans/example-a.json")


def _with_supplement_food(plan):
    """A plan that serves a supplement food and declares it, whatever the
    shipped example plans happen to contain."""
    pl = copy.deepcopy(plan)
    food = next(n for n, f in FOODS.items() if f.get("supplement"))
    slot = next(iter(pl["day"]))
    pl["day"][slot] = [i for i in pl["day"][slot] if i[0] != food] + [[food, 1]]
    slot_r = next(iter(pl["day_rest"]))
    pl["day_rest"][slot_r] = ([i for i in pl["day_rest"][slot_r] if i[0] != food]
                              + [[food, 1]])
    pl["floor_day"] = [i for i in pl.get("floor_day", []) if i[0] != food] + [[food, 1]]
    pl["supplements"] = [s for s in pl.get("supplements", [])
                         if not _names(s, food)]
    pl["supplements"].append({"item": "Protein powder", "food": food,
                              "when": "After training"})
    return pl, food


def _names(s, food):
    return s.get("food") == food


class Supplements(unittest.TestCase):

    def setUp(self):
        self.plan, self.food = _with_supplement_food(PLAN)

    def problems(self, plan):
        return coherence.supplement_problems(plan, FOODS)

    def test_the_consistent_plan_is_accepted(self):
        self.assertEqual(self.problems(self.plan), [])

    def test_the_floor_day_disagreeing_is_reported(self):
        """The failure that shipped. The check read `day` and `day_rest` and
        not the floor day, which is printed in the same document."""
        pl = copy.deepcopy(self.plan)
        for i in pl["floor_day"]:
            if i[0] == self.food:
                i[1] = 2
        self.assertTrue(self.problems(pl))

    def test_the_two_days_disagreeing_is_reported(self):
        pl = copy.deepcopy(self.plan)
        slot = next(iter(pl["day_rest"]))
        for i in pl["day_rest"][slot]:
            if i[0] == self.food:
                i[1] = 1.5
        self.assertTrue(self.problems(pl))

    def test_a_hand_written_dose_beside_a_named_food_is_reported(self):
        """Two sources for one number is the whole defect, so declaring a food
        and also writing a dose is refused rather than silently preferred."""
        pl = copy.deepcopy(self.plan)
        for s in pl["supplements"]:
            if s.get("food"):
                s["dose"] = "1 scoop"
        self.assertTrue(self.problems(pl))

    def test_a_supplement_served_with_no_row_is_reported(self):
        pl = copy.deepcopy(self.plan)
        pl["supplements"] = [s for s in pl["supplements"] if not s.get("food")]
        self.assertTrue(self.problems(pl))

    def test_two_rows_for_one_food_is_reported(self):
        pl = copy.deepcopy(self.plan)
        pl["supplements"].append({"item": "Whey", "food": self.food,
                                  "when": "After training"})
        self.assertTrue(self.problems(pl))

    def test_a_row_naming_a_food_that_does_not_exist_is_reported(self):
        pl = copy.deepcopy(self.plan)
        for s in pl["supplements"]:
            if s.get("food"):
                s["food"] = "whey protein"
        self.assertTrue(self.problems(pl))

    def test_renaming_the_row_changes_nothing(self):
        """Version two died here. The link is the `food` key, so the wording of
        the row is free to change and the check still sees the pair."""
        pl = copy.deepcopy(self.plan)
        for s in pl["supplements"]:
            if s.get("food"):
                s["item"] = "Daily shake"
        self.assertEqual(self.problems(pl), [])
        for i in pl["floor_day"]:
            if i[0] == self.food:
                i[1] = 2
        self.assertTrue(self.problems(pl),
                        "the check must still fire after the row is renamed")


class PrintedDose(unittest.TestCase):

    def test_the_dose_comes_from_the_meals(self):
        plan, food = _with_supplement_food(PLAN)
        row = next(s for s in plan["supplements"] if s.get("food"))
        self.assertEqual(coherence.supplement_dose(plan, FOODS, row),
                         coherence.units.dose(1, FOODS[food]))

    def test_the_dose_does_not_repeat_the_food_name(self):
        """The Item column already says what it is."""
        plan, food = _with_supplement_food(PLAN)
        row = next(s for s in plan["supplements"] if s.get("food"))
        self.assertNotIn(food, coherence.supplement_dose(plan, FOODS, row))

    def test_a_row_without_a_food_keeps_its_own_dose(self):
        plan, _ = _with_supplement_food(PLAN)
        row = {"item": "Creatine monohydrate", "dose": "5 g", "when": "x"}
        self.assertIsNone(coherence.supplement_dose(plan, FOODS, row))


class EveryServing(unittest.TestCase):

    def test_it_reaches_the_floor_day(self):
        """The flattener is what stops a new check from missing a day by
        forgetting its key, so it is tested directly."""
        plan, food = _with_supplement_food(PLAN)
        labels = {lbl for lbl, _, _, _ in coherence._every_serving(plan)}
        self.assertEqual(labels, {"training day", "rest day", "floor day"})

    def test_it_covers_every_day_key_the_render_prints(self):
        plan, _ = _with_supplement_food(PLAN)
        seen = {(lbl, n, q) for lbl, _, n, q in coherence._every_serving(plan)}
        want = set()
        for lbl, key in (("training day", "day"), ("rest day", "day_rest")):
            for items in plan[key].values():
                for n, q in items:
                    want.add((lbl, n, q))
        for n, q in plan["floor_day"]:
            want.add(("floor day", n, q))
        self.assertEqual(seen, want)


if __name__ == "__main__":
    unittest.main()


class Swaps(unittest.TestCase):
    """People describe their food with alternatives in it: paneer at dinner
    most nights, eggs when there is no paneer. Written as prose that would
    drift from the numbers, exactly as the supplements table did, so it is data
    and the two sides are checked."""

    PLAN = {
        "day": {"20:30 dinner": [["raw paneer", 50]]},
        "day_rest": {"20:30 dinner": [["raw paneer", 50]]},
        "swaps": [{"food": "raw paneer", "qty": 50,
                   "with": [["boiled egg", 2], ["egg white", 2]]}],
    }

    def problems(self, plan):
        return coherence.swap_problems(plan, FOODS)

    def test_a_swap_matching_calories_only_is_caught_on_protein(self):
        """This was the "fair swap" the first version accepted: 50 g of paneer
        for two eggs and two whites is 5 per cent out on calories and 90 per
        cent out on protein."""
        self.assertTrue(self.problems(copy.deepcopy(self.PLAN)))

    def test_too_little_food_on_the_other_side_is_reported(self):
        pl = copy.deepcopy(self.PLAN)
        pl["swaps"][0]["with"] = [["egg white", 2]]
        self.assertTrue(self.problems(pl))

    def test_too_much_food_on_the_other_side_is_reported(self):
        pl = copy.deepcopy(self.PLAN)
        pl["swaps"][0]["with"] = [["boiled egg", 6], ["egg white", 6]]
        self.assertTrue(self.problems(pl))

    def test_a_food_that_does_not_exist_is_reported(self):
        for key, val in (("food", "tofu"), ("with", [["tofu", 1]])):
            pl = copy.deepcopy(self.PLAN)
            pl["swaps"][0][key] = val
            self.assertTrue(self.problems(pl), key)

    def test_swapping_out_a_food_no_day_serves_is_reported(self):
        pl = copy.deepcopy(self.PLAN)
        pl["swaps"] = [{"food": "curd", "qty": 1, "with": [["curd", 1]]}]
        self.assertTrue(any("no day" in m for _, m in self.problems(pl)))

    def test_the_tolerance_is_not_so_wide_it_passes_anything(self):
        """A check that accepts every pair is not a check."""
        pl = copy.deepcopy(self.PLAN)
        pl["swaps"][0]["with"] = [["boiled egg", 3], ["egg white", 3]]
        self.assertTrue(self.problems(pl),
                        "234 calories for 148 should not count as a swap")


class Pairs(unittest.TestCase):
    """`pair` carries the partner's name and the document prints it. Setting it
    to `true` put "cable triceps pushdown (alternate with True)" into a
    finished plan, and nothing objected: every check read the field for its
    truthiness, and only the renderer read its value."""

    DAY = [{"name": "lateral raise", "muscle": "delts", "sets": 2,
            "reps": "12-15", "pair": "standing calf raise"},
           {"name": "standing calf raise", "muscle": "calves", "sets": 4,
            "reps": "8-12", "pair": "lateral raise"}]

    def test_a_matched_pair_is_accepted(self):
        self.assertEqual(coherence.pair_problems("D1", self.DAY), [])

    def test_an_unpaired_exercise_is_accepted(self):
        day = [{"name": "leg press", "muscle": "quads", "sets": 4,
                "reps": "8-12"}]
        self.assertEqual(coherence.pair_problems("D2", day), [])

    def test_a_boolean_is_reported(self):
        day = copy.deepcopy(self.DAY); day[0]["pair"] = True
        out = coherence.pair_problems("D1", day)
        self.assertTrue(out)
        self.assertIn("not the name of an exercise", out[0][1])

    def test_a_partner_not_in_the_session_is_reported(self):
        day = copy.deepcopy(self.DAY); day[0]["pair"] = "bench press"
        self.assertTrue(coherence.pair_problems("D1", day))

    def test_pairing_with_itself_is_reported(self):
        day = copy.deepcopy(self.DAY); day[0]["pair"] = "lateral raise"
        out = coherence.pair_problems("D1", day)
        self.assertTrue(any("with itself" in m for _, m in out))

    def test_every_shipped_plan_pairs_cleanly(self):
        import audit, os
        here = os.path.dirname(os.path.abspath(__file__))
        for name in ("example-a", "example-d"):
            plan = audit.load(os.path.join(here, "plans", name + ".json"))
            for day, exs in plan["week"].items():
                self.assertEqual(coherence.pair_problems(day, exs), [],
                                 f"{name} {day}")


class SwapAxis(unittest.TestCase):
    """Calories alone were checked, so a swap offering 80 g of paneer at 14.6 g
    of protein for eggs at 26.1 g passed: within 2 per cent on calories, 78 per
    cent out on protein. Some foods cannot match on both -- paneer costs about
    16 calories per gram of protein and an egg pair about 9 -- so a swap may
    name the axis it holds, and the one it does not is printed."""

    BASE = {"day": {"20:30 dinner": [["raw paneer", 80]]},
            "day_rest": {"20:30 dinner": [["raw paneer", 80]]}}

    def problems(self, swaps):
        plan = copy.deepcopy(self.BASE); plan["swaps"] = swaps
        return coherence.swap_problems(plan, FOODS)

    def test_the_protein_blowout_that_shipped_is_caught(self):
        out = self.problems([{"food": "raw paneer", "qty": 80,
                              "with": [["boiled egg", 3], ["egg white", 3]]}])
        self.assertTrue(out)
        self.assertIn("protein", out[0][1])

    def test_a_protein_matched_swap_is_accepted(self):
        self.assertEqual(self.problems([{"food": "raw paneer", "qty": 80,
                                         "with": [["boiled egg", 2], ["egg white", 1]],
                                         "matches": "protein"}]), [])

    def test_a_protein_matched_swap_that_does_not_match_protein_is_caught(self):
        self.assertTrue(self.problems([{"food": "raw paneer", "qty": 80,
                                        "with": [["boiled egg", 1]],
                                        "matches": "protein"}]))

    def test_an_unknown_axis_is_refused(self):
        out = self.problems([{"food": "raw paneer", "qty": 80,
                              "with": [["boiled egg", 2]], "matches": "fibre"}])
        self.assertTrue(any("not 'calories' or 'protein'" in m for _, m in out))
