"""Share-class cost grid for The Growth Fund of America (stdlib only).

Supports https://summitward.com/learn/mutual-fund-share-classes.

Reads data/fees.json (fee table, sales-charge schedule and Class C terms
copied from the fund's SEC-filed prospectus) and prints:

1. Class C minus Class A, what you keep after selling, by purchase amount and
   years held, at 4%, 7% and 10% returns before fees.
2. The first holding period at which Class A pulls ahead of Class C.
3. A, C, F-2 with a 1% advisory fee, and F-3 at selected horizons.
4. A check that the model reproduces the prospectus fee-table example.

Conventions: one purchase, annual compounding at (1 + r - expense - outside
fee), Class C pays the Class A expense from year 9 on (the model's stand-in
for conversion in the month of the eighth anniversary), the Class C CDSC
applies to a sale at the end of year 1, on the lesser of cost and value.
No taxes.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FEES = json.loads((HERE / "data" / "fees.json").read_text())

EXP = {k: v / 100 for k, v in FEES["total_annual_expense_pct"].items()}
TIERS = [(t["min_amount"], t["load_pct"] / 100) for t in FEES["class_a_sales_charge"]]
CONVERT = FEES["class_c_converts_after_years"]
CDSC_C = FEES["class_c_cdsc_pct"] / 100


def front_load(amount):
    load = 0.0
    for lo, pct in sorted(TIERS):
        if amount >= lo:
            load = pct
    return load


def keep(amount, cls, r, years, outside_fee=0.0, convert=CONVERT):
    if cls == "A":
        w = amount * (1 - front_load(amount))
    else:
        w = amount
    for y in range(1, years + 1):
        if cls == "C":
            exp = EXP["A"] if (convert is not None and y > convert) else EXP["C"]
        else:
            exp = EXP[cls]
        w *= 1 + r - exp - outside_fee
    if cls == "C" and years <= 1:
        w -= CDSC_C * min(amount, w)
    return w


def first_year_a_ahead(amount, r, convert=CONVERT, max_years=50):
    for y in range(1, max_years + 1):
        if keep(amount, "A", r, y) >= keep(amount, "C", r, y, convert=convert):
            return y
    return None


AMOUNTS = [10_000, 30_000, 75_000, 150_000, 300_000, 500_000]
HORIZONS = [1, 3, 5, 8, 10, 20, 30]


def section1():
    print("1. Class C relative to Class A after selling (C / A - 1)")
    for r in (0.04, 0.07, 0.10):
        print(f"   return before fees {r:.0%}")
        print("   amount     A load " + "".join(f"{h:>8}y" for h in HORIZONS))
        for a in AMOUNTS:
            cells = "".join(
                f"{(keep(a, 'C', r, h) / keep(a, 'A', r, h) - 1) * 100:+8.2f}%"
                for h in HORIZONS
            )
            print(f"   ${a:>8,} {front_load(a) * 100:5.2f}%  {cells}")
    print()


def section2():
    print("2. First holding period at which Class A keeps at least as much as Class C")
    print("   amount     A load   r=4%   r=7%  r=10%   (C never converts, r=7%)")
    for a in AMOUNTS:
        ys = [first_year_a_ahead(a, r) for r in (0.04, 0.07, 0.10)]
        never = first_year_a_ahead(a, 0.07, convert=None)
        fmt = lambda y: "never" if y is None else str(y)
        print(
            f"   ${a:>8,} {front_load(a) * 100:5.2f}%  "
            + "".join(f"{fmt(y):>7}" for y in ys)
            + f"   {fmt(never):>7}"
        )
    print()


def section3():
    print("3. What $10,000 and $100,000 keep at 7%, by class")
    for a in (10_000, 100_000):
        print(f"   ${a:,}")
        print("   years        A          C     F-2+1%        F-3")
        for h in (5, 10, 20, 30):
            row = [
                keep(a, "A", 0.07, h),
                keep(a, "C", 0.07, h),
                keep(a, "F2", 0.07, h, outside_fee=0.01),
                keep(a, "F3", 0.07, h),
            ]
            print(f"   {h:>5} " + "".join(f"{v:>11,.0f}" for v in row))
    print()


def fees_paid(amount, cls, r, years, convert=CONVERT):
    """Fees as the SEC example counts them: load, each year's expense on the
    average of the year's starting and ending balance, and any CDSC."""
    load = front_load(amount) if cls == "A" else 0.0
    bal = amount * (1 - load)
    paid = amount * load
    for y in range(1, years + 1):
        if cls == "C":
            exp = EXP["A"] if (convert is not None and y > convert) else EXP["C"]
        else:
            exp = EXP[cls]
        end = bal * (1 + r - exp)
        paid += exp * (bal + end) / 2
        bal = end
    if cls == "C" and years <= 1:
        paid += CDSC_C * min(amount, bal)
    return paid


def section4():
    """The prospectus fee-table example: $10,000, 5% a year, costs over 1/3/5/10 years."""
    ex = FEES["prospectus_example"]["costs"]
    print("4. Prospectus example ($10,000 at 5%): printed vs this model")
    ok = True
    for cls in ("A", "C", "F2", "F3"):
        model = [round(fees_paid(10_000, cls, 0.05, h)) for h in (1, 3, 5, 10)]
        ok &= model == ex[cls]
        print(f"   {cls:<3} printed {ex[cls]}  model {model}")
    no_conv = round(fees_paid(10_000, "C", 0.05, 10, convert=None))
    print(f"   all match: {ok}; Class C 10-year cost if it never converted: ${no_conv:,}")
    print()


if __name__ == "__main__":
    print(f"Fees: {FEES['source']['document']} ({FEES['source']['date']})")
    print(f"Total annual expenses: {FEES['total_annual_expense_pct']}")
    print()
    section1()
    section2()
    section3()
    section4()
