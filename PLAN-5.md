# PLAN-5 — where the judgement lives

Written 30 November 2026, before any code changed. Supersedes nothing; PLAN-4
remains the record of the audit-fail work.

## Summary

The engine has no agents. It is 14 stdlib Python modules with no model calls, so
every number it enforces was written by hand and every judgement it appears to
make is a constant someone typed. The ask — let expertise decide rather than
fixed rules — cannot be met by removing the rules, because the rules are the
only expertise in the repository. It is met by sorting the rules into three
kinds and treating each kind differently.

| Kind | Count | What it should do |
|---|---|---|
| Measured fact or arithmetic | 9 | Block the hand-over. No override. |
| Population estimate applied to one person | 21 | Print the number, its source and its error bar, then flag. Only block when the whole error bar is on one side of the line. |
| Structural limit on what can be recommended at all | 7 | Widen the data, keep the closed-library refusal, make adding an entry a normal step. |

The single highest-value change is the smallest: `audit.py` exits 1 on any
violation at all, so a palatability complaint blocks the hand-over exactly as
hard as a food-safety breach. The seven-level severity ordering already exists
and is used only to sort the printed output.

## 1. What makes the decisions today

Searched every tracked file for `agent`, `persona`, `prompt`, `anthropic`,
`openai`, `llm`, `orchestrat`. Four hits, all historical:

- `severity.py:8` — "It lived in resolve.py alongside an agent-and-challenger
  loop that the engine never called. The loop is gone."
- `test_loop.py:4` — a docstring describing the removed loop.
- `test_physio.py:250`, `test_physio.py:362` — the word "personalisation" and a
  comment about a repository URL.

Every import in the repository: `argparse`, `copy`, `inspect`, `itertools`,
`json`, `os`, `re`, `subprocess`, `sys`, `unittest`, and `reportlab` for the
PDF. There is no network library of any kind.

So the division of labour is:

- **The Python** does arithmetic, detects contradictions, and refuses on a fixed
  list of conditions.
- **Claude, reading `SKILL.md`** does all of the judgement — intake, drafting
  the plan, choosing exercises, deciding what changes week to week.

That division is the thing to redesign. The engine should hold what is checkable
and say where every number came from. The judgement should sit with the reader
of `SKILL.md`, holding the evidence tier for each number rather than a bare
threshold.

## 2. Rules that should keep blocking

These are either measured, or they are arithmetic, or the consequence of being
wrong is not recoverable.

| Rule | Where | Why it stays hard |
|---|---|---|
| Under 18, pregnant, under 12 weeks postpartum, 65+ without clearance | `physio.py:108` | Not a judgement about a plan. |
| Food held past its limit for the temperature and storage | `physio.py:630`, `audit.py:155` | Measured microbiology, and the failure is illness. |
| A movement an injury in the map rules out | `physio.py:662`, `audit.py:118` | Each entry states the mechanism. |
| A named activity that aggravates a named injury | `physio.py:510` | Same. |
| A claim on the banned list | `myths.py:78`, `audit.py:278` | These are false, not uncertain. |
| An exercise, activity or food the library does not know | `coherence.py:114`, `physio.py:491` | Nothing downstream can price it. See section 4. |
| Equipment the gym does not have | `coherence.py:126` | The person cannot do it. |
| Printed rows that do not add to the stated total | `audit.py:181`, `audit.py:252` | A bug, not a preference. |
| Macros that do not sum to the calorie total | `audit.py:204` | A bug. |
| A required intake field that is missing | `physio.py:12` | A guessed field is a silent error. |

## 3. Rules that are estimates enforced as hard floors

Each row is a number applied to one person that was measured on a population.
None of them currently say so, and none of them carry an error bar into the
decision.

| Rule | Where | Value | Where the number came from |
|---|---|---|---|
| Energy-availability floor | `physio.py:450` | 30 kcal/kg fat-free mass | A threshold from sports-endocrinology work on athletes. Not stated in the code. |
| Fat-free mass | `physio.py:438` | RFM = 64 − 20 × height/waist | Docstring states ±5 percentage points against DXA. |
| Weekly loss cap | `physio.py:280` | 0.75% of bodyweight | No source in the code. |
| Weekly set ceiling | `physio.py:294` | 14 / 20 / 22 by training age, trimmed by age | Docstring: "the exact step sizes are a judgement", and the cap was "trimmed from 50". |
| Healthy body-fat range | `physio.py:656` | 10–20% men, 18–30% women | No source, no age term. |
| Protein floor and target | `physio.py:209` | 1.9 / 2.1 g/kg in deficit, 1.6 / 1.8 out, +0.2 from 60 | Docstring states the direction and the populations. No citation. |
| Protein dose per sitting | `physio.py:226` | 0.4 g/kg, 0.55 from 60 | Rule of thumb. |
| Distribution requirement | `physio.py:231` | 3 of 5+ sittings reach the dose | Judgement. |
| Fat floor | `physio.py:222` | 0.6 g/kg | No source. |
| Fibre target | `physio.py:240` | 14 g per 1000 kcal | US dietary reference intake, a population recommendation. |
| Fibre tolerance | `physio.py:244` | 1 g | Arbitrary. |
| Fluid | `physio.py:247` | 33 ml/kg, +500 at 30 °C, +500 training | Rule of thumb. |
| Deload interval | `physio.py:258` | 8 weeks, 6 from 40, 5 from 55 | Step sizes arbitrary. |
| Diet-break interval | `physio.py:271` | 12 weeks, 8 on short sleep, 10 from 45 | Step sizes arbitrary. |
| Waist stop | `physio.py:284` | 50% of height | A screening ratio, not a stopping rule. |
| Caffeine cutoff | `physio.py:288` | 10 h, 8 h above 7 h sleep | Half-life reasoning, no individual term. |
| Cooking fat | `physio.py:183` | 5 / 8 / 12 / 18 g | Estimated per category. |
| Seconds per set | `physio.py:417` | 165 / 200 / 240 by gym busyness, 480 s warm-up, 0.65 paired | Estimated. Gates session length at +5 minutes. |
| Near-maximal rep floor from 65 | `coherence.py:186` | top of range ≥ 6 reps | Proxy, because the engine never learns a working weight. |
| Aerobic floor | `physio.py:488` | 150 min/week | WHO and ACSM public-health minimum, enforced as a plan floor. |
| Swap tolerance | `coherence.py:326` | 15% | Arbitrary. |

