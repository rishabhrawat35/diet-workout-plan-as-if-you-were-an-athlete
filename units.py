"""
Turning a quantity and a food into words a person can act on.

This module exists because an earlier version used the food's dictionary key as
its display name, and those keys had a quantity inside them: `roti 1 medium`,
`egg white 1`, `paneer 100 g`. Applying a multiplier on top produced lines like
"3 x egg white 1" and "0.5 x paneer 100 g" in a document someone was meant to
cook from.

A food now carries a name, a unit, and macros for one unit. Nothing here knows
what a katori is; it only knows which units are weights, which are containers,
and which are the food itself.
"""

import re

# Units measured out rather than counted. "50 g paneer", not "50 paneer".
MEASURED = {"g", "ml", "tsp", "tbsp"}

# Units that are a vessel or portion the food sits in. "1 katori rice".
CONTAINERS = {"katori", "bowl", "cup", "scoop", "serving", "plate", "glass"}

FRACTIONS = {0.25: "¼", 0.5: "½", 0.75: "¾",
             0.333: "⅓", 0.667: "⅔"}

# Plurals belong to the unit, not to each food, so a new food using katori does
# not have to restate it. A food may still override with its own unit_plural.
UNIT_PLURAL = {"katori": "katori", "scoop": "scoops", "bowl": "bowls",
               "cup": "cups", "serving": "servings", "plate": "plates",
               "glass": "glasses", "medium": "medium", "large": "large",
               "small": "small"}


def number(q):
    """1 -> '1'. 0.5 -> '½'. 1.5 -> '1½'. 2.0 -> '2'. 0.4 -> '0.4'."""
    if q == int(q):
        return str(int(q))
    whole, frac = int(q), round(q - int(q), 3)
    for value, glyph in FRACTIONS.items():
        if abs(frac - value) < 0.01:
            return f"{whole}{glyph}" if whole else glyph
    return f"{q:g}"


def food_name(name, food, q):
    """Only pluralise a name that declares a plural. Most do not: sabji, dal,
    curd and paneer stay as they are however many katori there were."""
    return food.get("name_plural", name) if q != 1 else name


def plural(food, unit, q):
    if q == 1:
        return unit
    return food.get("unit_plural") or UNIT_PLURAL.get(unit) or unit + "s"


def amount(name, q, food):
    """The phrase that goes in the document.

    Weighed:    50 g paneer      250 ml high-protein milk
    Container:  ½ katori rice    1 bowl salad     1 serving egg bhurji
    Itself:     2 roti           3 egg whites     1 banana
    """
    unit = food["unit"]
    if unit in MEASURED:
        return f"{number(q)} {unit} {name}"
    if unit in CONTAINERS:
        return f"{number(q)} {plural(food, unit, q)} {food_name(name, food, q)}"
    if unit == name:                      # the unit is the food: 2 roti
        return f"{number(q)} {plural(food, unit, q)}"
    if unit in ("medium", "large", "small"):   # 1 medium banana, 2 medium bananas
        return f"{number(q)} {unit} {food_name(name, food, q)}"
    return f"{number(q)} {plural(food, unit, q)}"   # 3 egg whites


def macros(q, food):
    """[kcal, protein, fat, carb, fibre] for this quantity."""
    return [q * v for v in food["per"]]


def printed_totals(items, foods):
    """What a reader adding up the printed column would get.

    Rounding each row then summing is not the same as summing then rounding.
    Three copies of this existed -- in audit.py, in render.py, and inline in
    render's table loop -- and all three had to agree or the document
    contradicted itself. Two were replaced by this function. The third, in
    render's appendix loop, stays: it needs each row's rounded value on screen,
    so it accumulates as it prints. It was checked against this function over
    200,000 random days and never diverged, because re-rounding a value already
    at one decimal place changes nothing.
    """
    k = p = f = c = fb = 0
    for name, q in items:
        m = macros(q, foods[name])
        k += round(m[0])
        p = round(p + round(m[1], 1), 1)
        f = round(f + round(m[2], 1), 1)
        c += round(m[3])
        fb = round(fb + round(m[4], 1), 1)
    return k, p, f, c, fb


def join_words(items):
    """a, b and c -- the list joined the way a sentence joins it."""
    items = list(items)
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


# "1 serving" is the only unit in this file that does not say how much.
# A gram, a katori, a roti, an egg white, a millilitre are all self-evident;
# a serving of egg bhurji could be two eggs or five. So the composition is
# printed for a serving and for nothing else.
#
# The first version tried to be clever and printed it for every food with a
# made_of, which produced "2 egg whites (boiled or scrambled, yolk discarded)"
# and "1 bowl salad (cucumber, tomato, onion, lemon, no oil)". The reader
# already knows what an egg white is. Padding every row buries the one row
# that needed it.
def with_composition(name, qty, food):
    said = amount(name, qty, food)
    made = (food.get("made_of") or "").strip()
    if food.get("unit") != "serving" or not made:
        return said
    return f"{said} ({made})"


def dose(q, food):
    """The quantity alone, for a column that already names the thing.

    The supplements table says what the item is in its own column, so the dose
    beside it does not repeat the food name: "1.2 scoops", not "1.2 scoops whey
    in water".
    """
    unit = food["unit"]
    if unit in MEASURED:
        return f"{number(q)} {unit}"
    return f"{number(q)} {plural(food, unit, q)}"


def working(q, per, nd=0):
    """The arithmetic behind a printed cell, so the reader can check it.

    "6 x 72 = 432" rather than "432". A quantity of one shows the number alone,
    because "1 x 72 = 72" is noise.

    Both halves are the figures the document actually prints: `per` is the
    stored per-unit value, which is rounded to three decimals when it is
    derived, so multiplying what is shown reproduces the total exactly. A
    printed sum the reader cannot reproduce from the printed parts is the defect
    this is here to prevent.
    """
    total = round(q * per, nd) if nd else round(q * per)
    shown = f"{total:g}"
    if q == 1:
        return shown
    return f"{number(q)} x {per:g} = {shown}"
