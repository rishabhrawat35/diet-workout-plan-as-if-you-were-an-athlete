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

## Sourcing the engine's own numbers, and the six defects that fell out

A reader asked why the engine was bound by hard-coded rules at all, and whether
the agents could decide instead. There are no agents: the repository is fourteen
stdlib modules with no model calls, and the only hits for "agent" anywhere in it
are notes recording that a loop was deleted. So the rules were not competing
with expertise. They *were* the expertise, and nobody had written down where any
of them came from.

Two independent sourcing passes were run over all of them and only their
agreements kept. Of thirty-four thresholds, seven rest on a measured quantity or
an official recommendation, eleven have a supported direction and a chosen
number, and sixteen are rules of thumb — thirteen of those with no identifiable
source at all. That is now in `evidence.py`, one entry per threshold, with the
population each number was measured on, and `test_evidence` fails the build if a
threshold is added without one.

The exercise was meant to produce citations. It produced six defects.

### The severity ordering was never connected to the gate

`severity.py` ranks problems across seven levels and the docstring calls the
ordering "the design". `RANK` was imported nowhere outside the tests, and
`audit.py` ended with `sys.exit(1)` for any violation at all. So a meal nobody
would keep eating blocked a hand-over exactly as hard as food held past its safe
limit, and the ranking was used only to sort the printout.

`BLOCKS` and `ADVISES` now decide the exit code. `coherence`, `distribution`,
`palatability` and the new `flag` level print and exit 0.

A first version of this put `refusal` and `safety` in a group that exited 2,
which made a gym missing a cable stack indistinguishable from a pregnancy. Exit
2 belongs to `life_stage_stop`, which runs before any violation is collected.

### An estimate with a 240-calorie error bar was refusing plans in the voice of a measurement

The energy availability floor is 30 kcal per kg of fat-free mass. Fat-free mass
is estimated from a waist measurement by a formula whose own validation reports
interquartile precision of 4.2 percentage points of body fat for men. Carried
through, the intake floor moves by about 240 calories across that band — wider
than the question being asked of it. The audit raised a `floor` and blocked.

The floor itself was measured on 29 habitually sedentary, regularly menstruating
women over five-day exposures, with luteinising hormone pulsatility as the
outcome. No equivalent threshold has been established in men, and a later
secondary analysis reports a linear dose-response with no threshold at all.

Now: the verdict is computed at both ends of the band. Both ends under the floor
is a breach that survives the estimate, and it blocks for a woman, who is in the
population it was measured on, and reports for a man, who is not. A straddle
raises a `flag` that says a body-composition measurement would settle it and
this engine cannot.

### The per-sitting protein dose for older adults was a unit mix-up

`dose_g` returned 0.55 g/kg from age 60. No source says that. The measured
plateau in older men is 0.40 g/kg of bodyweight, which is 0.60 g/kg of *lean*
mass; both sourcing passes independently concluded that 0.55 had arrived by
interpolating between the two denominators. It is 0.40 for everyone now, which
is also the published per-meal recommendation.

### Resistance training was priced as squats, and priced two ways

`training_cost_kcal` used 5 METs. That is the compendium value for weight
training focused on squats and deadlifts. The code for multiple exercises at 8
to 15 repetitions — what this engine actually prescribes — is 3.5. The
overstatement was about 40 per cent.

Worse, `activity_kcal` subtracted the resting term (`met - 1`) and
`training_cost_kcal` did not, so the same quantity was priced two ways in the
same module. This is the egg-priced-twice defect in a new place, and it survived
longer because nothing compares the two functions to each other. Both net it out
now, and a test asserts the floor and the availability calculation agree.

### A size goal on arms was checked by nothing

`FREQ_EXEMPT` excused biceps, triceps, core and delts from the twice-a-week
floor, the set ceiling and the priority minimum. The exemption is reasonable for
muscles fed by the compound lifts — and it was unconditional, so naming one as a
goal did nothing. The goal was accepted, printed in the document under "what you
said you are training for", and enforced by no check at any point. That is the
sixth check in this engine that could not fire.

The exemption now lifts for any muscle named as a goal.

