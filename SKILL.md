---
name: training-and-eating-plan
description: Build a resistance training and eating plan for one person, and check it against that person before handing it over. Use when someone asks for a workout plan, a training programme, a diet or meal plan, help cutting, bulking or recomping, or wants an existing plan reviewed. Also use when someone asks why a plan they were given is or is not right for them.
---

# Training and eating plan

Build the plan, then let the engine try to break it.

The engine does arithmetic, catches contradictions, and refuses on a short list
of things that are not judgements. Everything that *is* a judgement is yours.
That division is deliberate: a number with nothing behind it may be printed and
may not refuse someone's plan, so the audit now tells you which of its own
bounds it is prepared to enforce and which it is only reporting. `evidence.py`
records where every threshold came from and what population it was measured on,
and a bound whose number is a rule of thumb, or whose input this engine
estimates rather than measures, can only ever raise a flag.

Read the flags. Do not hand over anything with a line the audit says is
blocking.

## Step 1 — intake

Ask. Do not guess, and do not fill a gap with a sensible default. Twenty fields
are required and `audit.py` refuses to run without them. The reason is that the
first version of this engine assumed an ambient temperature, assumed how much
oil goes into home cooking, and assumed what machines a gym had. Two of those
were wrong in ways that mattered — one of them by 210 calories a day.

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
injuries with what aggravates them.

**What they are training for.** Ask openly, not as a menu: what do they want out
of this? Then write down what they say as goals. There are four kinds the engine
has rules for.

| They say | Write |
|---|---|
| lose fat, lean down, drop the belly | `{"want": "fat_loss"}` |
| bigger arms, calves, chest, glutes | `{"want": "size", "of": "<muscle>"}` |
| a bigger squat, bench, deadlift, press | `{"want": "strength", "of": "<lift>"}` |
| run further, last longer, get fitter | `{"want": "endurance"}` |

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

**Life.** Job type, daily step count.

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

A FLAG line is the engine saying it cannot decide. The commonest is the energy
availability floor, which rests on a fat-free mass estimated from a waist
measurement and carries four to five percentage points of error — wide enough
that the resulting intake floor moves by a couple of hundred calories across
it. The audit prints the verdict at both ends of that band. If both ends breach,
the breach survives the estimate and you should treat it as real. If they
straddle, the honest answer to the reader is that a body-composition
measurement would settle it and this engine cannot.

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
- **A number has to say where it came from.** Any threshold you add to
  `physio.py`, `coherence.py` or `checkin.py` needs an entry in `evidence.py`
  giving its tier, its source and the population it was measured on, or an
  entry in `NOT_A_THRESHOLD` saying why it is not one. `test_evidence` fails
  the build otherwise. Write "no identifiable source" when that is the truth —
  thirteen of the current thirty-four say exactly that, and saying it is what
  keeps them from being enforced as though they were measured.
- **Weak numbers report, they do not refuse.** Do not reach for a `floor`
  severity at a call site. Ask `audit.level_for` for the level and let the
  registry decide, so that re-sourcing a number downgrades the gate without
  anyone having to remember to edit the audit too.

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
