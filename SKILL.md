---
name: training-and-eating-plan
description: Build a resistance training and eating plan for one person, and check it against that person before handing it over. Use when someone asks for a workout plan, a training programme, a diet or meal plan, help cutting, bulking or recomping, or wants an existing plan reviewed. Also use when someone asks why a plan they were given is or is not right for them.
---

# Training and eating plan

Build the plan, then let the engine try to break it.

The engine does arithmetic, catches contradictions, and refuses on a short list
of things that are not judgements. Everything that *is* a judgement is yours.
`evidence.py` records where every threshold came from, what population it was
measured on, and what being wrong about it would cost. Two axes, and both are
needed:

- **Evidence** decides whether a bound is enforced on its merits. The number has
  to be anchored in something, and the quantity it is compared against has to be
  measured rather than estimated.
- **Consequence** decides whether it is enforced anyway. Where being wrong costs
  someone their health and cannot be undone by editing the plan next week, a
  thin number still licenses precaution — and the document says so, rather than
  implying somebody measured it.

The first version of this rule was evidence alone. An adversarial review of it
built a plan feeding 974 calories a day to an 81 kg man training five times a
week, with 8 g of fat and energy availability of 13 against a floor of 30, which
the engine passed at exit 0 and printed PASS for. Every bound that would have
caught it had been demoted for thin provenance, and each demotion looked
defensible on its own. `DEFECTS.md` has the full account.

Read the flags. Do not hand over anything with a line the audit says is
blocking.

## Step 0 — find the engine

This file is instructions. The engine is the Python modules and data files that
live beside it in a repository, and nothing below works until you can run them.
This section was missing from the published copy of this file for its whole
life, so the instructions shipped without saying where the thing they instruct
actually is.

**When the person's computer is linked** and a `device_bash` tool is available,
the engine is already at `~/Documents/training/trainer`, and so are their own
`private-*.json` files. Work there. Every command below runs through
`device_bash`, and because the private profile, plan and check-in files are in
place, a returning person does not repeat intake.

**Otherwise**, the engine is in the same repository as this file, so a reader
who has this file has it: work from the directory this file is in. If the file
arrived on its own, the repository URL is in the README and on the skill's own
listing, and it is not repeated here, because the URL contains a person's
username and the privacy scan allows that in the README and nowhere else.

A fresh clone carries no `private-*.json`, because they are gitignored, so a
plan has to be built from intake. It also carries no `privacy-terms.txt`, so two
privacy tests skip with a message rather than passing silently.

Check it runs before building anything on it:

```bash
python3 -m unittest discover -p 'test_*.py'
python3 audit.py --profile profiles/example-a.json --plan plans/example-a.json
```

Expect 299 tests passing and exit 0. `audit.py`, `render.py` and `checkdoc.py`
need the standard library only; `topdf.py` needs reportlab. If either command
fails, say so rather than working around it.

Nothing in this file ever commits or pushes anything. There is no `git add`,
`git commit` or `git push` anywhere in the repository, no hook and no CI, and
the clone above is the only git command here. A person's profile, plan and
check-ins are gitignored and stay on their own machine.

## Step 1 — intake

Ask. Do not guess, and do not fill a gap with a sensible default. Twenty-six
fields are required, twenty-three of them for a man, and `audit.py` refuses to
run without them. The reason is that the first version of this engine assumed
an ambient temperature, assumed how much oil goes into home cooking, and
assumed what machines a gym had. Two of those were wrong in ways that mattered
— one of them by 210 calories a day.

Ask in seven groups, conversationally, and confirm what you heard back:

**The person.** Sex, age, weight in kg, height in cm, waist at the navel in cm,
typical hours of sleep, years of consistent training, and whether they have had
a long break or trained on and off (`detrained`). Do not infer the break from
the training years: someone with ten years behind them and six months off
answers ten.

