"""
How bad a problem is, and therefore which one gets fixed first.

This ordering is the design. A lower-ranked constraint may never be satisfied by
breaking a higher-ranked one: enjoyment cannot buy a food-safety exception at
any price.

It lived in resolve.py alongside an agent-and-challenger loop that the engine
never called. The loop is gone; the ordering was always the useful part.
"""

PRECEDENCE = (
    "refusal",        # 0  life stage, contraindicated movement, missing equipment
    "safety",         # 1  food held past its limit for that temperature and storage
    "floor",          # 2  a hard bound broken: protein, fat, fibre, volume, loss rate
    "energy",         # 3  macros that do not sum, printed rows that do not add
    "flag",           # 4  a bound whose own error bar straddles it
    "coherence",      # 5  a carrier with nothing wet, two heavy lifts back to back
    "distribution",   # 6  a nutrient bunched into one sitting instead of spread
    "palatability",   # 7  a meal or session nobody will keep doing
)

# "variety" was here. Nothing raised it: the only check that did assumed a
# seven-day rotation the plan does not model, and the one other user was a
# volume ceiling breach mislabelled for weeks. Removed rather than kept as a
# level nothing can reach.

RANK = {k: i for i, k in enumerate(PRECEDENCE)}


# ==================================================== what a level does to the hand-over

# The ordering above says which problem to fix FIRST. For two months it said
# nothing about which problems may ship, because audit.py exited 1 on any
# violation at all. A meal nobody will keep eating blocked the hand-over exactly
# as hard as food held past its safe limit, and the ranking was used only to
# sort the printout. These three groups are the gate.
#
# Every level in PRECEDENCE belongs to exactly one group, and test_severity
# fails the build otherwise -- so a level cannot be added without deciding what
# it does.
#
# Exit 2 is deliberately not a group here. It belongs to physio.life_stage_stop,
# which audit.py checks and acts on BEFORE it collects any violations: under 18,
# pregnant, under twelve weeks postpartum, or 65 and over without medical
# clearance. That is not a plan with a problem in it, it is a person to refer
# out, and nothing in the violation list can mean the same thing. An earlier
# draft of this module put the `refusal` severity in a REFUSES group that
# exited 2, which made a gym missing a cable stack indistinguishable from a
# pregnancy -- one is answered by swapping an exercise.
BLOCKS = ("refusal", "safety", "floor", "energy")
ADVISES = ("flag", "coherence", "distribution", "palatability")

# `flag` is advisory on purpose, and it is the level this engine most needed.
#
# A bound raises it when the bound's own inputs are estimates and the error bar
# straddles the line: the honest verdict is "this may or may not breach, here is
# each end", and a number that cannot decide may not block a hand-over. It has
# to be read by a person.
#
# Before this level existed every such bound reported as `floor` and blocked.
# The energy-availability floor is the case that made it: it rests on fat-free
# mass estimated from a waist measurement, carries roughly five percentage
# points of error, and the resulting intake floor moves by about 240 calories
# across that error bar. For two months it refused a calorie reduction in the
# voice of something that had measured it.

GROUPS = {"BLOCKS": BLOCKS, "ADVISES": ADVISES}


def exit_code(levels):
    """1 if anything blocks, 0 if everything left is advisory.

    Never 2: see the note above.
    """
    return 1 if set(levels) & set(BLOCKS) else 0


def group(level):
    """Which of the three groups a level belongs to."""
    for name, members in GROUPS.items():
        if level in members:
            return name
    raise KeyError(f"{level!r} is in no group. Add it to one in severity.py.")


VERDICT = {
    0: "PASS -- nothing blocking. Every line printed above is advisory: read "
       "it, decide, and hand over.",
    1: "BLOCKED -- every REFUSAL, SAFETY, FLOOR and ENERGY line above has to be "
       "fixed before this plan is handed to anyone.",
}
