# 🏋️ Trainer

**A gym and diet plan that gets reviewed before it reaches you.**

Runs on your laptop. No account, no subscription, no internet needed.

<p align="center">
  <img src="docs/real-plan-1.png" width="420" alt="Page one: the training week, every exercise with sets and reps">
  <img src="docs/real-plan-2.png" width="420" alt="Page two: food with quantities, supplements, the 24 week calendar, and what to measure">
</p>

<p align="center"><i>👆 This is the whole thing. A real plan someone is following, name blacked out, nothing else changed.</i></p>

---

## 📄 What you get

**Pages 1 and 2 — what to do.** Print these two and put them on your desk.

- Every exercise, sets and reps, for each day of the week
- Every meal with real quantities: 2 roti, 1 katori dal, 250 ml milk
- Supplements, doses, and what time of day
- All 24 weeks, and what changes in each block
- What to measure, how often, and what to do when the number moves
- What you can do outside the gym, in your order, and what each adds
- What to do on a day with no gym session

**Pages 3 and 4 — why.** For when you want to check something.

- Where every number came from
- How strong the evidence is behind each rule
- 19 things you have heard about training and diet, and whether they are true
- What a plan cannot fix, and what to see a doctor about

There is nothing else. No app to open, no streak to maintain, no notifications.

---

## 🎯 It is built around you, not a template

Twenty-six things about you change the numbers. Three of them are asked only
of women:

| About you | What it changes |
|---|---|
| Sex | The calorie formula, healthy body fat range, rest between sets |
| Age | Protein floor, protein per meal, how often you need a rest week, tendon and balance advice |
| Weight and height | Everything downstream of calories |
| Waist measurement | Whether you should be dieting, and the point to stop |
| Hours of sleep | How often you need a rest week, when the diet break comes |
| Years of training | Sets per muscle per week, floor and ceiling |
| Days you can train | The split, and your daily calorie burn |
| Minutes per session | How many exercises actually fit |
| How busy your gym is | How long one set really takes |
| What machines you have | Which exercises are possible at all |
| Injuries | Which movements are removed, and why |
| What you are training for | Size, strength, fat loss or endurance — each changes a different rule |
| Whether you have had a long break | Whether the first four weeks are a ramp |
| What you can do outside the gym | Your calorie burn, and what the plan tells you to protect first |
| Pregnancy and weeks since birth | Whether a plan is written at all |
| Menstrual status | The hormone section, the iron flag, and when to refer you to a clinician |
| How many times a day you eat | How many sittings the plan is allowed to ask for |
| Your job | Your calorie burn |
| Daily step count | Your calorie burn |
| Temperature where you keep lunch | What you can safely carry |
| Fridge, cool bag, or nothing | Same |
| Hours before you eat it | Same |
| Which proteins you eat | What the meals are built from |
| How much oil your kitchen uses | Whether your calorie number is real |

### 👥 The same code, two different people

| | Man, 30, 80 kg, gym 5 days | Woman, 52, 68 kg, gym 3 days |
|---|---|---|
| Calories a day | 2,695 | 1,795 |
| Protein a day | 152 to 168 g | 129 to 143 g |
| Most protein worth eating in one meal | 32 g | 27 g |
| Sets per muscle per week | 10 to 22 | 6 to 14 |
| Rest week every | 8 weeks | 5 weeks |
| Week to stop dieting | 12 | 8 |
| Fastest safe weight loss | 0.6 kg a week | 0.51 kg a week |
| Exercises removed for injury | 7 | 3 |
| How long one set takes | 200 seconds | 240 seconds |

Same code. The hormone section, the referrals and the micronutrient flags branch on sex and life stage. Every calorie and set number comes out of the answers.

---

## 🤖 Get your own — 6 steps

You never open a terminal after step 1.

### Step 1 — get the files onto your computer

**If you have git:**

```bash
git clone https://github.com/rishabhrawat35/diet-workout-plan-as-if-you-were-an-athlete.git
```

**If you don't:** click the green **Code** button at the top of this page, choose **Download ZIP**, and unzip it.

### Step 2 — put it where Claude looks for skills

Claude reads skills from a folder called `.claude/skills` in your home directory. The dot at the front means your computer hides it by default.

**Mac or Linux, in Terminal:**

```bash
mkdir -p ~/.claude/skills
mv diet-workout-plan-as-if-you-were-an-athlete \
   ~/.claude/skills/training-and-eating-plan
```

