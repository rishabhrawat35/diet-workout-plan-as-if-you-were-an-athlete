"""
Where every number in this engine came from.

physio.py held thirty thresholds and recorded the provenance of two of them, in
comments: EA_FLOOR and AEROBIC_FLOOR_MIN. The rest were typed in from memory. A
reader could not tell the World Health Organization's 150 minutes from a step
size someone chose on the spot, and neither could the engine: both arrived at
the audit as a bare number and both came out as the same kind of violation.

This module is the answer to a standing rule -- whoever states a figure has to
say where it came from -- applied to the engine's own figures rather than only
to the ones it prints about food.

Two independent sourcing passes were run over the whole list and only their
agreements were kept. Where they disagreed on tier, the lower one is recorded.
That reconciliation found four substantive errors rather than merely absent
citations, each noted on the entry concerned.

## Fields

    tier        strong    a measured quantity, or an official body's own
                          quantitative recommendation.
                moderate  the direction is well supported; the exact number is
                          a judgement, an interpolation or a midpoint.
                weak      a rule of thumb with no identifiable measurement
                          behind it.
    source      author and year, or organisation and document. "No identifiable
                source" is a real and useful answer, and seven entries carry it.
    population  who the number was measured on. This is the field that matters,
                because every one of these is applied to one individual who is
                usually not in it.
    estimate    True when the quantity the threshold is compared against is
                estimated by this engine rather than measured. A sound number
                applied to an estimated input cannot tell a breach from its own
                error bar.
    label       what a reader should see. Not derivable from the key: an
                earlier version of this engine printed "epa_dha:" straight into
                a document, and the key names are for the code.
    harm        `severe` when being wrong costs someone their health and
                cannot be undone by editing the plan next week; `ordinary`
                otherwise. See `may_block` for why this field exists -- the
                short version is that an engine gated on evidence alone passed
                a 974-calorie plan for an 81 kg man.
    raises      the severity a breach is raised at, for bounds. Read by the
                audit AND by the document, so the two cannot disagree.
    sourced     False when there is no identifiable source. An explicit field,
                because deriving it from the wording of `source` made a
                published count depend on prose.
    note        only where something important would otherwise be lost.

## The value

Not a field here. It lives in physio.py, coherence.py and checkin.py, which stay
the single source of truth, and `live_value` below reads it back so render.py
can print the number in force beside its provenance.

That matters more than it sounds. The source and note fields restate about a
dozen live numbers in prose -- 0.6 g/kg, eight minutes, 0.65, six reps, 150
minutes -- and an adversarial review changed four of the live constants, found
the whole suite still green, and found the document still printing the old
figures as though they were current. The entry for the gym MET value was the
worst of it: a reader saw "Code 02052 ... is 5.0 METs" as the first line of a
threshold whose value is 3.5, with the correction buried two lines down.

`test_evidence` now compares each printed value against the module it came
from, so prose that drifts from the code fails the build.
"""