**Health.** Any medical conditions and any medications. Put them in `injuries`
alongside the physical ones — anything the engine does not recognise comes back
as a referral to a clinician rather than being planned around, which is the
right outcome. From 65, medical clearance is required and the engine refuses
without it.

**For women.** Whether they are pregnant, how many weeks since giving birth if
recent, and their menstrual status: cycling, irregular, absent for three months
or more, on hormonal contraception, perimenopausal, or postmenopausal. Ask
plainly. Two refusals in this engine — pregnancy and under twelve weeks
postpartum — cannot fire for a woman nobody asked, and the status drives what
the hormone section says and whether the iron flag applies.

**Training.** Days a week they will actually train, minutes per session, how
busy the gym is (empty, shared, busy), what equipment it actually has, any
injuries with what aggravates them. Write pain nobody has examined as pain,
not as the condition it resembles: "knee pain on loaded knee flexion and
extension, intermittent, not examined" rather than anything ending in
"syndrome". The injury map has a `knee pain` key that holds the movements
loading it and still issues the referral, so the honest wording gets both the
precaution and the instruction to go and find out. Naming a diagnosis the
person does not have gets the exclusions and loses the referral.

**What they are training for.** Ask openly, not as a menu: what do they want out
of this? Then write down what they say as goals. There are four kinds the engine
has rules for.

| They say | Write |
|---|---|
| lose fat, lean down, drop the belly | `{"want": "fat_loss"}` |
| bigger arms, calves, chest, glutes | `{"want": "size", "of": "<muscle or region>"}` |
| a bigger squat, bench, deadlift, press | `{"want": "strength", "of": "<lift>"}` |
| run further, last longer, get fitter | `{"want": "endurance"}` |

A `size` goal may name a muscle the plan trains or a named region of one.
`physio.MUSCLE_REGIONS` holds the regions the engine knows: calves splits into
gastrocnemius and soleus, chest into upper chest and mid chest. Regions share
their muscle's weekly set budget, so two names belong in one bucket only when
they are the same muscle group working the same joint action. The tibialis
anterior was briefly a region of calves on the reasoning that nothing trains it
unless something names it; that reasoning was right and the placement was
wrong, because the budget is per muscle and the dorsiflexion sets came out of
the calf. It is its own muscle with its own bound, and what links it to the
calf is `BALANCE_PAIRS` at the pattern level. Write the region when that is
what they said. "I want bigger calves" and "the lower part of my calf never
grows" are different goals and the second one is checkable — a calf getting
twenty sets a week can be getting all twenty on the gastrocnemius, nothing on
the soleus and nothing in front of the shin, and a muscle-level tally cannot
see any of that. Ask which part before writing the muscle. A region named in
`MUSCLE_REGIONS` with no movement in `data/` that reaches it is accepted as a
goal and then sits at zero sets forever, so add the region and the movements
together.

More than one is normal and they do not need ranking. "Nothing in particular" is
a real answer: write `"goals": []` and the plan says plainly that nothing was
tightened for a goal. Do not invent a goal to fill the field. An `endurance`
goal is accepted and the document states that this engine plans resistance
training only and checked nothing for it — say that out loud rather than letting
them read it later.

**Eating.** Daytime temperature where food will be held, storage available
(none, insulated, insulated with a gel pack, fridge), hours between packing a
meal and eating it, which protein sources are allowed, how much fat goes into
their cooking (measured, light, typical home, heavy), how many times a day they
will actually eat.

**Life.** Job type, daily step count, and everything they do outside the gym
with how long and how often. For each one, ask whether they were already doing
it when their maintenance calories were measured. An activity inside the
measurement is written with `"already_measured": true` and costs nothing, and
one they are starting now is written without it and gets priced. Do not solve
this by leaving the activity out: the field also counts the weekly aerobic
minutes against the 150 minute public-health floor, so dropping a walk
somebody still takes every day fixes the double-count and reports their weekly
aerobic minutes as zero in the same edit.

If they answer "whatever you think" to one of these, ask again with concrete
options. A guessed field is a silent error that surfaces weeks later.