**Mac, without Terminal:**
1. Open Finder
2. Press **Cmd + Shift + G**
3. Type `~/.claude/skills` and press Enter. If it says the folder does not exist, create a folder called `.claude` in your home folder, and a folder called `skills` inside that.
4. Drag the unzipped folder in
5. Rename it to `training-and-eating-plan` — this must match exactly, because it is
   the name declared inside `SKILL.md`, and a folder named anything else will not load

**Windows:** the folder is `C:\Users\<your name>\.claude\skills\training-and-eating-plan`

### Step 3 — check Claude can see it

Open Claude and type `/` — `training-and-eating-plan` should appear in the list. If it does not, close Claude completely and reopen it.

### Step 4 — ask for a plan

- "build me a training and diet plan"
- "make me a gym plan, I have 5 days and about an hour"
- "review the diet plan I'm currently following"

### Step 5 — answer the questions

Claude asks 26 things: your measurements, your gym, your injuries, what you can do outside the gym, what you eat, where you keep lunch, and any conditions or medications. Women are also asked about pregnancy and menstrual status, because two of the refusals cannot fire for someone nobody asked.

**Answer honestly rather than aspirationally.** If you will realistically train 4 days, say 4, not 6. Every answer changes the numbers, and "whatever you think" gets you the generic plan you were trying to avoid.

If you do not know one, say so. Claude will ask it a different way rather than guess.

### Step 6 — you get the document

Claude writes the plan, runs every check, fixes what fails, and re-runs until it passes. Then it hands you the finished thing.

**Your answers are saved to a file starting with `private-`, which is set to never upload anywhere.**

---

## 🤔 Why this exists

AI chats are good at writing plans that look right. They are not built to check them.

| AI chats tell you | What they cannot know |
|---|---|
| "Eat 2,200 calories a day" | They did not ask your height, your job, or how much you walk, so the number is a starting guess rather than yours. |
| "Here is your personalised plan" | Your name is on top. Underneath is the plan everyone gets. |
| "Breakfast: 2 roti, 3 boiled eggs, salad" | The calories and protein are right. But people don't eat roti with just boiled eggs — there is nothing to eat it with. Nothing told the model that, so it could not know. |
| "12 week programme" | There is no rest week in it. Recovery is not something a text model tracks across twelve weeks. |
| "6 exercises for your calves" | Four need machines your gym may not have. It never asked what is in your gym. |
| "This food helps burn belly fat" | No food does this. It repeated something common on the internet. |

None of this is carelessness. A chat has no way to test its own answer. **So you find out in month three.**

---

## 🔍 How it gets checked

Four review layers run over every plan before you see it. They look at different things and they disagree, which is the point.

<details>
<summary><b>🩺 What a doctor would stop</b></summary>

| | |
|---|---|
| Refuses to plan at all | Under 18 · pregnant · under 12 weeks after giving birth · over 65 without a doctor's clearance |
| Removes movements | 8 injury patterns mapped to 23 specific exercises, each with the reason it would aggravate |
| Sends you to a clinician | For things a diet genuinely cannot fix, instead of planning around them |
| Flags an injury it does not recognise | Rather than staying silent about it |

</details>

<details>
<summary><b>🥗 What a dietitian would insist on</b></summary>

| | |
|---|---|
| Protein | A floor that rises with age, and again when you are dieting |
| Protein per meal | There is a point past which more in one sitting stops helping |
| Fat, fibre, water | Minimums, not suggestions |
| Weight loss speed | Capped, because faster costs you muscle |
| Missing nutrients | 5 checks on what your food pattern does not supply, with a food fix before a supplement |
| Food safety | Whether what you carry will still be safe by the time you eat it, based on your weather and storage |

</details>

<details>
<summary><b>🏃 What a coach would notice</b></summary>

| | |
|---|---|
| Sets per muscle per week | A floor and a ceiling, both moving with your training experience |
| Priority muscles | Get a higher floor, or they were never really a priority |
| Session length | Sets multiplied by how long a set takes in *your* gym, against the time you have |
| Exercise order | Two heavy lifts back to back means the second one is done tired |
| Equipment | An exercise needing a machine you do not have is removed, not suggested |
| Rest weeks | Required, spaced by your age and sleep |

</details>