RULES = {

    # ---------------------------------------------------------------- energy

    "bmr": dict(
        sourced=True,
        harm="ordinary",
        label="Resting metabolic rate",
        tier="strong",
        source="Mifflin et al. 1990, Am J Clin Nutr 51:241. Predictive equation "
               "for resting energy expenditure.",
        population="498 healthy adults, 247 male and 251 female, aged 19 to 78, "
                   "both lean and obese, measured by indirect calorimetry.",
        estimate=True,
        note="Predicts a group mean. Individual error is routinely 10 per cent "
             "either way, which is why a measured maintenance figure "
             "overrides it wherever one exists.",
    ),

    "activity_factor": dict(
        sourced=False,
        harm="ordinary",
        label="Activity multiplier on resting rate",
        tier="weak",
        source="No identifiable source. The job and step terms are this "
               "engine's own; the 0.06 per training day term reproduces a "
               "standard activity-multiplier band of unclear origin.",
        population="None. Activity multiplier tables describe populations who "
                   "train a given number of times a week and bundle their "
                   "general daytime activity with it.",
        estimate=True,
        note="Its own docstring records that it credits roughly 737 calories a "
             "session for someone training five times a week against a real "
             "cost near 300, and that it was wrong by 17 per cent for a real "
             "person. Superseded wherever a measured maintenance figure "
             "exists.",
    ),

    "RESISTANCE_MET": dict(
        sourced=True,
        harm="ordinary",
        label="Energy cost of a gym session",
        tier="moderate",
        source="Compendium of Physical Activities, conditioning category. Code "
               "02052, weight training focused on squats and deadlifts at slow "
               "or explosive effort, is 5.0 METs.",
        population="Compendium values come from small indirect-calorimetry "
                   "studies in mostly young healthy adults; resistance-training "
                   "coverage is thin and several entries are estimated rather "
                   "than measured.",
        estimate=True,
        note="CORRECTED, AND THE REASON GIVEN FOR HALF OF IT WAS WRONG. 5.0 "
             "METs is the code for squats and deadlifts specifically; the code "
             "matching a mixed session of 8 to 15 repetitions, 02054, is 3.5. "
             "That part stands, and overstating it by 40 per cent made every "
             "plan look harsher on energy than it was. The second half of the "
             "change subtracted a resting term, and the commit justified that "
             "as removing a double count, on the grounds that the other "
             "activity pricing already subtracts one. That is not the reason: "
             "the gym cost never enters maintenance at all, so nothing was "
             "being counted twice. The real justification is the definition of "
             "energy availability, which is intake minus the cost of exercise "
             "ABOVE rest, divided by fat-free mass. Right answer, wrong "
             "argument, and the wrong argument would have licensed subtracting "
             "a resting term somewhere it is not double counted.",
    ),

    "EA_FLOOR": dict(
        sourced=True,
        harm="severe",
        raises="floor",
        label="Energy availability floor",
        tier="moderate",
        source="Loucks & Thuma 2003, J Clin Endocrinol Metab 88:297. Adopted as "
               "a quantitative cut-off by the ACSM female athlete triad "
               "position stand and the IOC RED-S consensus statements.",
        population="29 young, habitually sedentary, regularly menstruating "
                   "women with normal body composition. Five-day exposures in "
                   "the early follicular phase, at 10, 20, 30 or 45 kcal per kg "
                   "of LEAN body mass against a fixed exercise cost. The "
                   "measured outcome was luteinising hormone pulsatility.",
        estimate=True,
        note="30 for women; 25 for men, which is a judgement: no male threshold "
             "has been established, Koehler 2016 found four days at 15 kcal per "
             "kg of fat-free mass did not move testosterone in men, and the IOC "
             "REDs consensus (Mountjoy 2023) places any male threshold lower. "
             "No equivalent threshold has ever been established in men, and the "
             "original is per kg of lean body mass rather than fat-free mass. "
             "Williams 2015 reports a linear dose-response with no threshold at "
             "all. Both sourcing passes agreed this cannot carry a refusal for "
             "a male reader; one rated it strong on the strength of its "
             "adoption, the other moderate on the strength of its evidence, and "
             "the lower rating is recorded here.",
    ),

    "WAIST_HEIGHT_BANDS": dict(
        sourced=True,
        harm="ordinary",
        label="Waist-to-height boundaries for raised and high risk",
        tier="strong",
        source="NICE guideline NG246: under 0.5 healthy, 0.5 to 0.59 increased "
               "health risk, 0.6 and above high risk.",
        population="Adults of both sexes and all ethnicities with a body mass "
                   "index under 35, explicitly including people with high "
                   "muscle mass, and children from age 5.",
        estimate=False,
        note="Named as a constant so the registry can read the two boundaries "
             "back and the prose that restates them cannot drift. NICE does "
             "not recommend the ratio at a body mass index of 35 or above, "
             "which is the one limit worth carrying forward.",
    ),

    "RFM_PRECISION_POINTS": dict(
        sourced=True,
        harm="ordinary",
        label="Error bar on that fat-free mass estimate",
        tier="strong",
        source="Woolcott & Bergman 2018, validation set: interquartile "
               "precision against DXA of 4.2 percentage points of body fat for "
               "men and 4.9 for women.",
        population="The same NHANES validation set as the estimate it "
                   "qualifies: adults aged 20 to 69, three ethnic groups, "
                   "no South Asian population.",
        estimate=False,
        note="This is the error bar itself, so it is measured even though "
             "everything it qualifies is an estimate. Kept per sex because the "
             "paper reports it per sex.",
    ),

    "fat_free_mass_kg": dict(
        sourced=True,
        harm="ordinary",
        label="Fat-free mass, estimated from waist and height",
        tier="strong",
        source="Woolcott & Bergman 2018, Scientific Reports 8:10980. Relative "
               "fat mass: 64 minus 20 times height over waist, plus 12 for women.",
        population="Derived on NHANES 1999-2004, 12,581 adults aged 20 to 85; "
                   "validated on NHANES 2005-2006, 3,456 adults aged 20 to 69. "
                   "Mexican-American, European-American and African-American "
                   "only. The authors state other groups could not be reliably "
                   "estimated. No South Asian population in the derivation data.",
        estimate=True,
        note="There is no single headline error figure. Median bias against DXA "
             "is under one percentage point, but interquartile precision is 4.2 "
             "points for men and 4.9 for women, so an individual estimate is "
             "fairly described as plus or minus four to five points of body fat. "
             "That error bar is what the flag severity exists to carry.",
    ),

    # ---------------------------------------------------------------- macros

    "protein_target_g": dict(
        sourced=True,
        harm="severe",
        raises="floor",
        label="Protein floor and target per kg of bodyweight",
        tier="moderate",
        source="Maintenance figure from Morton et al. 2018, Br J Sports Med "
               "52:376, whose breakpoint is 1.62 g/kg/day. Deficit figures from "
               "Longland et al. 2016, Am J Clin Nutr 103:738, Pasiakos et al. "
               "2013 and Hector & Phillips 2018, Int J Sport Nutr Exerc Metab "
               "28:170.",
        population="Morton pooled 49 studies and 1,863 participants, "
                   "predominantly young men, trained and untrained, mostly at "
                   "or above energy balance; only 10 studies were in "
                   "resistance-trained people. Longland used 40 young "
                   "overweight men over four weeks.",
        estimate=False,
        note="Morton's breakpoint is not statistically significant: 1.62 g/kg "
             "with a confidence interval of 1.03 to 2.20. The specific bands "
             "here, 1.9 to 2.1 in a deficit and 1.6 to 1.8 out of one, are "
             "interpolations inside well-supported ranges; no source states "
             "either pair. Protein grams are counted from the food file rather "
             "than estimated, which is why this one may still block.",
    ),

    "dose_g": dict(
        sourced=True,
        harm="ordinary",
        raises="distribution",
        label="Protein in one sitting before the response saturates",
        tier="moderate",
        source="Schoenfeld & Aragon 2018, J Int Soc Sports Nutr 15:10, which "
               "recommends 0.4 g/kg per meal across a minimum of four meals. "
               "The older-adult figure is Moore et al. 2015, J Gerontol A.",
        population="Acute myofibrillar protein synthesis measurements in young "
                   "resistance-trained men given a single bolus of fast-digesting "
                   "protein, typically 8 to 30 per study. Moore compared men of "
                   "about 71 years with men of about 22.",
        estimate=False,
        note="CHANGED AND CHANGED BACK. Both sourcing passes read the "
             "older-adult 0.55 g/kg as a bodyweight-for-lean-mass mix-up, "
             "because Moore's plateau in older men is 0.40 g/kg of bodyweight "
             "and 0.60 g/kg of lean mass. It was set to 0.40 for everyone on "
             "that reading, and an adversarial review showed the reading does "
             "not hold up: 0.4 for a young adult is a measured 0.24 to 0.25 "
             "plus about two standard deviations of margin, so applying 0.40 "
             "to an older adult hands them their population's CENTRAL estimate "
             "with no margin at all, while the younger reader keeps the margin. "
             "Moore's older figure is 0.40 plus or minus 0.19, and 0.55 is "
             "about mean plus 0.8 standard deviations -- the same kind of "
             "allowance, not a unit error. It is 0.55 from 60 again, and the "
             "margin is now stated rather than inferred.",
    ),

    "distribution_ok": dict(
        sourced=True,
        harm="ordinary",
        raises="distribution",
        label="How many sittings must reach that dose",
        tier="moderate",
        source="Mamerow et al. 2014, J Nutr 144:876, and Areta et al. 2013, "
               "J Physiol 591:2319.",
        population="Mamerow used 8 healthy adults, 5 men and 3 women, aged 25 to "
                   "55, physically active but not trained. Areta used 24 young "
                   "resistance-trained men over a single 12-hour recovery period.",
        estimate=False,
        note="Both are short acute tracer studies in very small samples, and "
             "longer-term training trials have not shown distribution to change "
             "lean mass. Counter-evidence exists: Arnal 1999 found a "
             "single-meal pattern preserved fat-free mass better in elderly "
             "women. The requirement of three occasions is one below the "
             "published recommendation of four, so it is deliberately the more "
             "permissive of the two.",
    ),

    "fat_floor_g": dict(
        sourced=False,
        harm="severe",
        raises="floor",
        label="Dietary fat floor per kg of bodyweight",
        tier="weak",
        source="No identifiable source for 0.6 g/kg. Published guidance is "
               "expressed as a share of energy instead: 20 to 35 per cent of "
               "energy in the Institute of Medicine's acceptable range, and 15 "
               "to 20 per cent at the low end for contest preparation in Helms "
               "et al. 2014.",
        population="None. No population has had a gram-per-kilogram fat floor "
                   "measured on it, because the recommendations are not "
                   "expressed that way.",
        estimate=False,
        note="For an 80 kg person 0.6 g/kg lands at about 19 per cent of a 2,300 "
             "calorie diet, inside the published range -- but that is "
             "arithmetic coincidence, not provenance. The real constraints in "
             "the literature are essential fatty acid adequacy and, in women, "
             "very low fat alongside low energy availability.",
    ),

    "fibre_target_g": dict(
        sourced=True,
        harm="ordinary",
        raises="floor",
        label="Fibre target per 1,000 calories",
        tier="strong",
        source="Institute of Medicine 2002, Dietary Reference Intakes for "
               "Energy, Carbohydrate, Fiber, Fat, Fatty Acids, Cholesterol, "
               "Protein and Amino Acids. The adequate intake for total fibre is "
               "14 g per 1,000 kcal.",
        population="US and Canadian general-population adults. Derived from "
                   "prospective observational cohorts relating fibre intake "
                   "measured by food frequency questionnaire to coronary heart "
                   "disease, including the NHANES I follow-up and the Health "
                   "Professionals cohort. Not from controlled fibre trials.",
        estimate=False,
        note="An official quantitative recommendation, which is why it rates "
             "strong, but 14 g is a pooled-cohort inflection rather than an "
             "individual requirement. The IOM applied the same ratio to "
             "children and older adults while acknowledging little data there.",
    ),

    "FIBRE_TOLERANCE_G": dict(
        sourced=False,
        harm="ordinary",
        label="Rounding allowance on the fibre target",
        tier="weak",
        source="No identifiable source. This engine's own rounding allowance.",
        population="None.",
        estimate=False,
        note="One gram of slack on a target whose own basis is epidemiological. "
             "Harmless, and it exists so a rounding difference does not read as "
             "a violation.",
    ),

    "fluid_ml": dict(
        sourced=False,
        harm="severe",
        label="Daily fluid, and the additions for heat and training",
        tier="weak",
        source="No identifiable source for 33 ml/kg; it is the midpoint of a 30 "
               "to 35 ml/kg convention used in clinical and geriatric nutrition "
               "practice. Official figures are absolute instead: the Institute "
               "of Medicine 2004 gives 3.7 litres a day of total water for men "
               "and 2.7 for women, EFSA 2010 gives 2.5 and 2.0. Neither 500 ml "
               "increment has an identifiable source.",
        population="The official intakes are median observed intakes of "
                   "apparently healthy, non-heat-exposed adults, so they "
                   "describe what people drink rather than what they need. The "
                   "30 to 35 ml/kg convention comes from hospitalised and older "
                   "patients.",
        estimate=True,
        note="The ACSM fluid replacement position stand prescribes replacement "
             "against individually measured sweat rate, which ranges from about "
             "0.5 to 2.0 litres an hour. A flat 500 ml for training is far too "
             "little for the top of that range and unnecessary at the bottom, "
             "so the two increments are the weakest part of this threshold.",
    ),

    "COOKING_FAT_G": dict(
        sourced=False,
        harm="ordinary",
        label="Added cooking fat landing in one serving",
        tier="weak",
        source="No identifiable source. No dietary survey, food composition "
               "table or recipe database publishes per-serving added-fat tiers "
               "for Indian home cooking. The nearest official quantity is the "
               "ICMR-NIN Dietary Guidelines for Indians 2024, which gives daily "
               "visible fat targets of 25 to 30 g for adults and does not "
               "decompose them per serving.",
        population="None.",
        estimate=True,
        note="Plausible as buckets for someone to self-report against, and "
             "back-calculable from the daily targets, but nothing measured sits "
             "behind the four values. Its own docstring records that the first "
             "version used the measured figure for a kitchen where nobody "
             "measures and ran 210 calories a day light as a result, which is "
             "the strongest argument for asking rather than assuming.",
    ),

    # ---------------------------------------------------------------- rates and recovery

    # The measure table's bodyweight trigger. One entry, because the four
    # constants are one rule: how far off the planned rate is far enough to act
    # on, and by how much.
    "MAX_EXERCISES_PER_SESSION": dict(
        sourced=False,
        harm="mild",
        raises="coherence",
        label="Most exercises one session should hold",
        tier="weak",
        source="no identifiable source. It is a practicality judgement, not a "
               "dose: six is where a session stops being one circuit of a gym "
               "and starts being a tour of it.",
        population="none. Nothing was measured.",
        estimate=True,
        note="It exists because the time estimate prices sets and not "
             "stations. Seconds per set, discounted for sets run alternately, "
             "gives a session of eight exercises and a session of five the "
             "same minutes when the sets match, and in a real gym they are not "
             "the same: every extra station is a walk, a setup, a plate change "
             "and, in a shared gym, a wait. A plan with eight exercises inside "
             "seventy minutes passed the audit with nothing said. Reports "
             "rather than blocks, because a person who wants eight is not "
             "being unsafe.",
    ),

    "rate_band_kg": dict(
        sourced=False,
        harm="mild",
        raises="flag",
        label="How far off the planned rate of weight change is worth acting on",
        tier="weak",
        source="no identifiable source. Half the planned rate and twice the "
               "planned rate are round numbers either side of it, chosen so "
               "that a trigger read against a plan aiming at 0.15 kg a week is "
               "not the same trigger as one aiming at 0.6.",
        population="none. Nothing was measured.",
        estimate=True,
        note="The version this replaced was absolute: under 0.2 kg a week, "
             "remove 150 calories. That fires immediately on any plan designed "
             "to lose less than 0.2 kg a week, which includes every plan where "
             "the energy availability floor is doing the limiting, and the 150 "
             "it removed took the intake below the floor the same document "
             "printed two sections earlier. A reader following the document "
             "would have built a plan the engine refuses. The band is rounded "
             "to a tenth of a kilogram because that is what a scale and a "
             "seven-day average can tell apart.",
    ),

    "rate_step_down_kcal": dict(
        sourced=False,
        harm="severe",
        raises="floor",
        label="How much intake may come down when the rate is slow",
        tier="weak",
        source="no identifiable source for the 150 calorie step. The limit on "
               "it is not a judgement: it is the lowest intake this engine "
               "allows, read at the same end of the fat-free-mass band the "
               "audit reads it at.",
        population="none for the step size. The floor it respects is Loucks "
                   "and Thuma, as recorded for the energy availability floor.",
        estimate=True,
        note="Marked severe not because 150 calories is dangerous but because "
             "the thing it must not cross is. Below 50 calories of room there "
             "is no instruction worth printing and the document says to add "
             "movement instead, which is the only lever left once intake is at "
             "its floor.",
    ),

    "max_weekly_loss_kg": dict(
        sourced=True,
        harm="severe",
        raises="floor",
        label="Fastest weight loss allowed per week",
        tier="moderate",
        source="Garthe et al. 2011, Int J Sport Nutr Exerc Metab 21:97, which "
               "compared 0.7 per cent a week against 1.4 per cent. The "
               "recommended range of 0.5 to 1.0 per cent a week is from Helms, "
               "Aragon & Fitschen 2014, J Int Soc Sports Nutr 11:20.",
        population="Garthe used about 24 elite Norwegian athletes of both sexes, "
                   "mean age roughly 22, already lean, in weight-class and "
                   "aesthetic sports, all resistance training through the diet. "
                   "Helms is a narrative review whose evidence base is almost "
                   "entirely young male bodybuilders.",
        estimate=True,
        note="No source states 0.75 per cent. It is the midpoint of the Helms "
             "range, and the one trial behind it tested 0.7 against 1.4 with "
             "nothing in between, so there is no measured breakpoint anywhere "
             "near it. The predicted loss it is compared against also depends on "
             "maintenance calories and on 7,700 kcal per kilogram, both estimates.",
    ),

    "deload_every_weeks": dict(
        sourced=True,
        harm="ordinary",
        label="How often an easy training week falls",
        tier="weak",
        source="Bell et al., A Practical Approach to Deloading, Strength and "
               "Conditioning Journal, recommends every 4 to 8 weeks while "
               "stating there is a clear absence of high-quality experimental "
               "research on the objective benefits of deloading. Its companion "
               "survey of 246 competitive strength and physique athletes who "
               "deload reports a practised interval of 5.6 plus or minus 2.3 "
               "weeks. The age steps at 40 and 55 and the sleep trigger at 6.5 "
               "hours have no identifiable source.",
        population="Self-selected survey respondents and coach interviews, "
                   "predominantly young male competitive lifters. No outcome "
                   "measurement, no age stratification, no sleep data.",
        estimate=False,
        note="Eight weeks sits at the top of the only published range and above "
             "what the surveyed athletes actually do. The three modifiers are "
             "this engine's invention. Advisory, printed in the calendar, and it "
             "gates nothing.",
    ),

    "diet_break_due_weeks": dict(
        sourced=True,
        harm="ordinary",
        label="How often a diet break falls",
        tier="weak",
        source="The concept is supported by Byrne et al. 2018, Int J Obes 42:129 "
               "(MATADOR) and Peos et al. 2021, J Clin Med 10:1114 (ICECAP). "
               "Neither tested a 12-week interval, and the 8-week short-sleep "
               "variant has no identifiable source.",
        population="MATADOR randomised 51 sedentary men with obesity, aged 25 to "
                   "54, and used two weeks of restriction alternating with two "
                   "weeks of energy balance throughout -- a schedule roughly six "
                   "times more frequent than 12 weeks. ICECAP used "
                   "resistance-trained men and women with two-week breaks inside "
                   "a 12-week diet.",
        estimate=False,
        note="The population behind the strongest diet-break evidence is "
             "sedentary men with obesity, which is close to the opposite of a "
             "resistance-training reader. Benefit of breaks: supported. This "
             "interval: a judgement.",
    ),

    "caffeine_cutoff_h_before_bed": dict(
        sourced=True,
        harm="ordinary",
        label="Caffeine cutoff before bed",
        tier="moderate",
        source="Gardiner et al. 2023, Sleep Medicine Reviews 69:101764. The "
               "meta-regression gives at least 8.8 hours before bed for a 107 mg "
               "coffee and at least 13.2 hours for a 217.5 mg pre-workout serve.",
        population="24 studies, healthy adults aged 18 to 65, both sexes, mainly "
                   "low to moderate habitual caffeine users. The authors warn it "
                   "may not generalise to adolescents, adults over 65, "
                   "caffeine-naive people or heavy habitual users.",
        estimate=True,
        note="The 8 to 10 hour band brackets the measured figure for a "
             "coffee-sized dose and is far too short for a pre-workout dose, "
             "where the same model gives over 13 hours. A dose-dependent cutoff "
             "would be more faithful to the source, and this engine does not ask "
             "what dose the reader takes.",
    ),

    # ---------------------------------------------------------------- volume and sessions

    "volume_bounds": dict(
        sourced=True,
        harm="severe",
        raises="floor",
        label="Weekly sets per muscle, the ceiling",
        tier="moderate",
        source="Lower end from Schoenfeld, Ogborn & Krieger 2017, J Sports Sci "
               "35:1073. Upper band from Baz-Valle et al. 2022, J Hum Kinet "
               "81:199, which concludes 12 to 20 weekly sets per muscle group. "
               "No identifiable source for stratifying the ceiling by training "
               "age.",
        population="Baz-Valle pooled 7 studies and 241 participants, men only, "
                   "aged 18 to 35, each with at least about a year of training. "
                   "Schoenfeld's meta-analysis pooled mostly young men, trained "
                   "and untrained.",
        estimate=False,
        note="Two findings this engine had wrong. First, the best current "
             "meta-regression (Pelland et al. 2024, 67 studies, 2,058 "
             "participants) finds hypertrophy still rising with volume and "
             "identifies no ceiling, so a hard cap is a judgement about "
             "recoverable workload, not a measured limit. Second, the age trim "
             "is unsupported and possibly backwards: the scoping review of "
             "recovery from resistance exercise in older adults declines to "
             "conclude that age slows recovery, and four of five studies found "
             "SMALLER damage markers in older men than younger. Both sourcing "
             "passes reached this independently. The trim is kept as a "
             "conservative default and labelled, not presented as evidence.",
    ),

    "volume_lower_bound": dict(
        sourced=True,
        harm="ordinary",
        raises="flag",
        label="Weekly sets per muscle below which the dose is too small to work",
        tier="moderate",
        source="Schoenfeld, Ogborn & Krieger 2017, J Sports Sci 35:1073, whose "
               "dose-response meta-analysis finds hypertrophy rising across "
               "under 5, 5 to 9, and 10 or more weekly sets.",
        population="Pooled trials in mostly young men, trained and untrained.",
        estimate=False,
        note="The same function returns this and the ceiling, and they are "
             "separate entries because they are separate claims with separate "
             "consequences. Exceeding the ceiling risks an overuse injury, so "
             "that one blocks. Falling under the floor makes a plan less "
             "effective and harms nobody, so this one reports. For three "
             "months it did neither: the audit unpacked the lower bound and "
             "then never referred to it again, so a muscle at 7 sets against a "
             "floor of 10 passed in silence while the appendix printed the "
             "floor to the reader.",
    ),

    "BALANCE_BAND": dict(
        sourced=False,
        harm="ordinary",
        raises="flag",
        label="How far two opposing movement patterns may diverge",
        tier="weak",
        source="No identifiable source. No study gives a ratio between opposing "
               "patterns, and the conventional figures quoted in coaching are "
               "not traceable to one.",
        population="None.",
        estimate=False,
        note="Added because a reader said that building a calf is not only "
             "about the calf and that everything has to move in sync. The "
             "strong form of that, that a muscle will not grow unless its "
             "antagonist is trained, has no support and nothing here asserts "
             "it. What is defensible is that a joint trained on one side only "
             "is worth a sentence, and that ankle dorsiflexion range limits "
             "how deep the plantarflexors can be loaded, which is mechanism "
             "rather than trial evidence. So the band is deliberately wide "
             "enough to catch one side being ignored and nothing finer, and it "
             "reports.",
    ),

    "priority_min_sets": dict(
        sourced=False,
        harm="ordinary",
        raises="floor",
        label="Extra weekly sets for a muscle named as a goal",
        tier="weak",
        source="No identifiable source. It is the lower volume bound plus two.",
        population="None.",
        estimate=False,
        note="A reasonable way to say a muscle someone named as a goal should "
             "get more than the general minimum, but the two is arbitrary.",
    ),

    "SEC_PER_SET": dict(
        sourced=False,
        harm="ordinary",
        raises="energy",
        label="Seconds a working set takes, including rest",
        tier="weak",
        source="No identifiable source for any of the three values. "
               "Occupancy-adjusted per-set times do not exist in the "
               "literature. The nearest published quantities are inter-set rest "
               "recommendations of roughly one to three minutes.",
        population="None.",
        estimate=True,
        note="Internally coherent engineering estimates for predicting session "
             "length, which is a legitimate use. They are not measurements, and "
             "the busy-shared-empty gradient is assumption, so a session-length "
             "breach may only flag.",
    ),

    "WARMUP_SEC": dict(
        sourced=False,
        harm="ordinary",
        label="Warm-up time built into every session",
        tier="weak",
        source="No identifiable source for eight minutes.",
        population="None.",
        estimate=True,
    ),

    "PAIRED_FACTOR": dict(
        sourced=True,
        harm="ordinary",
        label="Time saved by alternating two exercises",
        tier="moderate",
        source="Weakley et al. 2024, systematic review and meta-analysis of "
               "superset against traditional resistance training, which reports "
               "a time reduction of about 37 per cent, equivalent to 0.63 of "
               "straight-set duration.",
        population="19 studies, 313 participants: 232 male, 66 female, 15 "
                   "unreported. Mostly young adults with study means in the "
                   "early to mid twenties. Fifteen studies required at least "
                   "about six months of training experience.",
        estimate=True,
        note="0.65 is well aimed but thinly measured: the efficiency estimate "
             "rests on two studies with high heterogeneity, and the 37 per cent "
             "figure is a discussion statement rather than a pooled estimate. "
             "The real saving depends on how the pair is configured.",
    ),

    "MIN_TOP_REPS_65": dict(
        sourced=False,
        harm="severe",
        raises="refusal",
        label="Lowest top-of-range reps allowed from age 65",
        tier="weak",
        source="No identifiable source for the six-rep floor or the age-65 "
               "boundary. The governing guidance points the other way: Fragala "
               "et al. 2019, J Strength Cond Res 33:2019, the NSCA position "
               "statement on resistance training for older adults, recommends 6 "
               "to 12 repetitions for strength and progression to 70 to 85 per "
               "cent of one-repetition maximum in healthy older adults. The "
               "ACSM position stand on older adults permits the same loading.",
        population="Both statements address generally healthy community-dwelling "
                   "adults aged 65 and over, of both sexes, mostly untrained at "
                   "baseline. Heavy-loading trials have been run safely in this "
                   "group.",
        estimate=False,
        note="DEMOTED, THEN RESTORED, because the demotion rested on a "
             "misreading of the rule's own code. It was demoted on the grounds "
             "that the NSCA strength range starts at exactly six repetitions, "
             "so a rule asking for at least six was stricter than its own "
             "guideline. That would be true if the rule tested the BOTTOM of "
             "the prescribed range. It tests the top: a range of 6 to 12 gives "
             "a top of 12 and never fires, and the rule only ever fired on a "
             "prescription sitting entirely at or below five reps, which is "
             "below the guideline rather than above it. So it was aligned with "
             "the NSCA statement all along. It refuses again. An adversarial "
             "review found this by reading the predicate, and found that the "
             "demotion had let a 72-year-old first-timer with knee "
             "osteoarthritis ship with 3-5 rep leg press.",
    ),

    # ---------------------------------------------------------------- body composition

    "waist_height_flag": dict(
        sourced=True,
        harm="ordinary",
        label="Waist as a share of height",
        tier="strong",
        source="NICE guideline NG246, overweight and obesity management: 0.4 to "
               "0.49 healthy, 0.5 to 0.59 increased risk, 0.6 and above high "
               "risk. Underlying evidence is Ashwell, Gunn & Gibson 2012, "
               "Obesity Reviews.",
        population="NICE applies the classification to adults of both sexes and "
                   "all ethnicities with a body mass index under 35, explicitly "
                   "including people with high muscle mass, and to children from "
                   "age 5. The meta-analysis pooled around 300,000 adults, mostly "
                   "cross-sectional, against cardiometabolic risk factors rather "
                   "than hard endpoints.",
        estimate=False,
        note="The one boundary worth carrying forward is that NICE does not "
             "recommend the ratio at a body mass index of 35 or above.",
    ),

    "deficit_stop_waist_cm": dict(
        sourced=True,
        harm="ordinary",
        label="Waist at which this engine stops asking for a deficit",
        tier="weak",
        source="The 0.5 ratio itself is NICE NG246, as above. There is no source "
               "for using it as a point at which to STOP dieting.",
        population="The same NICE population as the waist-to-height "
                   "classification above: one in which 0.5 marks the lower "
                   "edge of increased cardiometabolic risk, not a point at "
                   "which anyone stopped dieting.",
        estimate=False,
        note="NOT A DEMOTION, AND THE ENTRY USED TO CLAIM ONE. A risk "
             "screening threshold has been repurposed as a point at which to "
             "stop asking for a deficit, which is not what it measures: "
             "reaching 0.5 means leaving the increased-risk band, not that "
             "further fat loss is unwise. But no check has ever raised it, at "
             "this commit or any earlier one -- it is printed in the document "
             "and in the ledger and nothing else. An adversarial review caught "
             "this entry, the commit message and DEFECTS.md all claiming it had "
             "been demoted to a flag, which would require it to have been "
             "raising something. The repurposing is real and is a document "
             "problem, not a gate problem.",
    ),

    "healthy_bodyfat_range": dict(
        sourced=True,
        harm="ordinary",
        label="Healthy body-fat range",
        tier="moderate",
        source="Gallagher et al. 2000, Am J Clin Nutr 72:694, which derives "
               "healthy body-fat bands by anchoring them to the body mass index "
               "range 18.5 to 25, reported by sex and by age band.",
        population="Pooled multi-ethnic adult samples, African-American, "
                   "European-American and Asian, with body fat by multi-"
                   "compartment or DXA reference methods.",
        estimate=True,
        note="CORRECTED TWICE. The women's band was 18 to 30 against a source "
             "measuring 21.0 to 32.9 for women aged 20 to 39, so the floor sat "
             "three points low and the ceiling truncated. The first fix set 21 "
             "to 33 for all ages, which an adversarial review pointed out is "
             "still wrong in a second way: the source reports bands BY AGE, and "
             "the engine was printing the 20-to-39 band to a 72-year-old under "
             "the words 'healthy body fat for you'. It now reads age as well as "
             "sex. The range is compared against a body-fat figure this engine "
             "estimates, so it is reported either way.",
    ),

    # ---------------------------------------------------------------- activity and safety

    "AEROBIC_FLOOR_MIN": dict(
        sourced=True,
        harm="ordinary",
        raises="floor",
        label="Weekly aerobic minutes for an endurance goal",
        tier="strong",
        source="World Health Organization 2020 guidelines on physical activity "
               "and sedentary behaviour (Bull et al., Br J Sports Med 54:1451): "
               "150 to 300 minutes of moderate-intensity aerobic activity a week "
               "for adults. The same figure appears in the US Physical Activity "
               "Guidelines for Americans, second edition.",
        population="General-population adults aged 18 to 64, both sexes, derived "
                   "from systematic reviews of large prospective cohorts against "
                   "all-cause and cardiovascular mortality.",
        estimate=False,
        note="A population-level minimum on a continuous dose-response curve "
             "with no biological threshold, and the curve is steepest well below "
             "150 minutes. It is a public-health decision point, which is "
             "exactly how the document should describe it.",
    ),

    "life_stage_stop": dict(
        sourced=True,
        harm="severe",
        raises="refusal",
        label="Ages and life stages that stop the plan entirely",
        tier="moderate",
        source="Under 18: ACSM and NSCA youth resistance training guidance, "
               "which calls for supervision by someone qualified in youth "
               "training rather than a generated programme. Pregnancy and the "
               "first twelve weeks postpartum: ACOG Committee Opinion 804 on "
               "physical activity during pregnancy and the postpartum period. "
               "Age 65 with medical clearance: ACSM pre-participation "
               "screening guidance.",
        population="Each boundary comes from guidance addressed to its own "
                   "group -- adolescents, pregnant and postpartum women, older "
                   "adults -- rather than from a measurement in a general "
                   "population.",
        estimate=False,
        note="The four ages here are the only thresholds in this engine that "
             "produce a stop rather than a violation, and they are the only "
             "ones where being wrong is not recoverable by editing the plan. "
             "Twelve weeks is a conventional review point rather than a "
             "measured return-to-loading date, and individual recovery varies "
             "widely either side of it; the rule defers to a clinician instead "
             "of estimating, which is the right answer at that boundary even "
             "though the number is conventional.",
    ),

    "RICE_HOLD_LIMIT_H": dict(
        sourced=True,
        harm="severe",
        raises="safety",
        label="Hours cooked rice may be held, whatever the temperature",
        tier="strong",
        source="FDA Food Code and national equivalents treat cooked rice as a "
               "special case: Bacillus cereus survives cooking as a spore, "
               "germinates as the rice cools, and its emetic toxin is heat "
               "stable, so reheating does not make it safe.",
        population="Not a population threshold. Microbial growth and toxin "
                   "formation measured in food.",
        estimate=False,
        note="This was an unnamed 4 inside the audit, applied on top of the "
             "general hold limit, and the registry recorded only the general "
             "one while calling it the single threshold that is neither a "
             "judgement nor an estimate. There were two.",
    ),

    "ENERGY_PER_KG_KCAL": dict(
        sourced=True,
        harm="ordinary",
        label="Calories in a kilogram of bodyweight",
        tier="moderate",
        source="Wishnofsky 1958, which derived 7,700 kcal per kg (3,500 per "
               "pound) from the energy density of adipose tissue.",
        population="Derived arithmetically from tissue composition rather than "
                   "measured in a cohort. It assumes the weight lost is "
                   "entirely fat, which is why it is widely criticised for "
                   "over-predicting loss over long horizons.",
        estimate=True,
        note="The loss-rate cap is only ever as good as this number. It is in "
             "the registry because it turns a calorie deficit into the "
             "kilograms-per-week figure that cap is compared against, and it "
             "was an unnamed 7700 in the audit until an adversarial review "
             "pointed out that the audit's own constants were outside the "
             "scan that is supposed to stop this registry falling behind.",
    ),

    "BODYFAT_BANDS": dict(
        sourced=True,
        harm="ordinary",
        label="Healthy body-fat bands by sex and age",
        tier="moderate",
        source="Gallagher et al. 2000, Am J Clin Nutr 72:694, which derives "
               "healthy bands by anchoring body fat to the body mass index "
               "range 18.5 to 25 and reports them separately for each sex and "
               "for the age bands 20 to 39, 40 to 59 and 60 to 79.",
        population="Pooled multi-ethnic adult samples with body fat by "
                   "multi-compartment or DXA reference methods.",
        estimate=True,
        note="Replaces a single pair of numbers per sex. Body fat rises with "
             "age at a constant body mass index, which is why the source "
             "reports bands by age, and reading only sex printed the "
             "twenty-to-thirty-nine figures to a 72-year-old under the words "
             "'healthy body fat for you'.",
    ),

    "carried_hold_limit_h": dict(
        sourced=True,
        harm="severe",
        raises="safety",
        label="Hours a carried meal may be held",
        tier="strong",
        source="Time-and-temperature control for safety, as set out in the FDA "
               "Food Code: cumulative time in the 5 to 60 degree Celsius danger "
               "zone, four hours at ambient temperature for food that will not "
               "be reheated.",
        population="Not a population threshold. It is microbial growth kinetics "
                   "for the organisms of concern, measured in food rather than "
                   "in people.",
        estimate=False,
        note="The one threshold in the engine that is neither a judgement nor "
             "an estimate, and the reason food safety outranks every other "
             "bound. It needed a written exemption while the gate was decided "
             "by evidence alone; now that consequence is the second axis it "
             "simply qualifies on both, which is as it should be.",
    ),

    # ---------------------------------------------------------------- coherence

    "ADHERENCE_FLOOR": dict(
        sourced=False,
        harm="ordinary",
        raises="flag",
        label="Share of planned sessions below which nothing is concluded",
        tier="weak",
        source="No identifiable source. This engine's own judgement about when "
               "a measurement is too confounded by missed sessions to act on.",
        population="None.",
        estimate=False,
        note="Deliberately weak, which means it can only ever raise a "
             "flag. A reader looking at 11 sessions out of 15 and "
             "deciding that is enough to judge by is making a defensible call; "
             "the engine may not make it for them.",
    ),

    "TRAILING_WEEKS": dict(
        sourced=False,
        harm="ordinary",
        label="How many check-ins the history reads back",
        tier="weak",
        source="No identifiable source. Three weeks is how far back this engine "
               "looks when reading a history.",
        population="None.",
        estimate=False,
        note="Short enough that a change is recent and long enough that one "
             "bad week does not decide it. Both of those are judgements.",
    ),

    "PROTEIN_G_THRESHOLD": dict(
        sourced=False,
        harm="ordinary",
        label="Protein a food must carry to count as a source",
        tier="weak",
        source="No identifiable source. This engine's own cut for deciding "
               "whether a food counts as carrying protein.",
        population="None.",
        estimate=False,
        note="Bookkeeping, not physiology.",
    ),

    "SWAP_TOLERANCE": dict(
        sourced=False,
        harm="ordinary",
        raises="coherence",
        label="How far a swap may move a meal's calories or protein",
        tier="weak",
        source="No identifiable source. This engine's own allowance for how far "
               "a substitution may move a meal's calories or protein.",
        population="None.",
        estimate=False,
        note="Bookkeeping. It exists because a swap table once offered 50 g of "
             "paneer for two eggs and two whites, which is 90 per cent out on "
             "protein.",
    ),
}


