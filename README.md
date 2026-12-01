# 🏋️ Trainer

*A gym and diet plan that argues with itself before it reaches you.*

**Every number in this engine records where it came from, which population it was measured on, and whether that is firm enough to refuse your plan over.** It runs on your laptop, and it needs no account, no subscription, no internet connection and no AI model.

<p align="center">
  <img src="docs/real-plan-1.png" width="420" alt="Page one of a rendered plan: the training week, every exercise with sets and reps">
  <img src="docs/real-plan-2.png" width="420" alt="Page two: food with household quantities, supplements, the 24 week calendar, and what to measure">
</p>

<p align="center"><i>Pages one and two of the document <code>render.py</code> writes for <code>profiles/example-a.json</code>.</i></p>

```bash
python3 audit.py --profile profiles/example-a.json --plan plans/example-a.json
```

```
AUDIT -- Example A — 30, returning after a back injury

  TDEE 2767   weekly average intake 2253   loss 0.47 kg/wk (cap 0.6)
  training day    2283 kcal  176.4 g protein (2.20 g/kg)    81 F   216 C  33.7 fibre
  rest day        2178 kcal  175.1 g protein (2.19 g/kg)    80 F   189 C  30.7 fibre
  weekly sets: calves 20  back 16  chest 14  delts 13  glutes 12  biceps 11  core 8  quads 7  hamstrings 7  triceps 6

PASS  no violations
```

---

## 📄 What the document contains

The plan is one document of eighteen pages. Nine sections state what to do, and nine state why.

| Sections | Contents |
|---|---|
| What to do | Every exercise with sets and reps per training day. Every meal in household quantities: 2 roti, 1 katori dal, 250 ml milk. Supplements with dose and timing. All 24 weeks. What to measure and what to do when it moves. What counts outside the gym, and what to do on a day with no session. |
| Why | Every threshold applied, the number in force for you, its source and the population it was measured on. 19 claims with the answer and its confidence tier. What a plan cannot fix. |

There is no app, no streak and no notification.

---

## 📊 Key numbers

Every figure below was counted in this repository on 30 November 2026.

| Count | What it tells you |
|---|---|
| 38 thresholds with recorded provenance | Nothing is enforced without a source on file |
| 9 measured or official, 13 chosen in a supported range | How much rests on evidence |
| 16 rules of thumb, 13 with no identifiable source | How much does not, stated rather than hidden |
| 4 blocking and 4 advisory severity levels | Which problems stop a hand-over |
| 26 intake questions for a woman, 23 for a man | How much is asked before anything is built |
| 27 sections a plan must contain | One missing rejects the plan rather than shortening it |
| 12 phrases that may never be printed | What it cannot tell you, whatever you ask |
| 253 tests | What stops a fixed defect returning |

---

## 🎯 Every number names its own evidence

`evidence.py` is the registry holding one entry per threshold. Two of its fields decide whether a breach stops your plan.

- **Evidence decides whether a bound is enforced on its merits.** Its number has to be anchored in something, and the quantity it is compared against has to be measured rather than estimated.
- **Consequence decides whether it is enforced anyway.** Where being wrong costs you your health, a thin number still earns precaution, and the document says so rather than implying somebody measured it.

Evidence alone was not enough. Enforcing on it demoted the fat floor, the loss cap, the energy availability floor and the session bound, each defensibly, and together they passed a plan feeding 974 calories a day to a man training five times a week. [DEFECTS.md](DEFECTS.md) logs every defect found here, that one included.

The appendix prints each threshold like this:

```
- **Energy availability floor** -- enforced as a precaution, not because the number is firm.
    - In force for you: 30
    - Source: Loucks & Thuma 2003, J Clin Endocrinol Metab 88:297. Adopted as a
      quantitative cut-off by the ACSM female athlete triad position stand and the
      IOC RED-S consensus statements.
    - Measured on: 29 young, habitually sedentary, regularly menstruating women.
      Five-day exposures in the early follicular phase, at 10, 20, 30 or 45 kcal
      per kg of LEAN body mass against a fixed exercise cost. The measured outcome
      was luteinising hormone pulsatility.
```