<details>
<summary><b>🙋 What you would say</b></summary>

| | |
|---|---|
| Is this a meal | Roti with nothing to eat it with is not breakfast, whatever the numbers say |
| Would you eat it | A day of boiled eggs and plain salad does not survive 24 weeks |
| Is it the same every day | Boredom ends more plans than physiology does |
| Do the foods go together | Correct macros from three unrelated cuisines is not dinner |

</details>

**Two rules over the top.** 12 phrases can never appear in a plan — "spot reduce", "boosts testosterone", "burns belly fat", "detox" and others. And 26 sections are required, so if the supplements or the warm-up go missing, the plan is rejected rather than delivered short.

### What that looks like

**⚠️ Problems found — they get fixed and re-checked, and you never see this**

<img src="docs/audit-fail.png" width="820" alt="The checker reporting fifteen violations in severity order">

**✅ Nothing wrong — the plan gets written**

<img src="docs/audit-pass.png" width="820" alt="The checker passing a plan with no violations">

**🛑 It should not be planning for you at all — it says so and stops**

<img src="docs/audit-refuse.png" width="820" alt="The checker refusing to plan for a 16 year old">

### The order it fixes things in

There are 7 severity levels. A problem lower down can never be fixed by causing one higher up.

```
1  Refuse             you are pregnant, or your gym has no leg press
2  Food safety        the chicken will spoil before lunch
3  Minimums           not enough protein, not enough sets, losing weight too fast
4  Time and maths     the session does not fit in an hour
5  Is it a meal       roti with nothing to eat it with
6  Spreading protein  all of it in one sitting
7  Do you like it     you will not eat this for 24 weeks
```

It will not fix "this is boring" by telling you to carry food that spoils.

---

## 🐛 What it has caught

Real numbers from real plans, and what each one would have done to you.

| The mistake | Why it happened | What it would have cost you |
|---|---|---|
| 1 teaspoon of oil counted in your sabji | A real kitchen uses about 3 | 210 extra calories a day, invisible. Six months of that is losing 5 kg instead of 9. |
| "Glutes are a priority muscle" | Given 10 sets a week; the minimum is 12 | Six months of training glutes and wondering why nothing changed. |
| "60 minute sessions" | Four of five actually needed 71 to 78 minutes | Late for work every day, or quietly skipping the last two exercises. |
| "Diet break in week 12" | Training had its easy weeks at 11 and 18 | Eating more during your hardest week, dieting through your easiest. |
| One calorie formula for everyone | It was the male version | Every woman told to eat 166 calories a day more than she needs. |
| "2 roti, 3 boiled eggs, salad" | Calories and protein both correct | You would have stopped in a week, and blamed yourself. |
| A ranking bug | "This food will spoil" scored as less serious than "this food is boring" | Being told to carry cooked chicken that sits at 30°C for eight hours. |

Every one is now a test. None of them can come back.

---

## ❓ Questions

**Is this another AI fitness app?**
No. There is no AI model inside it. It is arithmetic and a list of rules you can read yourself in an afternoon. Claude is only the part that talks to you.

**Is it safe?**
It refuses to write a plan for anyone under 18, pregnant, less than 12 weeks after giving birth, or over 65 without a doctor's clearance. It removes exercises your injuries rule out, and tells you when something needs a doctor rather than a plan.

**Will it just agree with me?**
It cannot. 12 phrases are blocked outright. If you ask it whether carbs at night make you fat, or whether soy affects testosterone, it gives you the answer and how confident that answer is.

**Do I need to know how to code?**
No, if you use it through Claude. Steps are above.

**Where does my information go?**
Nowhere. There is no internet access anywhere in the code. Your personal file never leaves your computer.

**Will it work with the food I eat?**
The code does not know what Indian food is, or Mexican, or anything else. Food and exercises are in separate list files you can swap. Adding a cuisine means writing a food list, not changing the programme.

**What if my gym only has dumbbells?**
Then it plans around dumbbells. Exercises needing machines you do not have are refused outright rather than suggested and ignored.

---

## 🙅 What it will never tell you

- That any food, supplement, or eating at a certain time removes fat from one part of your body. Nothing does this.
- That a food grows one specific muscle. Food does not work on one muscle.
- That a supplement raises your testosterone when your level is already normal. None of them do.

Where evidence is weak, it says so, and gives it to you as something to test for a set number of weeks with a way to tell whether it worked.