# Names in physio.py and coherence.py that carry a number but are not a
# threshold a plan is judged against. Listed so test_evidence can insist that
# every public name is in exactly one of the two sets, which is what stops this
# registry falling behind the code.
NOT_A_THRESHOLD = {
    "REQUIRED": "the list of intake fields, not a number",
    "NOT_GATED": "which fields may be absent, not a number",
    "FEMALE_ONLY": "which fields apply to women, not a number",
    "GOAL_WANTS": "the vocabulary of goals",
    "GOAL_EFFECT": "what each goal causes, in words",
    "ENUMS": "permitted values for enumerated fields",
    "INJURY_MAP": "contraindicated movements and the mechanism for each",
    "PATTERN_RISK": "micronutrients a food pattern can miss",
    "MEAL_ROLES": "the vocabulary of meal roles",
    "PER_SERVING_CLAIM": "a regular expression",
    "NUTRIENT_CLASSES": "food classes, not a number",
    "PROTEIN_TAGS": "which tags mark a protein source",
    "MUSCLE_REGIONS": "which muscles decompose and into what; a vocabulary",
    "BALANCE_PAIRS": "which patterns oppose each other; a vocabulary. The "
                     "number it is read against is the balance band",

    # Functions that carry a numeric literal but set no threshold of their own:
    # they either apply one recorded above, or they convert units. Listed
    # individually so that "not a threshold" and "nobody got round to it"
    # cannot look the same, which is the same reason ledger.NOT_DECISIONS is
    # spelled out.
    "tdee": "sums a measured or predicted base with activity; the 0.0 is an "
            "empty-activity default",
    "activity_kcal": "prices the activity library; the 7 is days in a week",
    "training_cost_kcal": "applies RESISTANCE_MET; the 3.5 and 200 are the "
                          "definition of a MET in kcal, not a judgement",
    "energy_availability": "divides intake less training cost by fat-free "
                           "mass; the bound it is read against is the "
                           "availability floor",
    "lowest_intake_kcal": "the availability floor restated as calories a day, "
                          "so the document can name a number; it is that "
                          "bound in different units and sets none of its own",
    "hormone_factors": "describes what the plan does to the reader's "
                       "endocrine system; the numbers in it are the bounds "
                       "already recorded here",
    "in_deficit": "compares the weekly average against maintenance; the 7 is "
                  "days in a week",
    "sec_per_set": "reads SEC_PER_SET; the 200 is that table's default",
    "session_minutes": "sums WARMUP_SEC and per-set times; the 60 is seconds "
                       "in a minute",
    "tracked_lifts": "picks which lifts the measure table names; the number is "
                     "how many, not a bound",

    # checkin.py reports what happened. It sets no bound except
    # ADHERENCE_FLOOR, which is recorded above.
    "trailing": "slices the last few rows; the number is how many rows",

    # audit.py's own rounding allowances. They exist because rounding each row
    # and then summing is not the same as summing and then rounding, and a
    # difference of a calorie or two is arithmetic, not a finding.
    "PRINTED_KCAL_SLACK": "how far a printed column may differ from the total "
                          "it sums to before it is a contradiction",
    "PRINTED_PROTEIN_SLACK_G": "the same allowance for protein",
    "derive": "adds up an ingredient vector; the 100 is a per-100-gram table",
    "basis": "returns a sentence naming a source, not a number",
    "energy_inconsistent": "compares an ingredient's listed energy with its own "
                           "macros; a data check on the table, not a bound on "
                           "anyone",
    "RATE_MISS_SHARE": "a share of the planned rate; the bound is rate_band_kg",
    "RATE_OVERSHOOT_SHARE": "the same, on the other side",
    "RATE_STEP_KCAL": "the size of one adjustment; the bound is "
                      "rate_step_down_kcal, which is what stops it",
    "RATE_STEP_MIN_KCAL": "below this there is no instruction to print, not a "
                          "threshold anyone is held to",
    "TAPE_SITES": "which body parts a tape can read, not a number",
    "ENERGY_RECONSTRUCTION_TOLERANCE": "how far an ingredient's listed energy "
                                       "may sit from its macros at four, nine "
                                       "and four; a property of the Atwater "
                                       "factors reference tables use, not a "
                                       "bound on anyone",
    "ENERGY_RECONSTRUCTION_FLOOR_KCAL": "the same allowance in calories, so a "
                                        "small figure is not judged by a "
                                        "percentage of itself",
    "SESSION_GRACE_MIN": "how far a session may run over its budget before it "
                         "is reported; the budget itself is the bound",
    "level_for": "reads this registry; sets nothing",
    "printed_totals": "sums the rounded rows so the printed column adds up as "
                      "printed; the rounding is arithmetic, not a bound",
    "adherence": "divides sessions done by sessions planned",
    "rate_kg_per_week": "divides a weight change by the number of weeks; the "
                        "3 is decimal places",
    "waist_change_cm": "subtracts two recorded measurements; the 1 is decimal "
                       "places",
    "load_change_kg": "subtracts two recorded working weights; the 1 is "
                      "decimal places",
    "stalled": "lists tracked lifts that did not go up; the comparison is "
               "against zero movement, not against a bound",
}