---

## 🔍 How a plan gets checked

Four review layers run over every plan, and they disagree on purpose.

<details>
<summary><b>Medical refusals and excluded movements</b></summary>

| What it does | When |
|---|---|
| It refuses to write a plan at all | The reader is under 18, pregnant, under 12 weeks after giving birth, or 65 and over without medical clearance. |
| It removes movements | 9 injury patterns map to 18 distinct movements, each carrying the mechanism it would aggravate. |
| It refers the reader out | A plan cannot fix the thing, so it is passed on rather than planned around. |
| It flags an injury it does not recognise | Nothing was excluded for it, and silence would be worse. |

</details>

<details>
<summary><b>Nutrition floors and caps</b></summary>

| What it does | When |
|---|---|
| It holds a protein floor | The floor rises with age, and again in an energy deficit. |
| It caps protein in one sitting | More in a single meal stops helping past a point. |
| It holds fat, fibre and fluid minimums | Each prints its own provenance. |
| It caps the rate of weight loss | Losing faster costs muscle. |
| It checks what the food pattern misses | Four pattern checks run, vitamin D is always flagged, and a food fix precedes a supplement. |
| It checks carried food | What the reader packs has to be safe when they eat it, given their weather and storage. |

</details>

<details>
<summary><b>Volume, session length and equipment</b></summary>

| What it does | When |
|---|---|
| It holds a weekly set floor and ceiling | Both move with training age, and the ceiling covers every muscle. |
| It checks a muscle named as a goal | A goal naming a muscle the plan does not train is refused. |
| It predicts session length | Sets multiplied by how long a set takes in this gym, against the stated time. |
| It checks exercise order | Two heavy lifts back to back means the second is done tired. |
| It refuses an exercise the gym cannot do | A machine the reader lacks gets the exercise skipped instead. |
| It spaces rest weeks | Age and sleep set the interval, and a block may state its own reduced week. |

</details>

<details>
<summary><b>Whether the food is a meal someone would eat</b></summary>

| What it does | When |
|---|---|
| It asks whether a meal is a meal | Roti with nothing to eat it with is not breakfast, whatever the numbers say. |
| It asks whether anyone would eat it | Boiled eggs and plain salad does not survive 24 weeks. |
| It checks the foods go together | Correct macros from three unrelated cuisines is not dinner. |

</details>

### Severity order, and which problems block a hand-over

A problem lower down may never be fixed by causing one higher up. The first four levels block a hand-over, and the last four are printed for the reader to weigh.

```
BLOCKS   1  refusal        pregnant, or the gym has no leg press
         2  safety         the rice will not be safe by lunch
         3  floor          not enough protein, past the set ceiling, losing weight too fast
         4  energy         the printed rows do not add up to the stated total
ADVISES  5  flag           the bound is too thin to enforce, or the estimate cannot decide
         6  coherence      roti with nothing to eat it with
         7  distribution   all the protein in one sitting
         8  palatability   nobody eats this for 24 weeks
```

| Exit code | Meaning |
|---|---|
| 0 | Nothing blocking. Read anything printed, decide, hand over |
| 1 | At least one blocking line. Fix it and run again |
| 2 | A life stage this engine does not plan for. Refer out |

A refusal names the life stage and stops:

```bash
python3 audit.py --profile profiles/example-c-16.json --plan plans/example-a.json
```

```
REFUSED

  Under 18. Growth plates, wide variation in maturation and different volume tolerance. Refer to a coach who works with adolescents.
```

A blocked plan names each bound and how firm it is. This run gives one profile the wrong plan on purpose, and both files ship with the repository:

```bash
python3 audit.py --profile profiles/example-a.json --plan plans/example-d.json
```

