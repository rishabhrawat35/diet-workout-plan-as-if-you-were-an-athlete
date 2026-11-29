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

## The food table: four wrong vectors, and why no check could find them

A reader went through the itemised macro table and said he did not think it
was correct. He was right about four foods, and the reason none of them had been caught matters
more than the four.

| Food | Said | Its own description comes to | Out by |
|---|---|---|---|
| dry fruits | 700 kcal per 100 g | 505, for equal parts almonds, walnuts and dates | 39 per cent |
| roti | 100 kcal | 119, for the 35 g of atta it describes | 16 per cent |
| rice | 195 kcal a katori | 178, for the 50 g of raw rice it describes | 10 per cent |
| curd | 90 kcal a katori | 92, for the 150 g it describes | right, and reached by a wrong route |

The file's only check was the energy identity: does kcal agree with 4/9/4 on the
macros. Every one of the four passed it. Dry fruits was out by 39 per cent and
the identity reported 5.7, which is inside any tolerance anyone would set, and
no tightening would have helped: a vector invented self-consistently satisfies
4/9/4 exactly as well as a correct one. The identity cannot find this class of
error. `test_nutrition.WhyTheIdentityIsNotEnough` asserts that it cannot, so
nobody tightens it and believes the problem solved.

Curd is the instructive one. Its 90 kcal was right. The reference figure behind
it was wrong -- an entry claiming 98 kcal per 100 g for full-fat curd, whose own
macros come to 71 -- and the derivation found that immediately, because the
derived vector failed the identity where the asserted one had not. A right
number reached by a wrong route is a number that will go wrong on the next edit.

### What replaced it

A food no longer states macros it was not given. It states one of two things.

- `derived_from`: a list of ingredients and gram weights. The vector is
  COMPUTED from `data/ingredients.json`, so there is no hand-written number to
  be wrong, and the sentence the reader checks is the recipe the engine used.
- `per` plus `source`: for a single item measured by the piece, where there is
  nothing to derive from. The numbers are asserted and the assertion names the
  table or label it came from.

A food with neither is refused. A food with both is refused, because that is two
copies of one number -- the same defect as the supplements table above, and the
same remedy.

Found while converting: an egg was priced two different ways in one file. Egg
bhurji and egg curry were built from a whole-egg ingredient, while `boiled egg`
asserted its own vector, so three boiled eggs and the three eggs inside a bhurji
disagreed. Both now derive from the one ingredient.

Also found, by the new document checker rather than by a test: the per-unit
table listed only the foods in `day` and `day_rest`, so a food appearing just in
the floor day was printed in the plan with no per-unit figure anywhere. The
third time this project has shipped a check or a table that read those two keys
and forgot the floor day. It now reads `coherence._every_serving`, which is the
one flattener that sees every day.

## Two defects in the rendered document, found by reading it

**The document named a floor the engine does not enforce.** Under the calorie
entry it said androgen output starts to fall below 75 per cent of maintenance,
which for this profile is 1,766 calories. The audit enforces energy
availability, and the lowest intake that clears it is 2,085. So the document
offered a figure 318 calories below what the engine would accept: a reader who
ate to the number printed in their own plan would have had the plan refused.
`physio.lowest_intake_kcal` now computes it, `physio.training_cost_kcal` is
shared with `energy_availability` so the floor printed is priced the same way as
the floor checked, and a test asserts the two agree.

**"Move the shake from 08:00 to 08:00."** The training day calls that slot
"after training" and the rest day calls it "morning", so `rest_day_diff` saw a
food leave one slot and appear in another and reported a move between two
identical clock times.

## checkdoc.py

The six checks that found most of the defects above were a script in /tmp,
rewritten from memory each time a document needed verifying. That is not a
check, it is a habit, and it was lost twice. It is now `checkdoc.py` in the
repository, with eight checks, run against every plan in the repo and not only
the one being worked on. Check 5 evaluates every multiplication the document
prints and compares it with the total beside it, which is the only way a printed
calculation is worth printing.

## The egg, priced three ways wrong

Three corrections in one conversation, each from the reader rather than a test.

**Half his eggs are whites.** The plan counted whole eggs. At 44 g an Indian
whole egg is 63 calories for 5.5 g of protein; its white is 15 calories for
3.2 g. So a white buys protein at 4.8 calories a gram against 11.3 for a whole
egg, and eating half and half frees about 190 calories a day at the same
protein. Nothing in the engine was wrong here -- the plan was simply built from
a food the person does not eat.