# Thresholds a plan cannot breach. They are inputs the engine computes WITH --
# a predicted resting rate, an estimated fat-free mass, the error bar on that
# estimate, a MET value, a rounding allowance, a bookkeeping cut -- rather than
# bounds a plan is measured against.
#
# The distinction has to be recorded because it is not derivable. The error bar
# on fat-free mass is a measured quantity with no estimate underneath it, so the
# rule below rates it enforceable, and the document duly printed "Error bar on
# that fat-free mass estimate -- can stop the plan", which is not true of
# anything. An input cannot be breached.
NOT_A_BOUND = {
    "bmr", "activity_factor", "RESISTANCE_MET", "fat_free_mass_kg",
    "RFM_PRECISION_POINTS", "COOKING_FAT_G", "FIBRE_TOLERANCE_G",
    "WARMUP_SEC", "PAIRED_FACTOR",
    "PROTEIN_G_THRESHOLD", "TRAILING_WEEKS", "fluid_ml",
    "deload_every_weeks", "diet_break_due_weeks",
    "caffeine_cutoff_h_before_bed", "waist_height_flag",
    "deficit_stop_waist_cm", "healthy_bodyfat_range",
    # Added after an adversarial review: each of these is printed and read, and
    # no check raises any of them. "It flags now" was written about one of them
    # in three places, which would have required it to be raising something.
    "WAIST_HEIGHT_BANDS", "BODYFAT_BANDS", "ENERGY_PER_KG_KCAL",
}