```
BLOCKS   FLOOR         The plan has 3 training days but the profile says 5 a week. The volume checks read the plan; the calorie target reads the profile.
BLOCKS   FLOOR         training day: protein 124 g under the 152 g floor.
BLOCKS   FLOOR         rest day: protein 125 g under the 152 g floor.
BLOCKS   FLOOR         Energy availability is under the 25 floor at both ends of the estimate: 21.1 at 62.1 kg of fat-free mass and 23.7 at 55.4 kg (point estimate 22.3 at 58.8 kg). Raise calories or train less.
BLOCKS   FLOOR         Losing 1.19 kg/week on the weekly average exceeds the 0.6 kg cap. The cap is 0.75 per cent of bodyweight, the midpoint of a recommended 0.5 to 1.0 per cent range; the one trial behind it compared 0.7 against 1.4 with nothing in between.
BLOCKS   FLOOR         The floor day gives 124 g protein, under the 152 g floor. It is the day someone falls back on, so it is the last one that should miss.
ADVISES  FLAG          back at 9.0 sets is under the 10 set lower bound, which is where the dose starts to work.
ADVISES  FLAG          quads at 6.0 sets is under the 10 set lower bound, which is where the dose starts to work.
ADVISES  FLAG          glutes at 6.0 sets is under the 10 set lower bound, which is where the dose starts to work.
ADVISES  FLAG          chest at 6.0 sets is under the 10 set lower bound, which is where the dose starts to work.
ADVISES  FLAG          hamstrings at 4.5 sets is under the 10 set lower bound, which is where the dose starts to work.
ADVISES  FLAG          calves at 4.0 sets is under the 10 set lower bound, which is where the dose starts to work.
ADVISES  FLAG          calves is a priority with 4.0 sets/week, under the 12 floor.
ADVISES  FLAG          chest is a priority with 6.0 sets/week, under the 12 floor.
ADVISES  FLAG          glutes is a priority with 6.0 sets/week, under the 12 floor.
ADVISES  FLAG          plantarflexion/plantarflexion bent gets 4 sets a week and dorsiflexion gets none. One side of the joint is not being trained at all.

BLOCKED -- every REFUSAL, SAFETY, FLOOR and ENERGY line above has to be fixed before this plan is handed to anyone.
```

---

## 📈 One line a week, and what it buys

`checkin.py` is the module that reads the weekly record from `checkins/private-<name>.json`: the date, weight, waist, sessions done out of those planned, and the working weight on the lifts the plan watches. Nothing asks for a daily log.

- A weight that has not moved in a block trained four times out of fifteen is not evidence about the plan, and the audit says so with the figures.
- A tracked lift flat across three weeks that were trained is reported. The progression rule had no record to check against before this.
- A weight taken during a fever is excluded from the trend with its reason, while the week still counts in the adherence tally.

---

## 👥 The same code, two different people

| | Man, 30, 80 kg, gym 5 days | Woman, 52, 68 kg, gym 3 days |
|---|---|---|
| Calories a day | 2,695 | 1,795 |
| Protein floor and target in an energy deficit | 152 to 168 g | 129 to 143 g |
| Most protein worth eating in one sitting | 32 g | 27 g |
| Weekly sets per muscle | 10 to 22 | 6 to 14 |
| Rest week every | 8 weeks | 5 weeks |
| Diet break at week | 12 | 8 |
| Fastest loss allowed | 0.6 kg a week | 0.51 kg a week |
| Movements removed for injury | 7 | 3 |
| Seconds one set takes in their gym | 200 | 240 |

Every figure came out of the intake answers, 26 for a woman and 23 for a man. The three extra are pregnancy, weeks since birth and menstrual status, because two refusals cannot fire for someone nobody asked.

---

## 🚀 Use it through Claude

You open a terminal once, in the first step.

**Get the files.**

```bash
git clone https://github.com/rishabhrawat35/diet-workout-plan-as-if-you-were-an-athlete.git
```

Without git, use the green **Code** button above, choose **Download ZIP** and unzip it.

**Put the folder where Claude looks for skills.** The folder name has to match the name declared in `SKILL.md`, or it will not load.

```bash
mkdir -p ~/.claude/skills
mv diet-workout-plan-as-if-you-were-an-athlete \
   ~/.claude/skills/training-and-eating-plan
```

On Windows the folder is `C:\Users\<your name>\.claude\skills\training-and-eating-plan`.

**Check Claude can see it.** Open Claude, type `/`, and look for `training-and-eating-plan`. If it is absent, quit Claude completely and reopen it.