### A risk threshold had become a stopping rule, and a safety default had become a refusal

Waist at half of height is a cardiometabolic risk classification: below 0.5 is
healthy, 0.5 to 0.59 is increased risk. `deficit_stop_waist_cm` used it as the
point at which to stop asking for a deficit, which is not what it measures —
reaching 0.5 means leaving the increased-risk band, not that further fat loss is
unwise. It flags now.

The rule barring a top-of-range below 6 reps from age 65 raised a `refusal`. The
NSCA position statement on resistance training for older adults recommends 6 to
12 repetitions for strength and endorses progressing healthy older adults to 70
to 85 per cent of one-repetition maximum — a range whose bottom is exactly six
rather than above it. The rule was stricter than the guideline it appeared to
come from. It flags now, and its entry says it is a conservative default for an
unsupervised novice, which is what it always was.

## A seventh check that could not fire, caught before it shipped

`test_physio.GoalsOnlyTighten` asserts that the baseline cases actually raise
each protected severity, so that the monotonicity test above it has something to
lose. One of the protected severities was `energy`. After session length moved
to `flag`, the only remaining `energy` raisers are arithmetic contradictions —
macros that do not sum, printed rows that do not add — which are properties of
the food data and cannot be produced or removed by a profile override or a goal.
The assertion had become unsatisfiable by construction.

It was replaced with `flag`, which is reachable from a profile and is now where
four formerly blocking bounds live. Had it been left, the test would have been
the seventh instance of the defect class this file exists to track.

## Three code identifiers reached the rendered document again

The provenance section renders the registry's own prose. The first render put
`fat_free_mass_kg`, `may_block`, `tdee()`, `measured_tdee_kcal`,
`energy_availability` and `waist_height_flag` in front of a reader, inside
sentences explaining where a number came from.

This is the `epa_dha:` defect returning through a new door: a field written for
maintainers was rendered for readers. `test_evidence.NoCodeIdentifierReachesTheReader`
now rejects snake_case, SCREAMING_CASE and call syntax in every field the
document prints, and a `label` field carries the reader-facing name so a key is
never prettified into one.

The same render surfaced one other thing: the document instructed the reader to
keep a written record of every set and bring the last two sessions to each
session. The reader had said plainly that daily logging was not going to happen.
The document now asks for one line a week, which is what `checkin.py` reads.

## The engine had no memory of whether a plan was followed

Named here in an earlier entry as a design limitation and not fixed: the engine
recorded no adherence and no load. Every re-run therefore read a weight that had
not moved as evidence about the plan's numbers, and the only lever it could
reach for was to change those numbers. The available evidence could not
distinguish a plan that does not work from a plan that was done seven times out
of fifteen.

`checkin.py` reads one row a week: date, weight, waist, sessions done against
sessions planned, and the working weight on the lifts the measure table names.
Everything it raises is a `flag`, because it is evidence about the evidence.

Two consequences worth stating. A weight can be excluded from the trend with a
reason while still counting in the adherence tally — a week nobody trained is
still a week nobody trained, and a weight taken during a fever is not a
measurement of anything the plan did. And a tracked lift that has not moved is
only reported when the sessions actually happened, because a weight that did not
move in a block that was half trained was not tested.

The progression rule — add weight once the top of the rep range is reached on
every set for two sessions running — was previously an instruction nothing could
check. The load column is the first record against which it can be.

## The plan now has more than one week in it

Also named earlier and not fixed: `plan["week"]` held one training week, so week
1 and week 24 printed identically while the calendar varied only calories and a
sentence.

`week_overrides` is optional and holds a training week per block kind. Every
override goes through the same checks as the full-volume week, which is why
those checks were extracted into `week_problems` first: the obvious way to add a
second week to a function that handled one would have been to copy it, and that
is how an engine ends up with two slightly different ideas of what a legal
training week is. A block kind the calendar does not have is refused, with the
legal kinds listed.

## The sourcing commit was reviewed adversarially, and it was wrong six ways

Two independent reviews were run over the commit above, one looking for safety
regressions and one for this repository's own defect classes. Both returned "not
ready". They were right, and what they found matters more than what the commit
fixed, because four of the six are things the commit itself asserted.