### What this costs in practice

For the current profile — 175 cm, 94 cm waist, 81 kg, 5 sessions of 60 minutes,
measured maintenance 2354 kcal — the gym costs 304 kcal/day averaged over the
week and the RFM point estimate is 26.8%, giving 59.3 kg of fat-free mass.
Carrying the docstring's own ±5 points through to the decision:

| | Fat-free mass | Lowest intake the engine allows |
|---|---|---|
| Leaner than estimated (RFM 21.8%) | 63.4 kg | 2205 kcal |
| Point estimate (RFM 26.8%) | 59.3 kg | 2083 kcal |
| Fatter than estimated (RFM 31.8%) | 55.3 kg | 1962 kcal |

The band is 243 kcal wide. The current plan's weekly average sits inside it. So
whether the engine refuses a modest calorie cut is decided by an estimate's
noise, and the document reports the verdict as though it were a measurement.

## 4. Structural limits on what can be recommended

| Limit | Where | Effect |
|---|---|---|
| Exercise library holds 22 movements | `data/exercises-home-gym.json` | 3 calf movements, 1 biceps, 1 triceps, 1 hip extension. Anything else is a refusal. |
| Biceps, triceps, core and delts are exempt from the volume checks | `audit.py:14` | Neither the twice-a-week floor nor the set ceiling applies to them. An arm complaint cannot surface as a violation. |
| Food library holds 21 items | `data/foods-india-egg-dairy.json` | Same closed-library refusal. |
| Activity library holds 18 and **raises** rather than reports | `physio.py:491` | An unlisted activity stops the audit dead. |
| Four goal kinds only | `physio.py:314` | Technique, mobility and body-composition-by-region cannot be written as a goal. |
| `plan["week"]` has no week or block dimension | plan schema | Week 1 and week 24 print identically. Already in `DEFECTS.md`. |
| Progression is one fixed sentence | `blocks.py:68` | "Add weight whenever an exercise hits the top of its rep range on every set for two sessions in a row." The engine records no load, so nothing can check it. |

The closed libraries should stay closed. The comment at `physio.py:491` names
the failure they prevent — an engine that accepts any activity anyone names and
then has to price it. The fix is not to open them but to make adding an entry a
normal step in `SKILL.md`, and to widen them now where the gaps are real.

## 5. Execution order

Each step is independently shippable and leaves the test suite green.

1. **Wire the severity ordering to the exit code.** `refusal` and `safety` exit
   2 and block. `floor` and the arithmetic half of `energy` exit 1 and block.
   `coherence`, `distribution`, `palatability` and session-length print and exit
   0. Touches `audit.py`, `severity.py`, `SKILL.md`, `test_severity.py`.

2. **Add an evidence registry.** A new `evidence.py` keyed by rule id, each
   entry holding the tier, the source, the population it was measured on, and
   whether it is an estimate. Every rule in section 3 gets an entry. A rule with
   no entry fails a test, so the registry cannot fall behind.

3. **Carry the error bar into the decision.** For any rule whose inputs are
   estimates, evaluate it at both ends of the band. Both ends on the wrong side
   blocks; a straddle flags and prints both verdicts. First application is the
   energy-availability floor, where the band is 243 kcal wide.

4. **Print provenance in the document.** Every threshold in the hand-over states
   its number, its source and its population. This is the standing rule that
   whoever states a figure says where it came from, applied to the engine's own
   figures.

5. **Widen the libraries where the gaps are real.** Calf, biceps and triceps
   movements first. Remove biceps and triceps from `FREQ_EXEMPT`, or demote the
   exemption to a flag, so an arm complaint can surface.

6. **Weekly adherence before arithmetic.** A `checkins/private-<name>.json`
   appended weekly: weight, waist, and sessions completed against sessions
   planned. The engine computes and prints adherence over the trailing three
   weeks. The rule that a plan is not re-prescribed on an unfollowed week lives
   in `SKILL.md` as judgement, not as a gate. No daily logging.

7. **Give the plan a week dimension.** The largest change and the one with the
   most schema churn, so it goes last. Until it lands, the document keeps saying
   plainly that it holds one week.
