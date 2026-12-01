#!/usr/bin/env python3
"""
Where a food's macro numbers come from.

Every food in the data file now answers one question before it is allowed to
state a macro vector: where did these numbers come from? There are exactly two
acceptable answers.

    "derived_from": [["whole wheat atta", 35]]

        The food is a recipe. Its vector is COMPUTED from the ingredient table
        and the gram weights, so there is no hand-written vector to be wrong.
        The food file states what the food is made of; the arithmetic is the
        engine's.

    "per": [...], "source": "USDA, egg, whole, raw"

        The food is a single labelled or tabulated item measured by the piece,
        where there is nothing to derive it from. The vector is asserted, and
        the assertion names its origin.

A food with neither is refused, and a food with both a recipe and a
hand-written vector is refused too -- that is two sources for one number, which
is the defect this module exists to remove.

Why it exists
-------------
Four vectors in the food file were wrong: dry fruits claimed 700 kcal per 100 g
for a mix of almonds, walnuts and dates that comes to 505; roti stated the
numbers for a 30 g atta roti while describing a 35 g one; rice stated 54 g of
raw rice while describing 50; curd stated the calories of 100 g while describing
150 g.

Every one of them passed the energy-identity test. That test asks whether kcal
agrees with 4/9/4 on the macros, and a vector that was invented self-consistently
agrees with itself perfectly. Dry fruits was out by 39 per cent and the identity
reported 5.7 per cent, which is inside any tolerance anyone would set. The
identity cannot find an error of this kind, and no tightening of it would have.

What finds them is reconciling the numbers against what the food is said to be
made of. That reconciliation is what this module does, and because the vector is
now computed rather than compared, the disagreement has nowhere to live.
"""
import json


# How far an ingredient's own listed energy may sit from its macros reconstructed
# at 4, 9 and 4 calories a gram.
#
# Reference tables compute energy with Atwater factors specific to the food, not
# the general 4/9/4, and the gap is real and one-directional: nuts come out
# about 7 per cent low because their fat and protein are incompletely absorbed,
# dates about 11 per cent, tofu about 10. So the tolerance has to be a share and
# not a flat number of calories, and a flat number is what the old day-level
# version of this check used. Fifteen per cent passes every reference figure in
# the table and still catches an ingredient entered with the wrong fat column,
# which is the error worth catching, because fat is 9 and everything else is 4.
ENERGY_RECONSTRUCTION_TOLERANCE = 0.15
ENERGY_RECONSTRUCTION_FLOOR_KCAL = 25


def energy_inconsistent(ing):
    """Ingredients whose listed energy does not follow from their macros.

    Returns [(name, listed, reconstructed)]. This is a data error in the table,
    not a problem with anybody's plan, which is why it is checked here against
    one ingredient at a time rather than against a day's total. A day's total
    carries one Atwater gap per food in it and nothing else, so checking the
    total measured how many nuts somebody was eating.
    """
    out = []
    for name, v in ing.items():
        kcal, prot, fat, carb = v["per"][0], v["per"][1], v["per"][2], v["per"][3]
        calc = prot * 4 + fat * 9 + carb * 4
        allowed = max(ENERGY_RECONSTRUCTION_FLOOR_KCAL,
                      kcal * ENERGY_RECONSTRUCTION_TOLERANCE)
        if abs(kcal - calc) > allowed:
            out.append((name, kcal, round(calc, 1)))
    return out


def load_ingredients(path):
    with open(path) as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def derive(recipe, ing):
    """[kcal, protein, fat, carb, fibre] for one unit of a recipe food.

    `recipe` is a list of [ingredient name, grams]. Ingredient vectors are per
    100 g, so each contributes grams/100 of its vector.
    """
    out = [0.0] * 5
    for name, grams in recipe:
        if name not in ing:
            raise ValueError(
                f"the recipe names the ingredient {name!r}, which is not in the "
                f"ingredient table. Add it with its source, or correct the name.")
        for i, v in enumerate(ing[name]["per"]):
            out[i] += v * grams / 100.0
    return [round(x, 3) for x in out]


def resolve(foods, ing):
    """Fill in `per` for every recipe food. Returns the foods, changed in place.

    Called once at load, before anything reads a macro vector, so the rest of
    the engine never needs to know which foods were derived and which were
    asserted.
    """
    for name, f in foods.items():
        recipe = f.get("derived_from")
        if recipe and "per" in f:
            raise ValueError(
                f"{name!r} states both a recipe and its own macro vector. The "
                f"vector is computed from the recipe, so a second copy can only "
                f"disagree with it. Remove the `per` field.")
        if recipe:
            f["per"] = derive(recipe, ing)
        elif "per" not in f:
            raise ValueError(
                f"{name!r} has no macro vector and no recipe to compute one "
                f"from.")
        elif not f.get("source"):
            raise ValueError(
                f"{name!r} states a macro vector of its own and does not say "
                f"where the numbers came from. Give it a `source`, or a "
                f"`derived_from` recipe.")
    return foods


def basis(food, ing):
    """One line naming where this food's numbers come from, for the document.

    A recipe food reads back its ingredients; an asserted one reads back its
    source. A food priced by the gram is a ratio rather than a weight -- its
    recipe is per gram, and "0.6 g boiled chickpeas" is a quantity nobody
    serves -- so it reads back as proportions instead.
    """
    recipe = food.get("derived_from")
    if not recipe:
        return food.get("source", "")
    if food.get("unit") in ("g", "ml"):
        if len(recipe) == 1:
            return recipe[0][0]
        total = sum(g for _, g in recipe)
        return ", ".join(f"{100 * g / total:.0f} per cent {n}" for n, g in recipe)
    return ", ".join(f"{g:g} g {n}" for n, g in recipe)


def sources(food, ing):
    """The distinct reference sources behind this food, for the document."""
    recipe = food.get("derived_from")
    if not recipe:
        return [food["source"]] if food.get("source") else []
    seen = []
    for n, _ in recipe:
        s = ing[n]["source"]
        if s not in seen:
            seen.append(s)
    return seen