### The gate rule was incomplete, and the engine it produced passed a starvation plan

The rule was: a bound is enforced only when its number is anchored and the
quantity it is compared against is measured. Applied to every threshold at once,
it demoted the fat floor (no identifiable source), the loss-rate cap (a midpoint
of a recommended range), the energy-availability floor (rests on an estimated
fat-free mass) and the session-length bound (per-set times with no source).

Each demotion was defensible on its own. Together they left protein and fibre as
the only calorie-sensitive bounds that could still block, and both are
satisfiable at near-starvation intake. The review built a plan — from foods
already in the shipped food file, with no profile edits — feeding **974 calories
a day to an 81 kg man training five times a week**: 8 g of fat, energy
availability of 13 against a floor of 30, losing 1.25 kg a week against a cap of
0.61. The engine printed `PASS -- nothing blocking` and exited 0. The old engine
exited 1 on three separate floors.

The error was treating "we are not certain of this number" as "we may not act on
it". They are different claims. A second axis now records what being wrong
costs: a bound marked `severe` is enforced whatever its provenance, and `role`
prints "enforced as a precaution, not because the number is firm" so the
document says which kind of enforcement a reader is getting. Four bounds are
enforced that way.

### The error bar was used to excuse a bound rather than to widen it

The availability verdict blocked only when both ends of the fat-free-mass band
breached the floor, and flagged a straddle. Since the harsh end of the band is
the leaner estimate, that meant a reader whose point estimate was already under
the floor received an advisory. The precautionary end of a safety band is the
harsh end; it is now judged there.

The same check blocked for a woman and only reported for a man, on the grounds
that the threshold was established in women. That was wrong twice. "No
equivalent has been established in men" is a reason to tell the reader so, not a
reason to let a man eat 974 calories a day — and the test was `sex == "f"`,
which counted a 72-year-old postmenopausal woman as inside a population defined
by regular menstruation. The distinction is gone. The population is still
printed, because it is worth knowing.

### The 65-and-over rep rule was demoted on a misreading of its own code

The entry said the rule was stricter than the NSCA position statement, whose
strength range for older adults starts at exactly six repetitions. That would be
true if the rule tested the bottom of the prescribed range. It tests the top:
`_top_rep` returns the largest number in the rep string, so "6-12" yields twelve
and never fires, and the rule only ever fired on a prescription sitting entirely
at or below five reps — below the guideline, not above it. It was aligned with
the NSCA statement the whole time.

The demotion had let a 72-year-old first-timer ship with 3-5 rep leg press in a
58-minute session against a stated 45-minute budget. Restored to a refusal.

### The per-sitting dose was "corrected" on reasoning that does not hold

Both sourcing passes read the older-adult 0.55 g/kg as a bodyweight-for-lean-mass
mix-up, because Moore's plateau in older men is 0.40 g/kg of bodyweight and 0.60
g/kg of lean mass. It was set to 0.40 for everyone.

The review did the arithmetic the commit did not. For a young adult, 0.4 is a
measured breakpoint of about 0.24 to 0.25 plus roughly two standard deviations
of margin. Setting an older adult to 0.40 hands them their own population's
**central estimate with no margin at all**, while the younger reader keeps the
margin. Moore's older figure is 0.40 ± 0.19, so 0.55 is about mean plus 0.8
standard deviations — the same kind of allowance, not a unit error. Restored,
with the margin stated rather than inferred.

The commit had also written the opposite principle into `protein_target_g`
twenty lines away: that removing an unsourced age step would lower a protective
floor on the strength of the step size being unsourced, "which is the wrong
trade". That principle was applied where it raised a bound and ignored four
times where it would have kept one.

### Two claims in the commit message and in this file were simply false

**"The sixth check that could not fire."** The commit said `FREQ_EXEMPT` excused
arms from the twice-a-week floor, the set ceiling *and the priority minimum*,
and that a size goal on triceps was "enforced by no check at any point". The
review ran the old commit with a triceps size goal and got
`floor  triceps is a priority with 5.5 sets/week, under the 12 floor` — the
priority-minimum loop was never gated by the exemption, at any commit. What the
change actually did was lift the exemption for the frequency floor and the set
ceiling, which is worth doing and is not a check that could not fire. Inflating
that count in the one file kept to track it is the worst place to be loose.