**Indian eggs are smaller.** The ingredient table is right for a USDA large
egg, which is 50 g of egg without the shell. An Indian egg as sold is about
50 g including shell, so roughly 44 g edible. Every egg is 8.6 calories and
0.76 g of protein lighter than the plan said, which across a dozen eggs a day
is 103 calories. `boiled egg` and `egg white` now derive from 44 g and 29 g,
and `test_nutrition.MadeOfAgreesWithTheRecipe` caught the first attempt at this
because the sentence said "a 50 g egg as sold" while the recipe used 44 -- the
check was written for exactly that disagreement and found it on its first real
use.

**Searching instead of reasoning.** Asked to spread the eggs through the day,
the obvious move was to enumerate combinations and keep the ones that cleared
every floor. That produced a plan with eighteen eggs a day at 2.53 g of protein
per kg, because the constraint set has no upper bound on protein and "most
eggs" was the tiebreaker. The constraints were all satisfied and the answer was
absurd.

Reasoning in order gives ten to twelve: the two drinks supply 93 g of protein
before any solid food, 54 per cent of the target; buy the fibre first, because
it is scarce and the cheapest sources carry protein too; then size the eggs to
the 45 g of protein still wanted. A search needs an objective, and a plan that
merely satisfies every constraint is not the same as a good plan.

## A swap is data, not prose

Dinner was described as paneer most nights and eggs when there is no paneer.
Written as a sentence that would drift from the numbers -- the supplements
defect again -- so `swaps` is a plan field naming the food, the quantity and
what replaces it. The document computes both sides, and `coherence.swap_problems`
refuses a pair more than 15 per cent apart on calories, because past that the
reader is being told to eat a different amount of food rather than a different
food.

## The engine learned a person's name

`coherence.swap_problems` shipped with a docstring naming the individual the
plan was for. `test_physio.NoPersona` exists for precisely this and failed on
the next run. The engine is meant to be general, and a module that explains
itself by referring to one person is not. Three test docstrings had the same
problem and were rewritten; the only remaining occurrence of the name is the
banned-word list in the test that enforces its absence.

## Three leaks and a scan that could not see them

The repository is public. Asked to check before a push, three things were in it
that should not have been.

| Where | What |
|---|---|
| `DEFECTS.md` | The first name of the person a plan was built for |
| `profiles/example-e-68m.json` | The same vertebral levels the privacy test names as private, in a shipped example |
| `nutrition.py`, `checkdoc.py` | Added this session, never added to the scan |

`test_physio.NoPersona` exists to prevent exactly this and found none of them,
because its file list was typed in: twelve names, chosen when the engine had
twelve files. Every file added afterwards was outside the scan, and the scan
reported success on what remained. A privacy check whose scope has to be
remembered is a privacy check that goes stale.

The list is now derived from `git ls-files`: every tracked `.py`, `.md` and
`.json` except the test files, which have to name what they ban.
`test_the_scan_covers_every_tracked_file` fails if that list comes back small or
if any of the modules it should obviously cover is missing, so an empty scan
cannot pass as a clean one. Planting the name in `DEFECTS.md`, an employer in
`nutrition.py` and a vertebral level in the shipped example are all caught now;
none of the three was before.

The levels came out of the example profile rather than off the ban list. The
engine matches injuries on the words "lumbar disc", so the levels were never
load bearing — they were detail copied from a real person into a file meant to
be generic, which is the thing the rule is about.

## A field read for its truthiness and printed for its value

`pair` carries the name of the exercise an alternated movement is paired with,
and the document prints it: "lateral raise (alternate with standing calf
raise)". Setting it to `true` instead put

    cable triceps pushdown (alternate with True)

into a finished plan. The audit passed. `checkdoc.py` passed. Every check that
touched the field read it for truthiness — `sum(e["sets"] for e in exs if
e.get("pair"))` — and only the renderer read its value, by which point there was
nothing left to validate against.

`coherence.pair_problems` now requires the value to be a string, to name an
exercise present in that same session, and not to be the exercise itself. The
third case is the one worth having: a pairing that points at itself is legal to
every type check and means nothing on the gym floor.

## The ledger asserted a set count for a plan it had not read

Under the volume entry the document said:

