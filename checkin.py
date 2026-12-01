"""
What actually happened, weekly, and what may be concluded from it.

The engine had no record of whether a plan was followed. So every re-run read a
weight that had not moved as evidence about the plan's numbers, and the answer
was always to change the numbers -- lower the calories, move the volume -- when
the available evidence could not distinguish a plan that does not work from a
plan that was done seven times out of fifteen.

Daily logging is not on offer here and was never going to be. One row a week is.

## The file

`checkins/private-<name>.json`, gitignored like every other private file. A
list, oldest first; one object per week:

    [
      {"date": "2026-11-09", "kg": 81.4, "waist_cm": 95.0,
       "sessions_done": 5, "sessions_planned": 5},
      {"date": "2026-11-16", "kg": 80.4, "waist_cm": 94.5,
       "sessions_done": 1, "sessions_planned": 5,
       "note": "travelling, then fever",
       "ignore_weight": "fever, four days"}
    ]

`lifts` is optional and holds the working weight in kg for any lift worth
watching -- the ones the measure table names. It is the only record of load this
engine has ever had. Without it the progression rule ("add weight whenever an
exercise hits the top of its rep range on every set for two sessions in a row")
was an instruction nothing could check: the plan said it, the reader either did
it or did not, and no later run could tell which. One number per lift per week
is enough to tell.

`ignore_weight` carries a reason and drops that row from the weight trend while
keeping it in the adherence count. A week nobody trained still counts as a week
nobody trained; a weight taken with a fever is not a measurement of anything
this plan did. Both of those have come up for real, and the second one was
asked for in words: do not weigh that in.

Absent fields are absent, not zero. A row with no `kg` is a row where nobody
weighed themselves, and it is dropped from the trend rather than read as having
lost everything.
"""
import json
import os


# The share of planned sessions below which this engine will not read a
# measurement as evidence about the plan.
#
# There is no source for this number and evidence.py says so. It is a judgement
# about when a signal is too confounded to act on, and because it is weak it can
# only ever raise a flag -- which is the whole point of the arrangement. A
# reader who looks at 11 sessions out of 15 and decides that is enough to judge
# by is making a defensible call; the engine simply may not make it for them.
ADHERENCE_FLOOR = 0.8

TRAILING_WEEKS = 3


def load(path):
    """Every check-in, oldest first. A missing file is an empty history."""
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        rows = json.load(fh)
    return sorted(rows, key=lambda r: r.get("date", ""))


def default_path(profile_path):
    """checkins/private-me.json for profiles/private-me.json."""
    base = os.path.basename(profile_path)
    return os.path.join(os.path.dirname(os.path.dirname(profile_path) or "."),
                        "checkins", base)


def trailing(rows, weeks=TRAILING_WEEKS):
    return rows[-weeks:] if rows else []


def counted(rows):
    """Rows where somebody actually recorded how many sessions were done.

    This file's own rule is that an absent field is absent and not zero, and
    adherence broke it: it read `sessions_done` with a default of 0, so a row
    carrying a plan of five and no count came out as nought out of five. That
    is the most likely first row anybody writes, because the week before the
    first check-in is the week nobody was counting. The engine would have
    reported 0% adherence, refused to read the weight, and given the same
    answer it gives someone who trained not at all.
    """
    return [r for r in rows if r.get("sessions_done") is not None]


def uncounted(rows):
    """Rows with a plan and no count. Adherence for them is unknown."""
    return [r for r in rows
            if r.get("sessions_done") is None and r.get("sessions_planned")]


def adherence(rows, weeks=TRAILING_WEEKS):
    """(sessions done, sessions planned, share) over the trailing weeks.

    Only rows that recorded a count are included. Share is None when none of
    them did, or when nothing was planned; neither is the same as zero.
    """
    rs = counted(trailing(rows, weeks))
    done = sum(r["sessions_done"] for r in rs)
    planned = sum(r.get("sessions_planned", 0) for r in rs)
    return done, planned, (done / planned if planned else None)


def weighed(rows):
    """Rows carrying a weight that is a measurement of this plan."""
    return [r for r in rows if r.get("kg") is not None and not r.get("ignore_weight")]


def rate_kg_per_week(rows):
    """Weight change per week across the usable rows, or None.

    Two rows are the minimum, and they have to be different weeks. Fewer than
    that is not a trend, and this returns None rather than a number that looks
    like one.
    """
    w = weighed(rows)
    if len(w) < 2:
        return None
    span = len(w) - 1
    return round((w[-1]["kg"] - w[0]["kg"]) / span, 3)


def waist_change_cm(rows):
    w = [r for r in rows if r.get("waist_cm") is not None]
    if len(w) < 2:
        return None
    return round(w[-1]["waist_cm"] - w[0]["waist_cm"], 1)