## Step 2 — write the profile

Save as `profiles/private-<name>.json`. The `private-` prefix is in
`.gitignore`, so personal data never enters version control. Copy
`profiles/example-a.json` for the field names.

## Step 3 — draft the plan

Save as `plans/private-<name>.json`, using `plans/example-a.json` as the shape.
It needs the training week, the eating day, rest-day changes, supplements,
warm-up, progression rule, proximity to failure, deload rule, bad-day rules and
a floor day. All of these are data, not prose you write in the handover — the
renderer reads them.

`week_overrides` is optional: a training week of its own per block kind
(`reintroduction`, `build`, `deload`), for when a reduced week should state its
sets rather than rely on a sentence telling the reader to halve them. Each
override is audited exactly like the full-volume week. A kind with no override
runs the full-volume week with its calendar instruction applied on top, which
is the default and is what the document says.

Every movement in `data/` carries a `how`: the range, tempo, depth limit or
position that a sets-and-reps table cannot state. The audit refuses a plan
containing a movement without one and the document prints a row for each. Write
it as what the reader does, not as why: "stop where the knees reach a right
angle", not "avoid deep knee flexion". It belongs to the movement rather than
to one person's plan, so a depth limit cannot be left behind when an exercise is
swapped out, and nothing in it restates a set or rep count.

A movement in `data/` may carry a `region`, naming which region of a muscle its
sets land on. It is a property of the movement, not of the plan, so a plan entry
never declares one: the audit reads it from the library, tallies region sets
separately from muscle sets, checks the region belongs to the muscle the entry
assigns, and refuses a mismatch. A region no movement in the plan reaches gets
zero, which is the finding.

Two naming conventions the renderer depends on. Name at least one eating slot
with the words "after training" or "pre-training", or the build fails with a
missing `peri_workout` section. Include a `day_rest` as well as a `day`, or the
rest day is audited as if it ate the training-day total.

Draft it roughly. Do not try to get the numbers right by hand; that is what
step 4 is for.

## Step 4 — audit and fix

```bash
python3 audit.py --profile profiles/private-<name>.json \
                 --plan plans/private-<name>.json
```

Three exit codes, and the middle one changed meaning:

| Exit | Means | What you do |
|---|---|---|
| 2 | A life stage this engine does not plan for | Say so and refer out. Do not work around it. |
| 1 | At least one blocking line | Fix every REFUSAL, SAFETY, FLOOR and ENERGY line, then re-run |
| 0 | Nothing blocking | Read any FLAG, COHERENCE, DISTRIBUTION or PALATABILITY line, decide, hand over |

Every line is printed with its group, so you can see at a glance which are
which. Exit 0 with advisory lines is a normal and common result: it means the
engine found something worth saying and does not consider itself entitled to
stop you over it. It is not permission to skip reading them.

Fix blocking violations **in the order printed**. They come out in precedence
order, and a lower-ranked problem may never be fixed by breaking a higher-ranked
one — do not solve a session-length problem by carrying food that will spoil, or
a palatability problem by removing a protein floor. Re-run after every change.
Expect three or four rounds; the first draft never passes.

Exit code 2 is under 18, pregnant, under 12 weeks postpartum, or 65 and over
without medical clearance. It is checked before any violation is collected,
because it is not a plan with a problem in it.

A FLAG line is the engine saying it cannot decide, or that the bound is too
thin to enforce and the breach is not dangerous. The commonest are a session
over its time budget, built from per-set times with no source behind them, a
muscle under the weekly volume lower bound, and a check-in history too thin to
conclude anything from.

The energy availability floor is the one to read most carefully even though it
blocks. It rests on a fat-free mass estimated from a waist measurement, which
carries four to five percentage points of error, so the intake floor it implies
moves by a couple of hundred calories across that band. The audit prints the
verdict at both ends and judges it at the leaner end, because the precautionary
end of a safety band is the harsh end. When only that end breaches, say so to
the reader and tell them a body-composition measurement would settle which end
applies.