**Ask for a plan.** Try "build me a training and diet plan", or "review the plan I am following".

**Answer honestly rather than aspirationally.** If you will realistically train 4 days, say 4. Every answer changes a number.

**Read the document.** Claude drafts the plan, runs the audit, fixes what blocks, and runs it again until nothing does.

---

## 💻 Run it without Claude

Fifteen modules hold the rules, fourteen on the standard library alone; `topdf.py` needs reportlab. The only interpreter tested here is Python 3.10, and no module uses syntax newer than 3.8.

| Command | What it does |
|---|---|
| `python3 audit.py --profile P --plan L` | Runs every check against a profile and a plan |
| `python3 render.py --profile P --plan L --out D.md` | Writes the document |
| `python3 checkdoc.py --profile P --plan L --doc D.md` | Checks that document against the data it came from |
| `python3 topdf.py D.md D.pdf` | Turns the document into a PDF |
| `python3 -m unittest discover -p 'test_*.py'` | Runs the tests |

```bash
python3 render.py --profile profiles/example-a.json --plan plans/example-a.json \
                  --out example-a-plan.md
python3 checkdoc.py --profile profiles/example-a.json --plan plans/example-a.json \
                    --doc example-a-plan.md
```

```
written to example-a-plan.md
1. every food quantity appears: ok
2. supplements agree with the meals: ok
3. every repeated figure is present: ok
4. slot totals add to the day: ok
5. every printed multiplication comes out (36 checked): ok
6. no formula is set out that was not used: ok
7. the per-unit table matches the engine: ok
8. every food names a reference: ok
9. no violations: ok

CLEAN
```

`audit.py` checks the numbers and `checkdoc.py` checks what was printed from them, because most entries in `DEFECTS.md` were found by reading the document rather than the code.

Copy `profiles/example-a.json`, change the values to yours, and save it as `profiles/private-you.json`.

---

## 🐛 What it has caught

Each row is a real defect in a real plan, and each one is now a test.

| The mistake | Why it happened | What it would have cost |
|---|---|---|
| A plan at 974 calories a day printing `PASS` | Four bounds demoted for thin evidence, each defensibly | Starvation signed off by a checker |
| 1 teaspoon of oil counted in the sabji | A real kitchen uses about 3 | 210 calories a day, invisible. Six months of it is 4.9 kg of fat not lost |
| The per-sitting protein dose over 60 cut to 0.40 g/kg | A unit error was diagnosed where the figure was the right margin | An older reader handed their population's central estimate with no allowance |
| The rep floor for the over-65s demoted | The rule was read as testing the bottom of the range when it tests the top | A 72-year-old first-timer shipped with 3 to 5 rep leg press |
| 40 weekly sets of delts passing | The volume exemption for indirectly trained muscles was applied to the ceiling too | Nearly twice the ceiling, unremarked |
| "Glutes are a priority muscle", at 10 sets a week | The priority minimum is 12 | Six months of training glutes and wondering why nothing changed |
| "Diet break in week 12" | Training had its easy weeks at 11 and 18 | Eating more in the hardest week, dieting through the easiest |
| One calorie formula for everyone | It was the male version of Mifflin-St Jeor | Every woman told to eat 166 calories a day more than she needs |
| The severity ranking reaching nothing | Every violation exited 1, so the ordering only sorted the printout | A meal nobody would eat blocking a plan as hard as food held past its safe limit |

---

## 🧪 Tests

```bash
python3 -m unittest discover -p 'test_*.py'
```

```
Ran 253 tests in 0.615s

OK
```

| File | What it holds |
|---|---|
| `test_gate.py` | Runs `audit.py` on plans that breach each bound and asserts the exit code. It opens with the 974-calorie plan |
| `test_evidence.py` | Every threshold has provenance, no weak number blocks unless being wrong is harmful, and the document prints the value in force |
| `test_physio.py` | Physiology, intake, the privacy scan, and that adding a goal never removes a violation |
| `test_render.py` | Reads the rendered document and checks what it says |
| `test_coherence.py` | The supplements table against the meals, and swaps that move a macro |
| `test_checkin.py` | What a weekly history will and will not support |
| `test_ledger.py` | Every rule is narrated or explicitly excused |
| `test_severity.py` | The ordering, and what each level does to a hand-over |
| `test_nutrition.py` | Where each food's numbers come from |
| `test_contract.py` | Removing a required section rejects the plan |
| `test_loop.py` | Meal and session coherence, and an unknown exercise reported rather than crashing |