> this plan gives triceps 5.5 direct sets on purpose

The plan gave triceps **zero** direct sets. The 5.5 was half-weight credit from
three pressing exercises, and there was no triceps exercise anywhere in the
week. A reader counted the exercises and found it.

The sentence is now computed from `plan["week"]` by `ledger._below_the_range`,
which names each muscle under the useful range and distinguishes the two cases
the old text blurred: a muscle trained lightly on purpose, and a muscle with no
direct work at all. Same defect as the supplements table and the per-unit
figures before it — a number about the plan, typed next to the plan instead of
read out of it.

## RCA: a reader said the output was not right, and was right three times

The challenge was four claims: the skill was not run in order, the workouts and
reps never change, the later pages were never worked on, and the calorie and
protein sums are wrong. Three of the four held.

### The sums are right, and here is why that needed proving separately

Every check in this repository computes with the engine's own functions. A bug
in `units.printed_totals` or `audit.food_totals` would make `audit.py`,
`checkdoc.py` and the test suite all agree with it, and all report success. So
the arithmetic was re-derived by a throwaway script importing nothing but `json`
and `re`: each food's per-unit vector rebuilt from `data/ingredients.json` by
hand, each row summed, each day summed two ways (exact, and as the sum of the
printed rows), and the floors recomputed from Mifflin-St Jeor, 1.9 g/kg,
0.6 g/kg and 14 g per 1000 kcal. Fourteen vectors, both days and all four floors
matched the document exactly.

That is worth doing once per challenge and worth never skipping. A verification
that shares code with the thing it verifies proves only that the code is
self-consistent.

### The document printed a formula it did not use

In the appendix:

    - Basal rate 1759 calories, from the Mifflin-St Jeor equation...
    - Activity multiplier 1.45, built from a desk job, 5 training days...
    - Total daily requirement 2354 calories.

1759 x 1.45 is 2551. This person's maintenance is measured, not calculated, and
four pages earlier the same document says so: "2192 measured, plus what you do
outside the gym. The formula is not used here."

This is the defect commit c28dbca fixed on 9 October. It was fixed in
`ledger.py`, which prints the Energy entry, and not in `render.py`, which prints
the same facts again in "Where the numbers come from". Nothing tied the two
printers together, so one was corrected and the other kept its copy. Both now
call `ledger.maintenance_lines`.

Checks 1 to 5 all passed on that document. None of them reads two numbers
presented as a product.

### The same gap existed in the formula branch

`checkdoc.py` check 6, written for the above, immediately failed both shipped
example plans. Their maintenance does come from the formula, and basal x
multiplier was still short of the stated requirement -- by 71 calories for
example-a -- because activities the person lists are priced and added on top,
and no line said so. The arithmetic chain now closes in print: basal x
multiplier = a stated product, product + what was added outside the gym = the
requirement, and check 6 verifies each link.

### A swap matched on calories and rewrote the macros

The document offered 80 g of paneer for three eggs and three whites:

| | Paneer | Eggs |
|---|---|---|
| Calories | 237 | 234 |
| Protein | 14.6 g | 26.1 g |

Two per cent apart on calories, 78 per cent apart on protein, and
`coherence.swap_problems` tested calories only.

No quantity of eggs fixes it: paneer costs about 16 calories per gram of
protein and a whole-egg-plus-white pair about 9, so the two cannot match on both
axes at any size. A swap may now declare `"matches": "protein"` or
`"calories"`; the check enforces that axis, and the document prints both figures
and names the one that moves -- "237 becomes 141, 14.6 g becomes 14.2 g, -96
calories". The old test called the paneer-for-eggs pair a "fair swap", so the
test was encoding the defect; it now asserts the pair is caught.

### The training week does not change, and the engine cannot change it

`plan["week"]` is one week of five days. Its exercise entries carry `name`,
`muscle`, `sets`, `reps`, `pair` and `also` -- and no week or block field. The
same 28 exercises at the same sets and reps are printed for week 1 and week 24.
Progression is by load, and the engine never records a load, so nothing in the
plan or the document differs between a reader's second week and their seventh
beyond one instruction row in the calendar.

This is not a bug in a check. It is the shape of the engine: it builds one plan
and audits it, and has no concept of a plan over time. The reader noticing it at
week 7 with a stubborn muscle is the first real test of that design, and it
failed the test.