**"`deficit_stop_waist_cm` ... It flags now."** It was never raised, at this
commit or any earlier one. It is printed in the document and in the ledger and
nothing else, so there was nothing to demote. The repurposing of a
cardiometabolic risk threshold into a point at which to stop dieting is real,
and it is a document problem rather than a gate problem.

### The reason given for netting out resting metabolism was wrong

Subtracting the resting term from the gym cost is correct — the definition of
energy availability is intake minus the cost of exercise *above* rest, divided
by fat-free mass. The commit justified it as removing a double count, because
the other activity pricing already subtracts one. The gym cost never enters
maintenance at all, so nothing was being counted twice. Right answer, wrong
argument, and the wrong argument would have licensed subtracting a resting term
somewhere it genuinely is not double counted.

### The eighth check that could not fire shipped in the commit that caught the seventh

`level_for(key, default)` returned `default` when the registry said the bound
could block, and `flag` otherwise. It was called with four keys, and all four
had been demoted, so the `default` branch — including the `energy` severity
passed at the session-length site — was unreachable. The test asserting the gate
was wired checked only that *something* called the function, and passed while
the function was a constant.

Every bound now reads its severity from the registry, so the branch is reachable
for the twelve bounds that block, and `test_evidence` asserts it returns the
registry's severity for each of them.

### Nothing tested any of it

Six mutations, each run against the full suite: reverting the `FREQ_EXEMPT` fix,
deleting the entire availability verdict, removing the frequency floor, removing
the priority minimum, removing the sex distinction the commit argued for at
length, and disabling the 65-and-over rep rule. All 215 tests passed through
every one of them. Two of the new tests were tautologies — they asserted
`may_block`'s own definition back to itself and could not fail for any data —
and one asserted the presence of the word "CORRECTED" in a prose field while the
correction itself was reverted.

`test_gate.py` is the answer: it runs `audit.py` on plans that breach each bound
and asserts the exit code, which is the only thing a reader experiences. It
starts with the 974-calorie plan.

### The provenance section printed prose about numbers it no longer used

The registry's source and note fields restate about a dozen live numbers. The
review changed four of the constants — the superset time factor, the warm-up,
the aerobic floor, the rep floor — found the whole suite green, and found the
document still printing the old figures as current. The entry for the gym MET
value was the clearest case: a reader's first line was "Code 02052 ... is 5.0
METs" for a threshold whose value is 3.5, with the correction two lines below.

`live_value` reads each number back out of the module that owns it, the document
prints "In force for you" beside the provenance, and a test compares the two. A
threshold that cannot be read back has to be listed with the reason.

`unsourced()` was keyed on whether the `source` field began with the words "no
identifiable source", so rewording one entry moved a published count from 13 to
12 with nothing failing. This repository already has that lesson written down
about a supplements check: a check that depends on the wording of the thing it is
checking is not a check. It is an explicit field now.

### Smaller things the same reviews found

- The intake floor the document names fell below the line the same document
  calls too deep a deficit, for two profiles, once the gym cost was repriced.
  There were two definitions of "too deep"; `hormone_factors` now compares
  against the enforced floor, so there is one.
- The healthy body-fat band was corrected for women and then applied at every
  age, printing the twenty-to-thirty-nine figures to a 72-year-old under the
  words "healthy body fat for you". The source reports bands by age.
- The volume ceiling was still unenforceable on any exempt muscle: 40 weekly
  sets of delts against a ceiling of 22 passed. The exemption's own rationale is
  about indirect volume making a weekly *minimum* meaningless, and it was
  applied to the ceiling as well.
- `goal["of"]` was never validated, so a reader who wrote "arms" got a violation
  about a muscle that does not exist while the muscles they meant stayed exempt.
  It is validated now — and the first version of that validation refused a
  shipped example for wanting a bigger leg press, because a size goal names a
  muscle and a strength goal names a lift.