Most of these exist because something shipped broken first.

---

## 📁 Files

| File | What is in it |
|---|---|
| `physio.py` | Calories, protein, recovery, volume, injuries, hormones, energy availability, and the intake questions |
| `evidence.py` | Where every number came from, what it was measured on, and what it may do about a breach |
| `coherence.py` | Whether a meal is a meal and a session can be done |
| `checkin.py` | The weekly record, and what may be concluded from it |
| `blocks.py` | The 24 week calendar, and making the eating follow the training |
| `contract.py` | The 27 sections a finished plan must contain |
| `myths.py` | Answers to 19 claims, and 12 phrases that may never be printed |
| `severity.py` | How bad a problem is, and whether it blocks a hand-over |
| `nutrition.py` | Where a food's macros come from, and the refusal when it cannot say |
| `audit.py` | Runs every check |
| `render.py` | Writes the document |
| `checkdoc.py` | Checks the document against the data it came from |
| `ledger.py` | Every decision, its reason, and the rule that made it |
| `units.py` | Quantities into words, and the printed arithmetic |
| `topdf.py` | The document into a PDF |
| `SKILL.md` | What Claude follows to run all of it |
| `DEFECTS.md` | Every defect found in this engine, including the ones it wrongly claimed to have fixed |
| `MIGRATION.md` | How the engine reached this shape, and why it has no orchestrator |
| `data/` | Food, exercise, activity and ingredient lists. Swap these rather than the code |
| `profiles/` | One file per person: the intake answers every number is computed from |
| `plans/` | One file per person: the training week and the eating day |
| `checkins/` | One file per person: the weekly record, one row a week |

---

## ⚠️ Limits

- Body fat and fat-free mass come from a tape measure and carry 4.2 percentage points of error for men and 4.9 for women. Everything built on them prints both ends, and the energy availability bound is judged at the leaner end.
- The plan prescribes sets and reps, never a weight. From 65 no exercise may be prescribed with a rep range topping out below six, which is how an unsafe load is kept out instead. The weekly check-in is the only load record.
- Thirteen of the 38 thresholds have no identifiable source, and two of those are enforced anyway. Two more compare a sourced number against an estimate, and are enforced for the same reason.
- Medication and medical conditions are passed on as referrals rather than planned around. The engine has no rules for thyroid problems, insulin resistance or common drugs.
- Alcohol, eating out and social meals are absent, and food enjoyment is a guess until you replace it with your own rating.
- Variety is not checked. A check existed, assumed a seven-day rotation the plan does not model, and was deleted rather than left dead.

---

## ❓ Questions

**Is there an AI model inside it?**
No. Claude talks to you and drafts the plan; the engine is arithmetic and rules you can read in an afternoon.

**Where does my information go?**
Nowhere. Profile, plan and check-in files all begin with `private-` and are excluded from version control.

**Will it tell me what I want to hear?**
Twelve phrases are blocked outright. Ask whether carbs at night make you fat and it answers from `myths.py` with the confidence tier attached.

**Will it work with the food I eat?**
Foods, exercises and activities are separate list files. Adding a cuisine means writing a food list, not editing the programme.

**Why does the audit sometimes report a crossed bound and not enforce it?**
Because that bound is a rule of thumb, or compares against an estimate, and breaching it will not hurt you. Thresholds that could hurt you are enforced whatever their provenance.

---

## 📌 Status

Working, and in use by one person. Checked 1 December 2026: 299 tests passing, both shipped example pairs at exit 0, all three rendered documents clean.

**This is not medical advice.** Something that checks arithmetic is not a doctor, a dietitian or a coach. Where a number here disagrees with one your doctor gave you, listen to your doctor.

## 📜 License

MIT. See [LICENSE](LICENSE).