def bounds(key):
    """Whether a plan can breach this, or whether it is an input."""
    return key not in NOT_A_BOUND


def role(key):
    """What this threshold does, in words a reader can act on."""
    if not bounds(key):
        return "an input this engine computes with, not a bound"
    return "enforced" if may_block(key) else "reported, not enforced"


def may_block(key):
    """Whether breaching this bound may block a hand-over, or may only flag.

    Two axes, and the second one is here because the first on its own produced
    a demonstrably unsafe engine.

    **Evidence** decides whether a bound is enforced on its merits: the number
    has to be anchored in something, and the quantity it is compared against
    has to be measured rather than estimated. A sound number applied to an
    estimate cannot tell a breach from its own error bar, and a weak number has
    nothing behind it to enforce.

    **Consequence** decides whether it is enforced anyway. The first version of
    this rule was evidence alone, and an adversarial review of it built a plan
    feeding 974 calories a day to an 81 kg man training five times a week -- 8
    g of fat, energy availability of 13 against a floor of 30, losing twice the
    weekly cap -- which the engine passed at exit 0 and called PASS. Every
    bound that would have caught it had been demoted for thin provenance: the
    fat floor has no identifiable source, the loss cap is a midpoint, the
    availability floor rests on an estimated fat-free mass.

    The error was treating "we are not certain of this number" as "we may not
    act on it". Those are different claims. Where being wrong costs someone
    their health and cannot be undone by editing the plan next week, a weak
    number still licenses precaution -- and the honest thing is to enforce it
    AND say in the document that it is enforced as a precaution rather than
    because anybody measured it. `role` prints exactly that.

    So: a bound marked severe is enforced whatever its provenance. Everything
    else is enforced only when the evidence supports it.
    """
    r = RULES[key]
    if not bounds(key):
        return False
    if r["harm"] == "severe":
        return True
    return r["tier"] in ("strong", "moderate") and not r["estimate"]