The floor is 30 kcal per kg of fat-free mass for women and 25 for men. The 30
figure was measured in women; no male threshold has been established, and 25
is the conservative top of the range the male studies point to. Applying 30 to
a man left a deficit too small to reach the plan's own waist target.

## Step 5 — render and hand over

```bash
python3 render.py --profile profiles/private-<name>.json \
                  --plan plans/private-<name>.json \
                  --out <name>-plan.md
```

For a PDF to read away from a screen:

```
python3 topdf.py <name>-plan.md <name>-plan.pdf
```

The body is actionable only. All reasoning, evidence tiers, hormone notes and
standing answers go to the appendix. Do not move them up, and do not add
justification to the body — a test fails the build if the body contains
"because", "evidence" or "the reason".

## Step 4a — what actually happened

Before changing anything about a plan someone is already on, read
`checkins/private-<name>.json`. One row a week: date, weight, waist, sessions
done against sessions planned, and the working weight on the lifts the measure
table names. Nobody is asked to log daily, and nothing in the engine or the
document should ever ask them to.

Pass it with `--checkins`, or leave it and the audit looks for the file named
after the profile. An absent file is an empty history, not an error.

**Adherence before arithmetic.** If the trailing check-ins show the plan was not
followed, a weight that has not moved is not evidence about the plan's numbers,
and you may not change the calories or the volume on the strength of it. The
audit raises a flag saying so, with the figures. The decision is still yours —
eleven sessions out of fifteen is arguably enough to judge by — but make it
knowingly, and say which you are doing.

The same goes the other way. A tracked lift that has not moved across three
followed weeks is reported, and that is a real signal: either the progression
rule is not being applied or the top of the rep range is not being reached. Ask
which before changing the programme.

## Rules that hold regardless of what is asked

- **Nothing is regional except training.** No food, supplement or meal timing
  removes fat from one body part or grows one muscle. If asked for this, say
  plainly that it does not exist.
- **Weak evidence is never an instruction.** It goes in as a dated test with a
  measurement and a kill date, or it does not go in.
- **No claim on the banned list ships.** `myths.py` scans for them.
- **Say what the plan is buying.** Regaining lost muscle is much faster than
  building new. Name which one is on offer.
- **Some things a plan cannot fix.** `physio.py` returns referrals. Pass them on
  rather than planning around them.
- **A symptom is not a diagnosis, and neither is nothing.** Every key in the
  injury map named something a clinician had already identified, so a person
  reporting pain nobody had examined got no exclusions and a line saying
  nothing was excluded for it. `PRECAUTIONARY_INJURIES` names the keys that
  describe a symptom: they hold the movements that load it and they still
  refer out. Holding a few movements for a few weeks is recoverable and
  loading a joint that turns out to be damaged is not, which is the same
  reasoning as a `severe` bound.
- **A number has to say where it came from.** Any threshold you add to
  `physio.py`, `coherence.py`, `checkin.py` or `nutrition.py` needs an entry
  in `evidence.py` giving its tier, its source and the population it was
  measured on, or an entry in `NOT_A_THRESHOLD` saying why it is not one.
  `test_evidence` fails
  the build otherwise. Write "no identifiable source" when that is the truth —
  sixteen of the current forty-two say exactly that, and saying it is what
  keeps them from being enforced as though they were measured.
- **Never name a severity at a call site.** Ask `evidence.level_for` for it.
  The severity a bound raises is recorded in its entry, so the gate and the
  document read one source — they disagreed for four bounds when the audit
  named its own, including one where the provenance section told a female
  reader a floor was "reported, not enforced" while the audit blocked her.
- **Mark a bound `severe` when being wrong is not recoverable.** Under-eating,
  food held too long, loading an injured spine, near-maximal work for an older
  novice. A severe bound is enforced whatever its provenance, and `role` prints
  that it is a precaution. Everything else is enforced only when the evidence
  supports it.