---

## 💻 Running it without Claude

Python 3.8 or newer. Nothing to install.

```bash
python3 audit.py  --profile profiles/example-a.json --plan plans/example-a.json
python3 render.py --profile profiles/example-a.json --plan plans/example-a.json \
                  --out example-a-plan.md
python3 topdf.py example-a-plan.md example-a-plan.pdf
python3 checkdoc.py --profile profiles/example-a.json --plan plans/example-a.json \
                    --doc example-a-plan.md
```

`audit.py` checks the numbers. `checkdoc.py` checks the document those numbers
were printed into: that every quantity the plan states appears, that the
supplements table agrees with the meals, that each slot total adds to its day,
that every multiplication the document prints comes out, and that the per-unit
figures printed match the ones the engine used. Most defects in `DEFECTS.md`
were found by reading the document, not the code, so the document gets its own
checker.

Copy `profiles/example-a.json`, change the values to yours, save it as `profiles/private-you.json`.

If you have a profile from before September 2026, it has `priorities`, `deficit`
and `enhanced` in it. Replace `priorities: ["calves"]` with
`goals: [{"want": "size", "of": "calves"}]`, and delete the other two: the
deficit is now worked out from your own plan, and `enhanced` was never read by
anything.

---
---

# 🛠️ For developers

## 🔗 Why training and diet are one programme

They change each other:

```
eat less → recover slower → need rest weeks sooner
         → calendar changes → what you eat that week changes
```

Built separately they contradict. An earlier version put the diet break in week 12 and training rest weeks at 11 and 18. Neither half could see the problem, because neither half could see the other.

## 📁 Files

| File | What is in it |
|---|---|
| `physio.py` | Calories, protein, recovery, volume, injuries, hormones, energy availability, the 26 required questions |
| `coherence.py` | Whether a meal is a meal and a session can be done |
| `blocks.py` | The 24 week calendar, and making eating follow training |
| `contract.py` | The 27 sections a plan must have |
| `myths.py` | Answers to 19 claims; 12 phrases that can never be printed |
| `severity.py` | How bad a problem is, and therefore which one gets fixed first |
| `nutrition.py` | Where every food's macro numbers come from, and the refusal if it cannot say |
| `audit.py` | Runs every check |
| `render.py` | Writes the document |
| `SKILL.md` | What Claude follows to run all of it |
| `ledger.py` | Every decision, why it was made, and which rule made it |
| `units.py` | Quantities into words, and the printed arithmetic |
| `checkdoc.py` | Checks the printed document against the data it came from |
| `topdf.py` | The markdown plan into a PDF |
| `data/ingredients.json` | Per 100 g reference macros, each naming its source, that recipe foods are computed from |
| `data/` | Food, exercise and activity lists. Swap these, not the code |

## ✅ Two kinds of check

Early versions only asked *is this number allowed*. None asked *is this section even here*. Wrong numbers were caught; missing sections were not. Supplements disappeared between two drafts. The warm-up was never written down.

`contract.py` fixes it: 27 required sections, each with a test that removes it and confirms the plan gets rejected.

## 🧪 Tests

```bash
python3 -m unittest discover -p 'test_*.py'   # 126 tests
```

Most exist because something was already broken when it shipped.

## ⚠️ What it does not handle

- Body fat and fat-free mass are estimated from a measuring tape, so they are rough. The energy-availability figure is built on that estimate and prints its own error alongside it.
- Strength is never known. The plan carries sets and reps, never a weight, so nothing can object to a weight that is too heavy. From 65 the rep range is capped instead, because a low-rep set is near-maximal whatever is on the bar.
- Alcohol, eating out, and social meals are not in it.
- Medication and medical conditions are asked for and passed on as referrals, not planned around. Thyroid problems, insulin resistance and several common drugs change everything here, and the engine has no rules for any of them — it says so and tells you to see a clinician rather than guessing.
- How much you like a food is a guess until you replace it with your own rating.
- Variety is not checked. A check existed but assumed a seven-day rotation, and the plan models two day types, so it flagged an identical breakfast on two training days as monotony. It was deleted rather than left dead. Rotating within dal and sabji is offered in the plan; nothing enforces it.

---

**This is not medical advice.** Something that checks arithmetic is not a doctor, a dietitian, or a coach. If a number here disagrees with one your doctor gave you, listen to your doctor.