- `week_overrides` could not express a deload week, which is the only case it
  was built for: `BLOCK_INSTRUCTION["deload"]` says half the sets, and the
  override was held to the full-volume week's priority minimum. The only
  override the test suite called legal was an unreduced copy of the full week.
- The audit's own constants — 7,700 kcal per kg, the four-hour cooked-rice cap,
  three rounding allowances — sat outside the scan that is supposed to stop the
  registry falling behind, because the scan covered three modules and `audit.py`
  was not one of them.
- The Measure table still said "Daily" twice, two sections after the document
  told the reader one line a week was the whole record.
- The intake floor sentence told a 72-year-old woman the floor protects
  "androgen output".

## Three fields that each did two jobs

These came out of applying the engine to a real second cycle rather than a
first build, and all three are the same shape: one field answering two
questions, so a correct edit for one question produced a false answer to the
other.

**`activities` priced energy and counted aerobic minutes.** The rule was that
with a measured maintenance figure the list holds only what has been added
since measuring, so an activity already inside the measurement had to be
deleted. Deleting it was right for the calorie total and wrong for everything
else: the same list is what `aerobic_minutes` reads against the 150 minute
public-health floor, and it is what the document prints as the instructions to
keep following. Removing a daily walk somebody still takes stopped
double-charging it and reported their weekly aerobic minutes as zero in the
same edit. Entries now carry `already_measured`, which prices them at zero and
leaves them in the list.

**The injury map held diagnoses, so a symptom got nothing.** Every key named
something a clinician had already identified. Someone reporting pain nobody has
examined matched no key, so `banned_movements` returned nothing for it and
`refer_out` printed a line saying nothing was excluded. That line is the worst
of the three available answers: it neither protects the joint nor asks a
question. `PRECAUTIONARY_INJURIES` marks the keys that describe a symptom
rather than a finding -- `knee pain` is the first -- and those hold the
movements that load the joint while still referring out. The reasoning is the
`harm="severe"` reasoning: a few weeks without leg extension is recoverable and
loading a damaged joint is not.

**`sessions_done` absent read as zero.** `checkin.py` opens by saying that
absent fields are absent and not zero, and then `adherence` read the session
count with a default of 0. A row carrying a plan of five sessions and no count
came out as nought out of five, which tripped the adherence floor and made the
engine refuse to read the weight -- the same answer it gives someone who
trained not at all. That is the most likely first row anyone ever writes,
because the week before the first check-in is the week nobody was counting.
Rows without a count are now excluded from both sums and reported as unknown
adherence, which is a different thing from low, and a stalled lift is only
reported when adherence is known to be at or above the floor rather than
whenever it could not be computed.

Also fixed here: the chest referral said glandular tissue "does not respond at
any body fat level", which a reader takes as untreatable. Fat loss is what it
does not respond to. It now says that, says the options depend on how long the
tissue has been present, and says an early examination is worth more than a
late one.

## The printed floor was not the enforced floor, for the second time

`lowest_intake_kcal` is what the document prints as the least a person may
eat. The audit was changed to judge energy availability at the leaner end of
the fat-free-mass error bar, because the precautionary end of a safety band is
the harsh end, and this function was left reading the point estimate. The gap
is around a hundred calories, in the direction that matters: the document named
an intake the audit would refuse, so a reader who followed the document would
have been turned down by the plan built from it.

That is the exact defect the function's own docstring was written about. The
first time, the document quoted 75 per cent of maintenance while the engine
enforced an energy-availability floor. The second time, the two agreed on the
rule and disagreed on which end of an error bar to read it at. Both are the
same failure: two places computing the same number.

Two tests broke on the fix, and both were testing coincidences rather than the
thing they claimed to test.

`test_one_definition_of_the_training_cost` divided the floor by the point
estimate, so it only ever proved the two agreed on the cost of training. It now
divides by the same mass the floor is built from.

`test_the_floor_is_not_a_fraction_of_maintenance` asserted the floor differed
from 75 per cent of one profile's maintenance by more than 25 calories. The new
floor lands 9 calories away from it, by accident. The direction had already
broken once before, when resistance training was repriced from 5 METs to 3.5.
What makes a fraction a fraction is that the ratio is the same for everybody,
so the test now reads every example profile and asserts the floor-to-
maintenance ratio moves across them. One profile cannot settle it.

