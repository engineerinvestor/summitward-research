"""What a retirement plan is worth to a dentist-owner after paying for the staff.

Every amount is "in today's after-tax dollars": the value of one year's contribution
to the owner, minus the after-tax cash given up for it, compared with investing that
same cash in a taxable account. 2027 federal limits and brackets. Standard library only.

    python3 dentist-retirement-plans/analyze.py
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "output" / "analysis.json"

# IRS Notice 2025-67 (2026) and Notice 2026-66 (2027); IRC 45E as indexed there.
LIMITS = {
    2026: dict(deferral=24_500, total=72_000, pay_cap=360_000, simple=18_100,
               simple_base=17_000, catch50=8_000, catch60=11_250, simple50=3_850,
               simple50_base=4_000, simple60=5_250, credit_wage=110_000),
    2027: dict(deferral=25_500, total=75_000, pay_cap=375_000, simple=19_100,
               simple_base=17_500, catch50=8_500, catch60=11_750, simple50=3_850,
               simple50_base=4_000, simple60=5_250, credit_wage=110_000),
}  # fmt: skip

# Brackets and standard deduction: Rev. Proc. 2025-32 as amended (2026) and Rev. Proc.
# 2026-35 (2027). QBI phase-in ranges: sec. 4.26 (2026), .28 (2027).
TAX = {
    (2026, "joint"): dict(
        brackets=[(0, 0.10), (24_800, 0.12), (100_800, 0.22), (211_400, 0.24),
                  (403_550, 0.32), (512_450, 0.35), (768_700, 0.37)],
        std=32_200, qbi=(403_500, 553_500)),
    (2026, "single"): dict(
        brackets=[(0, 0.10), (12_400, 0.12), (50_400, 0.22), (105_700, 0.24),
                  (201_775, 0.32), (256_225, 0.35), (640_600, 0.37)],
        std=16_100, qbi=(201_750, 276_750)),
    (2027, "joint"): dict(
        brackets=[(0, 0.10), (25_600, 0.12), (104_050, 0.22), (218_250, 0.24),
                  (416_650, 0.32), (529_100, 0.35), (793_650, 0.37)],
        std=33_200, qbi=(416_600, 566_600)),
    (2027, "single"): dict(
        brackets=[(0, 0.10), (12_800, 0.12), (52_025, 0.22), (109_125, 0.24),
                  (208_325, 0.32), (264_550, 0.35), (661_375, 0.37)],
        std=16_600, qbi=(208_300, 283_300)),
}  # fmt: skip


def income_tax(taxable, table):
    b = table["brackets"]
    tax = 0.0
    for i, (floor, rate) in enumerate(b):
        top = b[i + 1][0] if i + 1 < len(b) else float("inf")
        tax += max(0.0, min(taxable, top) - floor) * rate
    return tax


def federal_tax(pay, profit, staff_wages, year, deferral=0.0, *, entity="scorp",
                filing="joint", other=0.0):  # fmt: skip
    """Federal income tax of a dentist-owner taking the standard deduction.

    S corporation: W-2 pay plus pass-through profit; the owner's deferral lowers pay.
    Sole proprietor: `pay` is ignored, profit is net earnings after half of
    self-employment tax, and the owner's deferral lowers that business income too
    (Reg. 1.199A-3(b)(1)(vi)).
    """
    t = TAX[year, filing]
    if entity == "sole":
        wages, profit = 0.0, profit - deferral
        business_wages = staff_wages
    else:
        wages, business_wages = pay - deferral, pay + staff_wages
    before = max(0.0, wages + profit + other - t["std"])
    low, high = t["qbi"]
    # Specified service business: the counted share falls to zero across the range.
    kept = 1.0 if before <= low else max(0.0, 1 - (before - low) / (high - low))
    full = 0.20 * max(0.0, profit) * kept
    wage_limit = 0.50 * business_wages * kept
    if before <= low:
        qbi = full
    elif before < high:
        qbi = full - max(0.0, full - wage_limit) * (before - low) / (high - low)
    else:
        qbi = 0.0
    qbi = min(qbi, 0.20 * before)
    return income_tax(before - qbi, t)


def growth(years, rate=0.07, dividend=0.015, gains_tax=0.15):
    """After-tax value of $1 invested in a taxable account and sold at the end."""
    value = basis = 1.0
    for _ in range(years):
        paid = value * dividend * (1 - gains_tax)
        value = value * (1 + rate - dividend) + paid
        basis += paid
    return value - gains_tax * (value - basis)


def catch_up(year, age, simple_high=None):
    lim = LIMITS[year]
    if age < 50:
        return 0
    if simple_high is None:
        return lim["catch60"] if 60 <= age <= 63 else lim["catch50"]
    if 60 <= age <= 63:
        return lim["simple60"]
    return lim["simple50"] if simple_high else lim["simple50_base"]


def plans(*, year, entity, pay, age, staff, payroll, joining=1.0, target=10**9):
    """Owner savings and staff contributions under each design, up to a target.

    `pay` is W-2 pay for an S corporation, or net self-employment earnings after half
    of the self-employment tax (and after staff contributions) for a sole proprietor.
    """
    lim = LIMITS[year]
    sole = entity == "sole"

    def employer(rate):
        """Employer contribution for the owner at a plan rate of `rate`."""
        base = min(pay / (1 + rate), lim["pay_cap"]) if sole else min(pay, lim["pay_cap"])
        return rate * base

    def rate_for(amount):
        """Plan rate that gives the owner `amount`, at most 25%."""
        cap = lim["pay_cap"]
        if amount <= 0:
            return 0.0
        rate = amount / min(pay, cap)
        if sole:
            rate = amount / (pay - amount) if amount < pay else 1.0
            if pay / (1 + rate) > cap:
                rate = amount / cap
        return min(rate, 0.25)

    out = {}

    def add(key, deferral, own, staff_money):
        out[key] = dict(deferral=deferral, employer=own, owner=deferral + own,
                        staff=staff_money, per_dollar=staff_money / (deferral + own))  # fmt: skip

    catch = catch_up(year, age)
    room = lim["total"]
    most = lim["deferral"] + catch

    # Employer money worth adding once the owner's deferrals are made.
    spare = max(0.0, pay - lim["deferral"]) / (2 if sole else 1)

    def k401(key, own, staff_rate, share=1.0):
        own = min(own, room)
        # Total additions stop at 100% of pay, which for a sole proprietor is net of the
        # employer contribution. Catch-up money sits outside both 415(c) limits.
        earned = pay - own if sole else pay
        deferral = min(most, room + catch - own, max(0.0, min(earned, earned - own + catch)),
                       max(0.0, target - own))  # fmt: skip
        add(key, deferral, own, staff_rate * payroll * share)

    # SEP: one rate for everyone, no deferrals.
    rate = rate_for(min(target, room))
    own = employer(rate)
    add("sep", 0.0, own, rate * payroll)

    if staff == 0:
        rate = rate_for(min(room - lim["deferral"], spare, max(0.0, target - most)))
        k401("solo", employer(rate), 0.0)
        return out

    high = staff <= 25
    top = (lim["simple"] if high else lim["simple_base"]) + catch_up(year, age, high)
    match = 0.03 * pay
    deferral = min(top, pay, max(0.0, target - match))
    add("simple", deferral, min(match, deferral), min(match, deferral) / pay * payroll * joining)

    k401("safe", employer(0.03), 0.03)
    k401("match", employer(0.04), 0.04, joining)

    wanted = min(room - lim["deferral"], spare, max(0.0, target - most))
    flat = max(0.03, rate_for(wanted))
    k401("flat", employer(flat), flat)

    # New comparability: staff get the lesser of 5% or a third of the owner's rate, and
    # never less than the 3% safe harbor money. The 25% deduction limit applies to all
    # participants' pay together, so the owner's own rate can be higher than 25%.
    # Whether the design passes nondiscrimination testing is a separate question.
    base = min(pay - wanted, lim["pay_cap"]) if sole else min(pay, lim["pay_cap"])
    owner_rate = wanted / base if base > 0 else 0.25
    gateway = max(0.03, min(0.05, owner_rate / 3))
    cap = 0.25 * (lim["pay_cap"] + payroll) - gateway * payroll
    if sole:
        cap = min(cap, (0.25 * (pay + payroll) - gateway * payroll) / 1.25)
    else:
        cap = min(cap, 0.25 * (pay + payroll) - gateway * payroll)
    k401("weighted", max(employer(0.03), min(wanted, cap)), gateway)
    return out


def credits(*, key, staff, payroll, staff_money, plan_cost, credit_year, joining=1.0):
    """IRC 45E startup and employer-contribution credits, staff only."""
    if staff == 0 or staff > 100:
        return 0.0
    over = max(0, staff - 50)
    startup = 0.0
    if credit_year <= 3 and key not in ("sep", "simple"):
        cap = max(500, min(250 * staff, 5_000))
        startup = min(plan_cost * (1.0 if over == 0 else 0.5), cap)
    share = {1: 1.0, 2: 1.0, 3: 0.75, 4: 0.50, 5: 0.25}.get(credit_year, 0.0)
    contribution = 0.0
    if payroll / staff <= LIMITS[2027]["credit_wage"]:
        people = staff * (joining if key in ("simple", "match") else 1.0)
        if people > 0:
            # The $1,000 cap applies after the year's percentage (Form 8881, line 6c),
            # then the credit shrinks 2% for each employee over 50 (45E(f)(2)(B)).
            each = min(1_000.0, share * staff_money / people)
            contribution = people * each * max(0.0, 1 - 0.02 * over)
    return startup + contribution


def exact_value(row, case, *, plan_cost, credit, offset):
    """Value of one year's contributions, with this year's return computed both ways.

    With `roth`, the owner's own deferral is taxed now and tax-free later. Employer money
    stays pre-tax.
    """
    years, gains = case["years"], case["gains_tax"]
    sole, state = case["entity"] == "sole", case.get("state", 0.0)
    pretax = 0.0 if case.get("roth") else row["deferral"]
    # A sole proprietor's net earnings are both the pay a plan counts and the profit.
    profit = case["pay"] if sole else case["profit"]

    def tax(deferral=0.0, deducted=0.0):
        """Federal tax plus a flat state rate on household income."""
        federal = federal_tax(
            case["pay"], profit - deducted, case["payroll"], case["year"], deferral,
            entity=case["entity"], filing=case.get("filing", "joint"),
            other=case.get("other", 0.0),
        )  # fmt: skip
        income = case.get("other", 0.0) + profit - deducted - deferral
        return federal + state * max(0.0, income if sole else income + case["pay"])

    # Staff money that replaces wages changes nothing else on the return. A credit
    # reduces the deduction dollar for dollar.
    base = tax()
    cost = row["staff"] * (1 - offset) + plan_cost
    with_plan = tax(pretax, row["employer"] + cost - credit) - credit
    given_up = row["owner"] + cost - (base - with_plan)
    owner_only = row["owner"] - (base - tax(pretax, row["employer"]))
    kept = row["owner"] - case["later"] * (pretax + row["employer"])
    worth = kept * 1.07**years / growth(years, gains_tax=gains)
    return dict(
        rate=(base - with_plan - credit) / (pretax + row["employer"] + cost - credit),
        tax_break=worth - owner_only,
        cost=given_up - owner_only,
        net=worth - given_up,
        profit_used=row["employer"] + cost,
    )


CASES = {
    # Nets $200,000 before any plan, close to the ADA median for owner GPs ($199,140).
    "typical": dict(year=2027, entity="scorp", pay=150_000, profit=50_000, age=45, staff=5,
                    payroll=210_000, later=0.22, years=20, gains_tax=0.15),
    # Nets $500,000 and lands inside the 2027 joint QBI phase-in range.
    "high": dict(year=2027, entity="scorp", pay=200_000, profit=300_000, age=45, staff=6,
                 payroll=300_000, later=0.24, years=20, gains_tax=0.188),
}  # fmt: skip
PLAN_COST = 2_500
KEYS = ("simple", "safe", "match", "flat", "weighted", "sep")


def table(case, target, *, joining=1.0, offset=0.0, roth=None, **change):
    """Every plan for one owner. The owner's deferral is pre-tax or Roth, whichever is
    worth more after the credits end, unless `roth` fixes it."""
    c = {**case, **change}
    rows = plans(year=c["year"], entity=c["entity"], pay=c["pay"], age=c["age"],
                 staff=c["staff"], payroll=c["payroll"], joining=joining, target=target)  # fmt: skip
    out = {}
    for key in KEYS:
        row = rows[key]
        fee = 0 if key in ("sep", "simple") else PLAN_COST

        def value(credit=0.0, offset=offset, roth=roth, row=row, fee=fee):
            return exact_value(row, {**c, "roth": roth}, plan_cost=fee, credit=credit,
                               offset=offset)  # fmt: skip

        better = roth
        if roth is None:
            better = value(roth=True)["net"] > value(roth=False)["net"]
        res = {k: round(v, 4 if k == "per_dollar" else 0) for k, v in row.items()}
        res["roth"] = better
        for y in range(1, 7):
            cr = credits(key=key, staff=c["staff"], payroll=c["payroll"], joining=joining,
                         staff_money=row["staff"], plan_cost=fee, credit_year=y)  # fmt: skip
            v = value(cr, roth=better)
            res[f"year{y}"] = {k: round(x, 4 if k == "rate" else 0) for k, x in v.items()}
            res[f"year{y}"]["credit"] = round(cr)
        # Share of the staff money that would have to replace pay for the owner to
        # break even once the credits end.
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if value(offset=mid, roth=better)["net"] < 0 else (lo, mid)
        if value(offset=0, roth=better)["net"] >= 0:
            res["break_even_offset"] = 0
        elif value(offset=1, roth=better)["net"] < 0:
            res["break_even_offset"] = None
        else:
            res["break_even_offset"] = round(hi, 3)
        out[key] = res
    return out


def marginal(year):
    """Federal income tax saved by the next $1,000 of pre-tax contribution."""
    out = []
    for profit in (100_000, 300_000, 600_000):
        base = federal_tax(200_000, profit, 300_000, year)
        out.append(dict(
            profit=profit,
            taxable_before_qbi=200_000 + profit - TAX[year, "joint"]["std"],
            deferral=round(base - federal_tax(200_000, profit, 300_000, year, 1_000), 2),
            employer=round(base - federal_tax(200_000, profit - 1_000, 300_000, year), 2),
        ))  # fmt: skip
    return out


def needed_pay(year):
    """Smallest pay that reaches the full 415(c) limit under age 50, no staff."""
    lim = LIMITS[year]
    k = (lim["total"] - lim["deferral"]) / 0.25
    s = lim["total"] / 0.25
    return dict(solo_w2=k, sep_w2=s, solo_self_employed=k * 1.25, sep_self_employed=s * 1.25)


def calculator_cases():
    """Inputs and outputs the site's calculator must reproduce."""
    grid = [
        dict(year=2027, entity="scorp", pay=200_000, age=45, staff=6, payroll=300_000, joining=1.0, target=50_000),
        dict(year=2027, entity="scorp", pay=200_000, age=45, staff=6, payroll=300_000, joining=0.67, target=10**9),
        dict(year=2027, entity="scorp", pay=150_000, age=52, staff=5, payroll=210_000, joining=0.8, target=10**9),
        dict(year=2026, entity="sole", pay=180_000, age=61, staff=4, payroll=170_000, joining=1.0, target=60_000),
        dict(year=2027, entity="sole", pay=500_000, age=40, staff=30, payroll=1_500_000, joining=1.0, target=10**9),
        dict(year=2027, entity="scorp", pay=450_000, age=66, staff=60, payroll=3_000_000, joining=0.5, target=10**9),
        dict(year=2027, entity="scorp", pay=120_000, age=38, staff=0, payroll=0, joining=1.0, target=10**9),
        dict(year=2026, entity="sole", pay=150_000, age=55, staff=0, payroll=0, joining=1.0, target=10**9),
        dict(year=2027, entity="scorp", pay=20_000, age=30, staff=0, payroll=0, joining=1.0, target=10**9),
        dict(year=2027, entity="scorp", pay=200_000, age=45, staff=6, payroll=300_000, joining=1.0, target=20_000),
        dict(year=2027, entity="sole", pay=40_000, age=45, staff=3, payroll=90_000, joining=1.0, target=10**9),
        dict(year=2027, entity="sole", pay=30_000, age=55, staff=0, payroll=0, joining=1.0, target=10**9),
    ]  # fmt: skip
    settings = [
        dict(filing="joint", profit=300_000, other=0, state=0.0),
        dict(filing="joint", profit=600_000, other=90_000, state=0.05),
        dict(filing="single", profit=80_000, other=0, state=0.093),
    ]
    money = dict(later=0.24, years=20, gains_tax=0.15)
    offset = 0.25
    out = []
    for i, g in enumerate(grid):
        extra = settings[i % len(settings)]
        rows = plans(**g)
        case = {**g, **extra, **money}
        res = {}
        for key, row in rows.items():
            fee = 0 if key in ("sep", "simple") else PLAN_COST
            entry = {k: round(row[k], 4) for k in ("deferral", "employer", "owner", "staff")}
            case["roth"] = max((False, True), key=lambda r: exact_value(
                row, {**case, "roth": r}, plan_cost=fee, credit=0, offset=offset)["net"])  # fmt: skip
            entry["roth"] = case["roth"]
            for y in (1, 6):
                cr = credits(key=key, staff=g["staff"], payroll=g["payroll"], joining=g["joining"],
                             staff_money=row["staff"], plan_cost=fee, credit_year=y)  # fmt: skip
                v = exact_value(row, case, plan_cost=fee, credit=cr, offset=offset)
                entry[f"net{y}"] = round(v["net"], 4)
                entry[f"credit{y}"] = round(cr, 4)
                entry["tax_break"] = round(v["tax_break"], 4)
            res[key] = entry
        out.append(dict(inputs={**g, **extra}, money=money, offset=offset,
                        plan_cost=PLAN_COST, plans=res))  # fmt: skip
    return out