def level_for(key):
    """The severity a breach of this bound raises, or `flag` if it may not block.

    `raises` is recorded per bound rather than named at the call site, so the
    gate and the document read one source. Before it existed, audit.py named
    its own severities and the document reconstructed what it thought they
    were, and the two disagreed for four bounds -- the provenance section told
    a female reader the availability floor was "reported, not enforced" while
    the audit hardcoded a blocking severity for her.
    """
    import severity
    if not bounds(key):
        raise KeyError(f"{key!r} is an input, not a bound; it raises nothing.")
    raises = RULES[key]["raises"]
    if may_block(key) or raises not in severity.BLOCKS:
        return raises
    return "flag"


def role(key):
    """What this threshold does, in words a reader can act on."""
    import severity
    if not bounds(key):
        return "an input this engine computes with, not a bound"
    if level_for(key) not in severity.BLOCKS:
        return "reported, not enforced"
    r = RULES[key]
    if r["harm"] == "severe" and not (r["sourced"] and not r["estimate"]):
        return "enforced as a precaution, not because the number is firm"
    return "enforced"


def tiers():
    """How many of each tier, for the document and for a quick sanity read."""
    out = {}
    for r in RULES.values():
        out[r["tier"]] = out.get(r["tier"], 0) + 1
    return out