## A region that was not a region

The tibialis anterior was added as a region of calves, on the reasoning that a
plan which never names it never trains it. The reasoning was right and the
placement was wrong.

Regions share their muscle's weekly set budget, because the 10-to-22 bound is a
dose for one muscle group. The tibialis anterior is a different muscle group on
the other side of the ankle, so the six sets of dorsiflexion that the balance
check asks for came straight out of the gastrocnemius and soleus allowance. A
plan already at the 22 set ceiling could not add the movement it was being told
to add without taking it off the muscle it was trying to grow. Two checks that
were both right disagreed because the vocabulary put them in one bucket.

It is its own muscle now, with its own bound, and what links it to the calf is
`BALANCE_PAIRS` at the pattern level, which is where the relationship actually
lives. The two library movements that declared it as a region now declare it as
a muscle.

## A sets-and-reps table cannot say how

Every exercise in the plan had a name, a set count and a rep range, and nothing
else. For most movements that is enough. For the two that mattered most in a
plan built around an unexamined knee -- how deep the leg press goes, and where
the calf raise pauses and how slowly it lowers -- there was nowhere to put the
instruction. The engine could hold a movement back for an injury and had no way
to state how to perform the ones it kept.

The instruction belongs to the movement, not to one person's plan, so it is a
`how` field on each of the 43 entries in the exercise library, beside the
pattern and the equipment. The audit refuses a plan containing a movement
without one, the document prints a row for each, and a test asserts no `how`
restates a set or rep count, because the field exists to say what the table
cannot. Putting it on the plan instead would have let a depth limit for a knee
stay behind after the exercise it belonged to was swapped out.

## A check whose two sides came from the same place

A day's macros were reconciled against its calorie total at 4, 9 and 4 calories
a gram, with a 25 calorie allowance, raised at ENERGY severity, which blocks.

Both sides were summed over the same foods by the same code. The only thing
that could ever make them differ is the Atwater factor each reference figure
was computed with: tables use factors specific to the food, and nuts come out
about 7 per cent below 4/9/4, dates about 11, tofu about 10, because their fat
and protein are incompletely absorbed. So the check could not catch an
authoring error, which is the only error it was written for, and it did block
a day that contained enough almonds, walnuts, peanuts, dates or tofu. The
obvious way to satisfy it was to remove the food.

It was found by adding tofu to a plan, for a reader who had changed what he
eats, and watching a working plan start failing at a blocking severity.

The concept is worth keeping at the level where a disagreement means something.
`nutrition.energy_inconsistent` compares one ingredient's listed energy with
its own macros, against a tolerance that is a share rather than a flat number
of calories, and `load_foods` raises on failure so that no caller can load a
table without checking it. Fifteen per cent passes every reference figure in
the table and still catches an ingredient entered with the wrong fat column,
which is the error worth catching, because fat is 9 and everything else is 4.

Adding `nutrition.py` to the registry's module list then found two more
functions in it that nothing classified.

## The document asked for a measurement nobody can take, and an action the engine refuses

Both were found by reading the finished document rather than the code, which is
where most of the defects in this engine have come from.

**"Measure your deltoids and your upper chest with a tape, monthly, same spot
each time."** There is no such measurement. A tape reads the girth of a limb or
a torso circumference; it cannot read one head of a muscle or one part of a
chest. The renderer was looping over the size goals and printing the same
sentence for every one of them, so naming a region as a goal -- which the
engine had just been taught to allow -- produced an instruction that cannot be
followed. A number nobody can take is worse than no number, because the reader
either invents it or decides the plan was not written for him.
`physio.TAPE_SITES` now splits the targets, and the parts a tape cannot reach
get a monthly photograph in the same light and pose, which is the readout that
does exist for a region.

**"Under 0.2 kg a week across 3 weeks: remove 150 calories."** Three literals
inside an f-string in `render.py`, so the provenance registry never saw them
and the document printed them as though somebody had measured them. Worse, they
were absolute. The plan they were printed in aims at 0.15 kg a week, because
the energy availability floor is what limits it, so the trigger fired on the
plan doing exactly what it was designed to do -- and the 150 calories it then
asked the reader to remove took the intake to 1942 against a floor of 2058
printed two sections earlier in the same document. A reader following the
document would have built a plan the engine refuses.