def load_change_kg(rows, lift):
    """How much a lift's working weight moved across the recorded weeks.

    None when fewer than two check-ins recorded it, because one number is not a
    trend. 0.0 is a real answer and means it did not move.
    """
    seen = [r["lifts"][lift] for r in rows
            if isinstance(r.get("lifts"), dict) and lift in r["lifts"]]
    if len(seen) < 2:
        return None
    return round(seen[-1] - seen[0], 1)


def stalled(rows, lifts, weeks=TRAILING_WEEKS):
    """Tracked lifts that did not move over the trailing weeks.

    Only meaningful alongside adherence, which is why `problems` checks the two
    together: a lift that did not move in a block that was not trained has not
    stalled, it was not tested.
    """
    recent = trailing(rows, weeks)
    out = []
    for lift in lifts:
        change = load_change_kg(recent, lift)
        if change is not None and change <= 0:
            out.append((lift, change))
    return out


def problems(rows, plan_days=None, lifts=()):
    """What the history will and will not support, as audit violations.

    Everything here is a flag. None of it is a fact about the plan; it is a
    fact about the evidence, and the decision it informs belongs to a person.
    """
    out = []
    if not rows:
        return out
    done, planned, share = adherence(rows)
    weeks = len(trailing(rows))
    if share is not None and share < ADHERENCE_FLOOR:
        out.append(("flag",
                    f"The last {weeks} check-ins record {done} of {planned} "
                    f"planned sessions ({share:.0%}). A weight or a measurement "
                    f"over this period cannot separate a plan that is not "
                    f"working from a plan that was not done, so nothing here "
                    f"supports changing the calories or the volume yet."))
    if plan_days:
        odd = [r for r in trailing(rows)
               if r.get("sessions_planned") not in (None, plan_days)]
        if odd:
            out.append(("flag",
                        f"{len(odd)} of the last {weeks} check-ins record a "
                        f"different number of planned sessions than the "
                        f"profile's {plan_days} a week. One of the two is out "
                        f"of date."))
    # A stalled lift only means something when the sessions happened. In a
    # block that was half trained, a weight that did not move was not tested.
    unknown = uncounted(trailing(rows))
    if unknown:
        out.append(("flag",
                    f"{len(unknown)} of the last {weeks} check-ins record a "
                    f"planned number of sessions and no count of what was "
                    f"done, so adherence over this period is unknown rather "
                    f"than low. Fill in sessions_done, or nothing here can "
                    f"tell a plan that is not working from one that was not "
                    f"followed."))
    # A stalled lift only means something when the sessions are known to have
    # happened. Unknown adherence is not evidence that they did.
    if lifts and share is not None and share >= ADHERENCE_FLOOR:
        flat = stalled(rows, lifts)
        if flat:
            named = ", ".join(f"{l} ({c:+.1f} kg)" for l, c in flat)
            out.append(("flag",
                        f"Over the last {weeks} check-ins these tracked lifts "
                        f"did not go up while the sessions were being done: "
                        f"{named}. The plan's progression rule asks for weight "
                        f"to be added once the top of the rep range is reached "
                        f"on every set two sessions running, so either that is "
                        f"not happening or the rep range is not being reached."))
    stale = [r for r in trailing(rows) if r.get("kg") is None]
    if stale and len(stale) == weeks:
        out.append(("flag",
                    f"None of the last {weeks} check-ins carries a weight, so "
                    f"there is no trend to read."))
    return out


def lines(rows):
    """The history as sentences for the document. Empty history, no section."""
    if not rows:
        return []
    done, planned, share = adherence(rows)
    weeks = len(trailing(rows))
    out = [f"Check-ins recorded: {len(rows)}. Most recent: {rows[-1].get('date', 'undated')}."]
    if share is not None:
        out.append(f"Sessions over the last {weeks} check-ins: {done} of "
                   f"{planned} planned, {share:.0%}.")
    rate = rate_kg_per_week(rows)
    if rate is not None:
        direction = "down" if rate < 0 else "up" if rate > 0 else "level"
        out.append(f"Weight across the usable check-ins: {direction} "
                   f"{abs(rate):.2f} kg a week.")
    ignored = [r for r in rows if r.get("ignore_weight")]
    for r in ignored:
        out.append(f"{r.get('date', 'one check-in')}: weight excluded from the "
                   f"trend, {r['ignore_weight']}.")
    tracked = sorted({l for r in rows if isinstance(r.get("lifts"), dict)
                      for l in r["lifts"]})
    for lift in tracked:
        change = load_change_kg(rows, lift)
        if change is not None:
            moved = "unchanged" if change == 0 else f"{change:+.1f} kg"
            out.append(f"Working weight on {lift}: {moved} across the recorded "
                       f"check-ins.")
    waist = waist_change_cm(rows)
    if waist is not None:
        out.append(f"Waist across the recorded check-ins: "
                   f"{waist:+.1f} cm.")
    return out