def main():
    result = dict(
        assumptions=dict(return_=0.07, dividend=0.015, plan_cost=PLAN_COST, cases=CASES),
        typical=dict(max=table(CASES["typical"], 10**9)),
        high=dict(
            to_50k=table(CASES["high"], 50_000),
            max=table(CASES["high"], 10**9),
        ),
        sensitivity=dict(
            typical_12_later=table(CASES["typical"], 10**9, later=0.12),
            typical_pretax=table(CASES["typical"], 10**9, roth=False),
            typical_offset_30=table(CASES["typical"], 10**9, offset=0.30),
            typical_67_join=table(CASES["typical"], 10**9, joining=0.67),
            high_offset_30=table(CASES["high"], 10**9, offset=0.30),
            high_32_later=table(CASES["high"], 10**9, later=0.32),
        ),
        marginal={str(y): marginal(y) for y in (2026, 2027)},
        needed_pay={str(y): needed_pay(y) for y in (2026, 2027)},
        calculator=calculator_cases(),
    )
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1) + "\n")

    def show(title, t):
        print(f"\n{title}")
        print(f"{'':10}{'owner':>9}{'staff':>9}{'per $':>7}{'rate':>7}{'tax break':>11}"
              f"{'cost':>9}{'net yr6+':>10}{'net yr1':>9}{'profit used':>12}{'BE offset':>10}{'deferral':>10}")  # fmt: skip
        for key, r in t.items():
            y, z = r["year6"], r["year1"]
            print(f"{key:10}{r['owner']:9,.0f}{r['staff']:9,.0f}{r['per_dollar']:7.2f}"
                  f"{y['rate']:7.1%}{y['tax_break']:11,.0f}{y['cost']:9,.0f}{y['net']:10,.0f}"
                  f"{z['net']:9,.0f}{y['profit_used']:12,.0f}{str(r['break_even_offset']):>10}"
                  f"{'Roth' if r['roth'] else 'pre-tax':>10}")  # fmt: skip

    show("Typical owner, up to each plan's limit", result["typical"]["max"])
    show("High earner, target $50,000", result["high"]["to_50k"])
    show("High earner, up to each plan's limit", result["high"]["max"])
    for name, t in result["sensitivity"].items():
        show(name, t)
    print("\nmarginal", json.dumps(result["marginal"], indent=1))
    print("needed pay", result["needed_pay"])


if __name__ == "__main__":
    main()