- **A check whose two sides come from the same place proves nothing.** A
  day's macros were reconciled against its calorie total at 4, 9 and 4
  calories a gram, at a severity that blocked. Both sides were summed over the
  same foods by the same code, so the only thing that could make them differ
  was the Atwater factor each reference figure was computed with: it could not
  catch an authoring error, and it did block any day holding enough almonds,
  walnuts, peanuts, dates or tofu, where the obvious way to satisfy it was to
  remove the food. The check belongs to one ingredient at a time, where a
  disagreement means the table is wrong, and `nutrition.energy_inconsistent`
  raises at load so no caller can skip it.
- **A tally that is never read is not a check.** The weekly volume lower bound
  was computed and then discarded for the whole life of the file; a muscle
  getting seven sets a week passed silently. Eight checks have now shipped that
  could not fire. When you add a bound, add the test that puts a plan on the
  wrong side of it and asserts the line comes out.
- **Train both sides of a joint.** `physio.BALANCE_PAIRS` lists opposing
  movement patterns and the audit reports a gap wider than
  `physio.BALANCE_BAND` sets. It reports rather than blocks: the tier is weak
  and the right ratio for a person is not a number anyone has measured. It is
  still the line that says plantarflexion gets twenty sets a week and
  dorsiflexion gets none.
- **Volume is counted where the work lands.** A muscle tally and its region
  tallies are both checked, and the document prints both. Growing one part of a
  muscle is a different instruction from growing the muscle, and only the
  region tally can tell whether the plan is giving it anything.
- **A threshold may not live in `render.py`.** The registry scans the modules
  that compute, not the module that prints, so a number written as a literal
  inside an f-string is outside every guarantee this repo makes about its
  numbers. "Under 0.2 kg a week, remove 150 calories" sat there for the life of
  the file, unsourced, and was also wrong: it fired on a plan designed to lose
  0.15 kg a week and the 150 it removed took the intake under the floor the
  same document printed two sections earlier. Name it in a module the registry
  reads, and read it against the plan rather than against a constant.
- **Count stations, not only sets.** The time estimate prices seconds per set,
  with a discount for sets run alternately, and prices no stations at all, so a
  session of eight exercises and one of five come out at the same minutes when
  the sets match. In a gym they do not: every extra station is a walk, a setup,
  a plate change and, where the gym is shared, a wait.
  `coherence.MAX_EXERCISES_PER_SESSION` reports a session holding more than
  six. It reports and never blocks, because a person who wants eight is not
  being unsafe, and the usual fix is that two of the exercises were training
  the same movement pattern and one of them can carry both set counts.
- **Never ask for a measurement nobody can take.** A tape reads the girth of a
  limb or a torso circumference. It cannot read one head of a muscle or one
  part of a chest, and the document asked a reader to tape his deltoids and his
  upper chest monthly. `physio.TAPE_SITES` decides which targets get a tape;
  the rest get a monthly photograph in the same light and pose. A number nobody
  can take is worse than no number, because the reader either invents it or
  concludes the plan was not written for him.
- **A number must be readable back out of the code.** Add a `VALUE_OF` entry so
  the document prints the figure in force beside the prose about it, or list the
  threshold in `NO_SINGLE_VALUE` with the reason. Four constants were changed
  during a review, the whole suite stayed green, and the document went on
  printing the superseded figures as current.

## When someone asks about a claim

`myths.py` holds standing answers with confidence tiers for the claims that come
up most — night carbs, cortisol timing, soy and testosterone, spot reduction,
testosterone boosters, muscle confusion, training to failure, genetic dead ends.
Answer from there rather than improvising, and give the confidence tier with the
answer.

## Adapting it

Nothing in the code names a cuisine, a brand or a machine. To fit a different
region or gym, copy a file in `data/` and change the contents — foods carry
roles, cuisines, categories and palatability; exercises carry equipment, load
class and tolerability. Point `--foods` and `--exercises` at the new file.