The trigger is now read against the rate the plan is aiming at, half on one
side and twice on the other, rounded to a tenth of a kilogram because that is
what a scale and a seven-day average can tell apart. The step down is capped by
the intake floor, and under fifty calories of room the document says there is
nothing left to cut and the only lever is movement, which is the truth for this
plan.

The general lesson is the narrower one: a threshold must not live as a literal
inside `render.py`. The registry scans the modules that compute, not the module
that prints, so a number put there is outside every guarantee this repo makes
about its numbers.

## Step 0 was missing because it could not be written the obvious way

The published instructions never had a Step 0 saying where the engine is, so
anyone who installed the skill without this laptop had the instructions and no
engine. Writing one looked trivial, and the first attempt put the clone command
in, with the repository URL.

The privacy scan rejected it before it could be committed: the URL contains the
owner's username, and the rule is that only the README may carry it. That rule
is why the section could not simply be pasted in, and it is also a rule the
copy installed inside the assistant breaks, because that copy does carry the
clone command with the URL in it.

Step 0 now says what is true without naming anyone: the engine is in the same
repository as the instructions, so a reader holding this file is already in the
right place, and a reader who received the file on its own gets the URL from the
README or the skill listing. It also states that nothing in the skill ever
commits or pushes, because nothing does, no hook or CI exists, and the file had
never said so -- which left the question open for anyone reading it.

## The time estimate counts sets and not stations

A reader looked at the finished plan and asked whether eight exercises in one
session was practical. The engine had said nothing about it, and the engine was
wrong to say nothing.

`session_minutes` prices seconds per set, with a discount for sets run
alternately. It prices no stations. So a session of eight exercises and a
session of five come out at the same minutes whenever the set counts match, and
in a real gym they are not the same thing: every extra station is a walk, a
setup, a plate change and, where the gym is shared, a wait. None of that is
anywhere in the arithmetic. The plan in question held 25 sets across eight
exercises, estimated at 71.5 minutes against a 70 minute budget, and passed.

`coherence.MAX_EXERCISES_PER_SESSION` reports a session holding more than six.
Weak tier, no identifiable source, reports and never blocks: a person who wants
eight exercises is not being unsafe, and six is a practicality judgement rather
than a dose.

The fix to the plan it was found in is the fix the rule suggests. Two of the
eight exercises were a side plank and a suitcase carry, which are the same
movement pattern -- anti-lateral-flexion -- so one of them carries both set
counts and nothing is lost. A third moved to a day with room. Every weekly
tally came out identical and the longest session in the week dropped from 71.5
to 72.7 minutes on a different day, with the eight-exercise session down to six
and 65 minutes.

The general point is the one the volume lower bound made in a different place: a
model that prices one thing will be read as though it priced everything. The
set-time model was the only answer the engine had about whether a session fits,
so it was treated as the answer to a question it had never been asked.

## A floor measured in women set a man's deficit, and the fast trigger sat above the cap

Found by holding a finished plan against what its reader asked for, which was
fat loss first.

The energy availability floor was 30 kcal per kg of fat-free mass for everyone.
That figure comes from women. For one male profile it put the intake floor at
91 per cent of maintenance, so the plan could lose 0.15 kg a week. Over 24 weeks
that is about 3.5 kg, and the same document gave a waist at which to stop
dieting that needs roughly twice that. The plan could
not reach its own stopping point, and the loss-rate cap, the bound meant to
decide how fast, never got a say. The floor is now 30 for women and 25 for men,
the conservative top of what the male studies point to. It is still enforced and
still judged at the leaner end of the fat-free-mass band, and the 974-calorie
plan that made it a blocking bound is still refused.

The lower floor exposed a second defect. The scale trigger said to add calories
only past twice the planned rate. For a plan aiming at 0.4 kg a week that is 0.8,
above the 0.61 kg cap, so a reader losing 0.7 a week was told nothing. The fast
side is now never higher than the cap.
