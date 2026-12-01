#!/usr/bin/env python3
"""
Check a rendered document against the data it came from.

    python3 checkdoc.py --profile profiles/example-a.json \
        --plan plans/example-a.json --doc example-a-plan.md

The test suite checks the engine. This checks the artefact a person actually
reads, which is where every defect in DEFECTS.md was found. It used to be a
script in /tmp that was rewritten from memory each time it was needed, which
is not a check, it is a habit.

Exit 0 clean, 1 if anything disagrees.
"""
import argparse, re, sys
import audit
import severity, coherence, physio, units, nutrition

FRACTION = {"½": 0.5, "¼": 0.25, "¾": 0.75,
            "⅓": 1 / 3, "⅔": 2 / 3}


def quantity(text):
    """The number a printed quantity means, fraction glyphs included."""
    text = text.strip()
    whole = ""
    while text and (text[0].isdigit() or text[0] == "."):
        whole, text = whole + text[0], text[1:]
    n = float(whole) if whole else 0.0
    for glyph, val in FRACTION.items():
        if glyph in text:
            n += val
    return n


def check(doc, p, plan, foods, lib, acts, ing):
    v, s = audit.run(p, plan, foods, lib, acts)
    bad = []

    def ok(n, label, detail=""):
        print(f"{n}. {label}: {'ok' if not detail else detail}")
        if detail:
            bad.append(label)

    # 1 -- every food quantity the plan states is printed somewhere
    missing = [f"{lbl} {slot}: {units.amount(n, q, foods[n])}"
               for lbl, slot, n, q in coherence._every_serving(plan)
               if units.amount(n, q, foods[n]) not in doc]
    ok(1, "every food quantity appears", "; ".join(missing))

    # 2 -- the supplements table against the meals
    sp = coherence.supplement_problems(plan, foods)
    ok(2, "supplements agree with the meals", "; ".join(m for _, m in sp))

    # 3 -- every number the document repeats agrees with itself
    pf, pt = physio.protein_target_g(p, s["in_deficit"])
    # The day's calorie figure is the sum of the ROUNDED rows, not the rounded
    # sum, because the document's promise is that the column adds up as
    # printed. The two differ by a calorie on the rest day, and the printed one
    # is the figure a reader with a calculator will get.
    printed = {lbl: units.printed_totals(
                   [tuple(i) for its in plan[key].values() for i in its], foods)
               for lbl, key in (("training day", "day"), ("rest day", "day_rest"))}
    want = {
        "training day calories": f"{printed['training day'][0]:.0f}",
        "rest day calories": f"{printed['rest day'][0]:.0f}",
        "maintenance": f"{s['tdee']:.0f}",
        "weekly loss": f"{s['loss']:.2f}",
        "protein floor": str(pf),
        "protein target": str(pt),
        "fat floor": str(physio.fat_floor_g(p)),
    }
    gone = [f"{k} ({x})" for k, x in want.items()
            if not re.search(rf"(?<![\d.]){re.escape(x)}(?![\d.])", doc)]
    ok(3, "every repeated figure is present", "; ".join(gone))

    # 4 -- the printed slot totals add to the printed day
    off = []
    for lbl, key in (("training day", "day"), ("rest day", "day_rest")):
        run_k = run_p = 0.0
        for slot, items in plan[key].items():
            pk, pp, *_ = units.printed_totals([tuple(i) for i in items], foods)
            run_k += pk
            run_p += pp
        wk, wp = s["day_totals"][lbl][0], s["day_totals"][lbl][1]
        if abs(run_k - round(wk)) > 1.5 or abs(run_p - wp) > 0.5:
            off.append(f"{lbl}: slots add to {run_k:.0f}/{run_p:.1f}, "
                       f"header says {wk:.0f}/{wp:.1f}")
    ok(4, "slot totals add to the day", "; ".join(off))

    # 5 -- every multiplication the document prints comes out
    #
    # A printed multiplication that does not come out is worse than no
    # multiplication at all, so each one is evaluated here.
    wrong, seen = [], 0
    for cell in re.findall(r"\|\s*([^|]*?\sx\s[^|]*?=[^|]*?)\s*\|", doc):
        left, right = cell.split("=")
        q_text, per = left.split(" x ")
        got, say = quantity(q_text) * float(per.strip()), float(right.strip())
        places = 1 if "." in right else 0
        if abs(round(got, places) - say) > 0.051:
            wrong.append(f"'{cell.strip()}'")
        seen += 1
    if not seen:
        wrong.append("no multiplication was printed, so nothing was checked")
    ok(5, f"every printed multiplication comes out ({seen} checked)",
       "; ".join(wrong))

    # 6 -- the document never sets out a formula it did not use
    #
    # It printed "Basal rate 1759", "Activity multiplier 1.45" and "Total daily
    # requirement 2354" for a person whose maintenance was measured, not
    # calculated. 1759 x 1.45 is 2551. The same document said four pages
    # earlier that the formula was not used. Checks 1 to 5 all passed, because
    # none of them reads two numbers presented as a product.
    wrong = []
    basal = re.search(r"[Bb]asal rate ([\d,]+) calories", doc)
    mult = re.search(r"[Aa]ctivity multiplier ([\d.]+)", doc)
    req = re.search(r"[Tt]otal daily requirement ([\d,]+) calories", doc)
    if basal and mult and req:
        b = float(basal.group(1).replace(",", ""))
        f_ = float(mult.group(1))
        r = float(req.group(1).replace(",", ""))
        # The chain the document has to close: basal x multiplier = the stated
        # product, and that product plus anything listed outside the gym = the
        # requirement. Each link is printed, so each link is checked.
        giving = re.search(r"giving ([\d,]+)", doc)
        added = re.search(r"outside the gym adds ([+-]?[\d,]+)", doc)
        if not giving:
            wrong.append(f"a basal rate of {b:.0f} and a multiplier of {f_} are "
                         f"printed without their product, so the reader cannot "
                         f"see how {r:.0f} was reached")
        else:
            g = float(giving.group(1).replace(",", ""))
            if abs(b * f_ - g) > 2:
                wrong.append(f"{b:.0f} x {f_} is {b*f_:.0f}, and the document "
                             f"says {g:.0f}")
            extra = float(added.group(1).replace(",", "").replace("+", "")) if added else 0.0
            if abs(g + extra - r) > 2:
                wrong.append(f"{g:.0f} plus {extra:+.0f} is {g+extra:.0f}, and "
                             f"the requirement is given as {r:.0f}")
    if p.get("measured_tdee_kcal") and mult:
        wrong.append("maintenance is measured for this person, and the document "
                     "still presents an activity multiplier as how it was "
                     "arrived at")
    ok(6, "no formula is set out that was not used", "; ".join(wrong))

    # 7 -- the per-unit table matches the foods the engine used
    used, drift = [], []
    for _, _, n, _ in coherence._every_serving(plan):
        if n not in used:
            used.append(n)
    for n in used:
        row = re.search(rf"^\| {re.escape(n)} \| ([^|]*)\|([^\n]*)$", doc, re.M)
        if not row:
            drift.append(f"{n} has no per-unit row")
            continue
        nums = [c.strip() for c in row.group(2).strip().strip("|").split("|")]
        for i, cell in enumerate(nums[:5]):
            if abs(float(cell) - foods[n]["per"][i]) > 1e-6:
                drift.append(f"{n} column {i} prints {cell}, engine has "
                             f"{foods[n]['per'][i]}")
    ok(7, "the per-unit table matches the engine", "; ".join(drift))

    # 7 -- every food used names a reference
    unsourced = [n for n in used if not nutrition.sources(foods[n], ing)]
    ok(8, "every food names a reference", "; ".join(unsourced))

    # 9 -- nothing BLOCKING. Advisory lines are a normal result and a document
    # may ship with them: the audit's own exit code says so, and checkdoc was
    # still failing any document whose plan raised a flag. That made every
    # advisory finding look like a defect in the document it was printed in.
    blocking = [k for k, _ in v if k in severity.BLOCKS]
    ok(9, "no blocking violations", "; ".join(blocking))
    advisory = [m for k, m in v if k in severity.ADVISES]
    if advisory and not blocking:
        print(f"   note: the plan raises {len(advisory)} advisory finding(s). "
              f"They do not fail this document. Run audit.py to read them.")
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--doc", required=True)
    ap.add_argument("--foods", default="data/foods-india-egg-dairy.json")
    ap.add_argument("--ingredients", default=audit.INGREDIENTS)
    ap.add_argument("--exercises", default="data/exercises-home-gym.json")
    ap.add_argument("--activities", default="data/activities.json")
    a = ap.parse_args()
    strip = lambda d: {k: x for k, x in d.items() if not k.startswith("_")}
    foods, ing = audit.load_foods(a.foods, a.ingredients)
    bad = check(open(a.doc).read(), audit.load(a.profile), audit.load(a.plan),
                foods, strip(audit.load(a.exercises)),
                strip(audit.load(a.activities)), ing)
    print(f"\n{'CLEAN' if not bad else 'PROBLEMS: ' + ', '.join(bad)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
