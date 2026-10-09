# Output defects, and what has to change

Found by reading the rendered document rather than the code. Every one of these
passed all 71 tests, because no test looked at what the document actually said.

## The root cause

A food's key doubles as its display name, and the key has a quantity baked into
it: `roti 1 medium`, `egg white 1`, `paneer 100 g`, `rice cooked 1 katori`. A
multiplier is then applied on top. Two quantities in one string is what produces
every line below.

## What the reader sees

| # | Renders as | Should be | Cause |
|---|---|---|---|
| 1 | `egg bhurji, 3 whole eggs, 2 x roti 1 medium` | three separate items | food names contain commas; items joined with commas |
| 2 | `3 x egg white 1` | `3 egg whites` | quantity in the key, multiplier on top |
| 3 | `2 x roti 1 medium` | `2 roti` | same |
| 4 | `0.5 x rice cooked 1 katori` | `½ katori rice` | same, plus decimals for fractions |
| 5 | `0.5 x paneer 100 g` | `50 g paneer` | a gram weight cannot take a multiplier |
| 6 | `dal cooked 1 katori (toor, moong...)` | `dal (toor, moong...)` | key used as a category label |
| 7 | `6 x boiled egg 1` in the floor day | `6 boiled eggs` | same as 2 |

## What is missing

| # | Gap | Why it matters |
|---|---|---|
| 8 | No macros per food item | The reader cannot swap anything without guessing |
| 9 | No per-meal subtotal | No way to see where the day's calories sit |
| 10 | Nothing verifies items sum to the meal, or meals to the day | The only total shown is computed separately from the items |
| 11 | The rest day is prose, never audited | `audit.py` checks one day. Two of every seven days are unchecked. |
| 12 | Appendix explains formulas, not decisions | The reader learns how BMR works, not why they train five days |

## The changes

| Step | Change | Files |
|---|---|---|
| 1 | Split food key into name, unit, and macros per one unit | `data/foods-*.json` |
| 2 | Composite dishes carry an ingredient list, not a comma name | `data/foods-*.json` |
| 3 | Quantity formatter: fractions, grams, plurals | `render.py` |
| 4 | Per-meal macro table with item rows and subtotals | `render.py` |
| 5 | Arithmetic verification: items to meal to day to target | `audit.py` |
| 6 | Rest day becomes real data and gets audited | `plans/*.json`, `audit.py` |
| 7 | Key decisions, generated from the profile | `decisions.py`, `render.py` |
| 8 | Tests for every row above | `test_render.py` |

## Status

All twelve fixed and covered by tests in `test_render.py`, which reads the
rendered document rather than the numbers behind it. That is the gap that let
every defect above ship: 71 tests passed while the document said "3 x egg
white 1".

Found while fixing, not in the original list:

| Defect | Fix |
|---|---|
| Header said 218 g carbs, the table said 219 | One rounding pass feeds both |
| Rest day showed a training-day calorie target | Target row carries only the floors that apply to every day |
| `epa_dha`, `iron_heme` printed as labels | Reader-facing names in `PATTERN_RISK` |
| `typical_home`, `insulated_gelpack` printed in prose | Word tables in `decisions.py` |
| "Stop the deficit at 89.0 cm" | `:g` format |
| A moved food read as a deletion plus an addition | `rest_day_diff` detects moves |
| Rest day lost 20 g of protein when the whey was dropped | The scoop moves to 17:00 instead |

## The supplements table, which three versions of one check could not police

The supplements table was hand-written prose and the meals were data. Nothing
compared them, and a document went out stating three different doses of the
same thing: 2 scoops in one meal slot, 1.2 scoops in another, 1 scoop in the
supplements table. A reader checking one against the other finds the plan
contradicting itself with no way to know which is right, and stops trusting
every other number on the page.

Three attempts, two of which could not fail:

| Version | Rule | How it failed |
|---|---|---|
| 1 | One food name must contain the other | "whey in water" against "whey protein": neither contains the other, on the exact pair it was written for |
| 2 | The names must share a distinctive word | The row was renamed "Protein powder". Both words were on the too-common list, so the row had no distinctive word left and matched nothing. The check went silent without failing. |
| 3 | The food declares `supplement: true`, the row declares `food`, the dose is printed from the meals | — |

Version 2 is the worse failure. Version 1 reported nothing and the pair was
visibly unmatched; version 2 worked, was proven to work, and was then disabled
by an edit to the prose it was checking. A check that depends on the wording of
the thing it is checking is not a check.

Version 3 removes the comparison instead of improving it. The dose in the
supplements table is rendered from the quantity the meals give, so there is no
second copy to disagree. What remains to be checked is structural and cannot be
reworded away:

| Check | Fires when |
|---|---|
| The food is served and no row names it | A supplement is dosed in the meals and missing from the table |
| A row names a food that does not exist | The link is a typo |
| A row names a food no day serves | The dose has nothing to come from |
| A row names a food and writes its own dose | Two sources for one number |
| Two rows name one food | Two doses in the table |
| The days serve different amounts | There is no single dose to print |

Also found by it: the same contradiction in `plans/example-a.json`, the public
example. Its floor day said 2 scoops against 1 scoop everywhere else. The
defect was never personal to one plan.

Third thing the check found: `coherence._every_serving` now flattens every day
in a plan, the floor day included. Version 2 read `day` and `day_rest` only, so
the floor day printed at the bottom of the same document was never compared
with anything.

This is the fourth check in this project deleted or rewritten for being unable
to fail, after `blocks.problems`, the vacuous monotonicity test, and
`strength_goals` with no caller. The pattern is the same every time: the check
was written, it passed, and nobody asked what would make it fail.