def unsourced():
    """Every threshold with no identifiable source behind it.

    Reads the `sourced` field. It used to test whether `source` began with the
    words "no identifiable source", which made a published count and the scope
    of a safety test both depend on the wording of the prose they were
    checking. This repository has that exact lesson written down about a
    supplements check: a check that depends on the wording of the thing it is
    checking is not a check. Rewording one entry moved the count from 13 to 12
    with nothing failing.
    """
    return sorted(k for k, r in RULES.items() if not r["sourced"])


def precautionary():
    """Bounds enforced despite thin evidence, because being wrong is harmful."""
    return sorted(k for k in RULES
                  if bounds(k) and may_block(k)
                  and not (RULES[k]["sourced"] and not RULES[k]["estimate"]))

# ==================================================== the number in force

# How to read each threshold's live value back out of the code.
#
# "const" is a module-level constant; "rule" is a function taking only a
# profile. Anything needing more arguments than a profile is listed in
# NO_SINGLE_VALUE below with the reason, because a threshold that depends on
# the day's calories has no single value to print.
#
# This exists because the source and note fields restate about a dozen live
# numbers in prose, and an adversarial review changed four of the constants,
# found the whole suite green, and found the document still printing the old
# figures as current. Reading the value back is the only way prose and code can
# be compared.
VALUE_OF = {
    "EA_FLOOR": ("physio", "ea_floor", "rule"),
    "RESISTANCE_MET": ("physio", "RESISTANCE_MET", "const"),
    "RFM_PRECISION_POINTS": (None, "_rfm_precision", "derived"),
    "FIBRE_TOLERANCE_G": ("physio", "FIBRE_TOLERANCE_G", "const"),
    # These three hold a table keyed by a raw field value. Printing the table
    # put "typical_home" in front of a reader, which is the defect this
    # repository has recorded about "epa_dha:" and then again about six code
    # identifiers in this very section. Print the entry in force instead.
    "COOKING_FAT_G": ("physio", "cooking_fat_g", "rule"),
    "SEC_PER_SET": ("physio", "sec_per_set", "rule"),
    "WARMUP_SEC": ("physio", "WARMUP_SEC", "const"),
    "PAIRED_FACTOR": ("physio", "PAIRED_FACTOR", "const"),
    "AEROBIC_FLOOR_MIN": ("physio", "AEROBIC_FLOOR_MIN", "const"),
    "ENERGY_PER_KG_KCAL": ("physio", "ENERGY_PER_KG_KCAL", "const"),
    "RICE_HOLD_LIMIT_H": ("physio", "RICE_HOLD_LIMIT_H", "const"),
    "MIN_TOP_REPS_65": ("coherence", "MIN_TOP_REPS_65", "const"),
    "PROTEIN_G_THRESHOLD": ("coherence", "PROTEIN_G_THRESHOLD", "const"),
    "SWAP_TOLERANCE": ("coherence", "SWAP_TOLERANCE", "const"),
    "WAIST_HEIGHT_BANDS": ("physio", "WAIST_HEIGHT_BANDS", "const"),
    "ADHERENCE_FLOOR": ("checkin", "ADHERENCE_FLOOR", "const"),
    "TRAILING_WEEKS": ("checkin", "TRAILING_WEEKS", "const"),
    "bmr": ("physio", "bmr", "rule"),
    "activity_factor": ("physio", "activity_factor", "rule"),
    "fat_floor_g": ("physio", "fat_floor_g", "rule"),
    "dose_g": ("physio", "dose_g", "rule"),
    "fluid_ml": ("physio", "fluid_ml", "rule"),
    "max_weekly_loss_kg": ("physio", "max_weekly_loss_kg", "rule"),
    "MAX_EXERCISES_PER_SESSION": ("coherence", "MAX_EXERCISES_PER_SESSION",
                                  "const"),
    "deload_every_weeks": ("physio", "deload_every_weeks", "rule"),
    "diet_break_due_weeks": ("physio", "diet_break_due_weeks", "rule"),
    "caffeine_cutoff_h_before_bed": ("physio", "caffeine_cutoff_h_before_bed", "rule"),
    "volume_bounds": (None, "_volume_ceiling", "derived"),
    "volume_lower_bound": (None, "_volume_floor", "derived"),
    "BALANCE_BAND": ("physio", "BALANCE_BAND", "const"),
    "priority_min_sets": ("physio", "priority_min_sets", "rule"),
    "deficit_stop_waist_cm": ("physio", "deficit_stop_waist_cm", "rule"),
    "healthy_bodyfat_range": ("physio", "healthy_bodyfat_range", "rule"),
    "fat_free_mass_kg": ("physio", "fat_free_mass_kg", "rule"),
    "carried_hold_limit_h": ("physio", "carried_hold_limit_h", "rule"),
}

NO_SINGLE_VALUE = {
    "protein_target_g": "two numbers, and both move with whether the week "
                        "feeds below maintenance",
    "fibre_target_g": "scales with the day's calories",
    "distribution_ok": "a count of sittings that depends on how many the "
                       "reader eats",
    "life_stage_stop": "four separate boundaries, not one number",
    "BODYFAT_BANDS": "nine bands; the reader's own is printed against the "
                     "healthy-range entry instead",
    "waist_height_flag": "returns this reader's ratio; the boundaries it is "
                         "read against are printed against the waist bands "
                         "entry instead",
    "rate_band_kg": "two numbers, and both are shares of the rate this "
                    "particular plan is aiming at, which no profile carries",
    "rate_step_down_kcal": "depends on how far this plan's intake sits above "
                           "the intake floor, so it is a property of the plan "
                           "and not of the reader",
}


def _fmt(v):
    if isinstance(v, dict):
        return ", ".join(f"{k} {_fmt(x)}" for k, x in v.items())
    if isinstance(v, (list, tuple)):
        return " to ".join(_fmt(x) for x in v)
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def _rfm_precision(p):
    """This reader's own error bar, not the table it comes from."""
    import physio
    return physio.RFM_PRECISION_POINTS["f" if p.get("sex") == "f" else "m"]


# Registry keys that name a BOUND rather than a symbol in the code. A key is
# normally the name of the constant or function that holds the number, and
# test_evidence checks that, which is what stops a stale entry outliving the
# code it describes. volume_bounds returns two numbers carrying two different
# consequences, so one of them needs a name of its own with nothing to match.
NOT_A_CODE_NAME = {
    "volume_lower_bound": "the lower number volume_bounds returns; two bounds "
                          "from one function, blocking and reporting",
}


def _volume_ceiling(p):
    import physio
    return physio.volume_bounds(p)[1]


def _volume_floor(p):
    import physio
    return physio.volume_bounds(p)[0]


_DERIVED = {"_rfm_precision": _rfm_precision,
            "_volume_ceiling": _volume_ceiling,
            "_volume_floor": _volume_floor}


def live_value(key, p=None):
    """The number in force, as a string, or None when there is no single one."""
    spec = VALUE_OF.get(key)
    if not spec:
        return None
    if spec[2] == "derived":
        return None if p is None else _fmt(_DERIVED[spec[1]](p))
    import importlib
    obj = getattr(importlib.import_module(spec[0]), spec[1])
    if spec[2] == "const":
        return _fmt(obj)
    if p is None:
        return None
    return _fmt(obj(p))
