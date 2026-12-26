"""What a retirement plan is worth to a dentist-owner after paying for the staff.

Every result is in today's after-tax dollars for one year of contributions. It compares
two households that save the same cash. One opens the plan and still funds the IRAs it is
allowed to. The other opens no plan, funds the best IRAs it can, and invests the rest in a
taxable account. 2027 federal limits and brackets. Standard library only.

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
               simple50_base=4_000, simple60=5_250, credit_wage=110_000,
               ira=7_500, ira50=1_100, roth_catch_wage=150_000),
    2027: dict(deferral=25_500, total=75_000, pay_cap=375_000, simple=19_100,
               simple_base=17_500, catch50=8_500, catch60=11_750, simple50=3_850,
               simple50_base=4_000, simple60=5_250, credit_wage=110_000,
               ira=7_500, ira50=1_100, roth_catch_wage=155_000),
}  # fmt: skip

# Modified AGI ranges, same notices. "covered": the contributor has a plan at work.
# "spouse": only the contributor's spouse does. "roth": direct Roth IRA contributions.
IRA_RANGES = {
    (2026, "joint"): dict(covered=(129_000, 149_000), spouse=(242_000, 252_000), roth=(242_000, 252_000)),
    (2026, "single"): dict(covered=(81_000, 91_000), spouse=None, roth=(153_000, 168_000)),
    (2027, "joint"): dict(covered=(133_000, 153_000), spouse=(250_000, 260_000), roth=(250_000, 260_000)),
    (2027, "single"): dict(covered=(83_000, 93_000), spouse=None, roth=(158_000, 173_000)),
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
    `joining` is the share of staff pay that earns the full match. Staff money never
    depends on what the owner defers.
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
        total = deferral + own
        out[key] = dict(deferral=deferral, employer=own, owner=total, staff=staff_money,
                        per_dollar=staff_money / total if total else 0.0)  # fmt: skip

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
    add("sep", 0.0, employer(rate), rate * payroll)

    if staff == 0:
        rate = rate_for(min(room - lim["deferral"], spare, max(0.0, target - most)))
        k401("solo", employer(rate), 0.0)
        return out

    high = staff <= 25
    top = min(pay, (lim["simple"] if high else lim["simple_base"]) + catch_up(year, age, high))
    # Dollar-for-dollar match up to 3% of pay: each deferred dollar counts twice until then.
    full = 0.03 * pay
    deferral = min(top, target / 2 if target <= 2 * full else target - full)
    add("simple", deferral, min(full, deferral), full / pay * payroll * joining)
    # 2% of pay to every eligible employee, the owner included.
    own = 0.02 * min(pay, lim["pay_cap"])
    add("simple2", min(top, max(0.0, target - own)), own, 0.02 * payroll)

    # The 3% is owed to staff only. An owner is highly compensated and can take less.
    basic = min(employer(0.03), target)
    k401("safe", basic, 0.03)

    # 100% of the first 3% of pay deferred plus 50% of the next 2%.
    base = employer(0.04) / 0.04
    if target <= 0.06 * base:
        own = target / 2
    elif target <= 0.09 * base:
        own = 0.03 * base + (target - 0.06 * base) / 3
    else:
        own = 0.04 * base
    k401("match", own, 0.04, joining)

    wanted = min(room - lim["deferral"], spare, max(0.0, target - most))
    flat = max(0.03, rate_for(wanted))
    k401("flat", basic if flat == 0.03 else employer(flat), flat)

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
    k401("weighted", max(basic, min(wanted, cap)), gateway)
    return out


NO_FEE = ("sep", "simple", "simple2")
SHARE = {1: 1.0, 2: 1.0, 3: 0.75, 4: 0.50, 5: 0.25}


def credits(*, key, staff, payroll, staff_money, plan_cost, credit_year, joining=1.0):
    """IRC 45E startup and employer-contribution credits, if all staff earn the same."""
    if staff == 0 or staff > 100:
        return 0.0
    over = max(0, staff - 50)
    startup = 0.0
    if credit_year <= 3 and key not in NO_FEE:
        cap = max(500, min(250 * staff, 5_000))
        startup = min(plan_cost * (1.0 if over == 0 else 0.5), cap)
    contribution = 0.0
    if payroll / staff <= LIMITS[2027]["credit_wage"]:
        people = staff * (joining if key in ("simple", "match") else 1.0)
        if people > 0:
            # The $1,000 cap applies after the year's percentage (Form 8881, line 6c),
            # then the credit shrinks 2% for each employee over 50 (45E(f)(2)(B)).
            each = min(1_000.0, SHARE.get(credit_year, 0.0) * staff_money / people)
            contribution = people * each * max(0.0, 1 - 0.02 * over)
    return startup + contribution


def contribution_credit(pays, rate, credit_year, year):
    """The contribution credit person by person, for a contribution of `rate` of pay."""
    cap = LIMITS[year]["credit_wage"]
    return sum(min(1_000.0, SHARE[credit_year] * rate * p) for p in pays if p <= cap)


def uneven_pay(case, pays):
    """The five-year total when pay differs from person to person, for plans that give
    every employee the same percentage."""
    rows = table(case)
    assert abs(sum(pays) - case["payroll"]) < 1 and all(p <= 160_000 for p in pays)
    out = {}
    for key, rate in (("simple2", 0.02), ("safe", 0.03)):
        row, fee = rows[key], 0 if key in NO_FEE else PLAN_COST
        total = 0.0
        for y in range(1, 6):
            startup = credits(key=key, staff=len(pays), payroll=case["payroll"], staff_money=0.0,
                              plan_cost=fee, credit_year=y)  # fmt: skip
            credit = startup + contribution_credit(pays, rate, y, case["year"])
            total += advantage(case, row, key, plan_cost=fee, credit=credit, style=row["style"])[0]
        out[key] = dict(even=row["first_five"], uneven=round(total))
    return out


def saving_needed(case, key):
    """What the household must save a year, IRAs and the owner's plan money together, for a
    plan to match IRAs and a taxable account over its first five years with credits.

    The same dollars go in either way. With the plan, the household picks how to split them
    between the plan and whatever IRAs it still can use.
    """
    fee = 0 if key in NO_FEE else PLAN_COST
    terms = {k: case[k] for k in ("year", "entity", "pay", "age", "staff", "payroll")}

    def lead(total):
        without = net(case, ira_money=total)
        best = None
        for step in range(0, int(total) + 1, 250):
            row = plans(**terms, target=step)[key]
            if row["owner"] > total:
                continue
            for pretax in set(pretax_choices(key, row, case).values()):
                five = sum(
                    net(case, row, key, pretax=pretax, plan_cost=fee, ira_money=total - row["owner"],
                        credit=credits(key=key, staff=case["staff"], payroll=case["payroll"],
                                       staff_money=row["staff"], plan_cost=fee, credit_year=y))
                    - without for y in range(1, 6)
                )  # fmt: skip
                best = five if best is None else max(best, five)
        return best

    for total in range(5_000, 60_000, 500):
        value = lead(total)
        if value is not None and value >= 0:
            return total
    return None


def years_ahead(row):
    """Years until the yearly shortfalls add up to the five-year lead, or None if they never do."""
    if row["later"] >= 0 or row["first_five"] <= 0:
        return None
    return round(5 + row["first_five"] / -row["later"], 1)


def ira_choices(case, key, magi):
    """(deducted, Roth) IRA totals open to the household, with plan `key` or none.

    Above the Roth income limit this assumes a backdoor Roth, which needs no other
    pre-tax IRA money. A SEP or SIMPLE balance is pre-tax IRA money, so it rules that out
    for whoever holds it.
    """
    lim, joint = LIMITS[case["year"]], case.get("filing", "joint") == "joint"
    ranges = IRA_RANGES[case["year"], "joint" if joint else "single"]
    limit = lim["ira"] + (lim["ira50"] if case["age"] >= 50 else 0)
    in_plan = bool(case.get("spouse_pay"))  # the spouse works for the practice
    people = [(key is not None, key in NO_FEE)]
    if joint:
        people.append((bool(case.get("spouse_plan")) or (key is not None and in_plan),
                       key in NO_FEE and in_plan))  # fmt: skip

    def share(span):
        low, high = span
        return min(1.0, max(0.0, (high - magi) / (high - low)))

    totals = {(0.0, 0.0)}
    for i, (covered, blocked) in enumerate(people):
        partner = joint and people[1 - i][0]
        part = share(ranges["covered"]) if covered else share(ranges["spouse"]) if partner else 1.0
        direct = limit * share(ranges["roth"])
        options = {(0.0, direct if blocked else limit)}
        if part > 0:
            deducted = limit * part
            options.add((deducted, min(limit - deducted, direct)))
        totals = {(a + c, b + d) for a, b in totals for c, d in options}
    return totals


def pretax_choices(key, row, case):
    """How much of the owner's deferral is pre-tax, by choice. The rest is Roth.

    An owner whose W-2 pay is above the limit must make 401(k) catch-ups as Roth.
    IRC 414(v)(7) looks at the prior year's pay; this uses the current year's.
    """
    lim, d = LIMITS[case["year"]], row["deferral"]
    if key in NO_FEE:
        regular = min(d, lim["simple"] if case["staff"] <= 25 else lim["simple_base"])
        forced = False
    else:
        regular = min(d, lim["deferral"], lim["total"] - row["employer"])
        forced = case["entity"] != "sole" and case["pay"] > lim["roth_catch_wage"]
    out = {"roth": 0.0}
    if case["age"] >= 50 and d > regular:
        out["catchup_roth"] = regular
    if not (forced and "catchup_roth" in out):
        out["pretax"] = d
    return out


NOTHING = dict(deferral=0.0, employer=0.0, owner=0.0, staff=0.0)


def net(case, row=NOTHING, key=None, *, pretax=0.0, plan_cost=0.0, credit=0.0, offset=0.0,
        ira_money=float("inf")):  # fmt: skip
    """Value of a year of plan and IRA contributions over the same cash in a taxable account.

    Runs this year's return with and without them. Roth money is taxed now and tax-free
    later. Employer money is pre-tax. Staff money that replaces wages (`offset`) changes
    nothing else on the return. A credit reduces the deduction dollar for dollar. IRAs are
    funded up to their limits or `ira_money`, whichever is less.
    """
    years, sole, state = case["years"], case["entity"] == "sole", case.get("state", 0.0)
    other = case.get("other", 0.0) + case.get("spouse_pay", 0.0)
    # A sole proprietor's net earnings are both the pay a plan counts and the profit.
    profit = case["pay"] if sole else case["profit"]
    income = other + profit + (0.0 if sole else case["pay"])

    def tax(deferral=0.0, business=0.0, ira=0.0):
        """Federal tax plus a flat state rate on household income."""
        federal = federal_tax(
            case["pay"], profit - business, case["payroll"], case["year"], deferral,
            entity=case["entity"], filing=case.get("filing", "joint"), other=other - ira,
        )  # fmt: skip
        return federal + state * max(0.0, income - business - deferral - ira)

    cost = row["staff"] * (1 - offset) + plan_cost
    business = row["employer"] + cost - credit
    ratio = 1.07**years / growth(years, gains_tax=case["gains_tax"])
    best = None
    for deducted, roth in ira_choices(case, key, income - business - pretax):
        funded = min(1.0, ira_money / (deducted + roth)) if deducted + roth else 0.0
        deducted, roth = deducted * funded, roth * funded
        saved = tax() - tax(pretax, business, deducted) + credit
        given_up = row["owner"] + cost + deducted + roth - saved
        kept = row["owner"] + deducted + roth - case["later"] * (
            pretax + row["employer"] + deducted)  # fmt: skip
        value = kept * ratio - given_up
        best = value if best is None else max(best, value)
    return best


def baseline(case):
    """The household with no plan: the best IRAs it can fund, over a taxable account."""
    return dict(best=net(case))


CASES = {
    # Nets $200,000 before any plan, close to the ADA median for owner GPs ($199,140).
    "typical": dict(year=2027, entity="scorp", pay=150_000, profit=50_000, age=45, staff=5,
                    payroll=210_000, later=0.22, years=20, gains_tax=0.15),
    # Nets $500,000 and lands inside the 2027 joint QBI phase-in range.
    "high": dict(year=2027, entity="scorp", pay=200_000, profit=300_000, age=45, staff=6,
                 payroll=300_000, later=0.24, years=20, gains_tax=0.188),
}  # fmt: skip
PLAN_COST = 2_500
KEYS = ("simple2", "simple", "safe", "match", "flat", "weighted", "sep")


def add_spouse(row, key, case):
    """The spouse's own deferral and basic employer money, for a spouse already on payroll."""
    lim, pay = LIMITS[case["year"]], case["spouse_pay"]
    rate = {"simple2": 0.02, "match": 0.04, "sep": 0.0}.get(key, 0.03)
    limit = 0 if key == "sep" else lim["simple"] if key in NO_FEE else lim["deferral"]
    deferral, own = min(limit, pay), rate * pay
    return {**row, "deferral": row["deferral"] + deferral, "employer": row["employer"] + own,
            "owner": row["owner"] + deferral + own}  # fmt: skip


def advantage(case, row, key, *, plan_cost, credit=0.0, offset=0.0, style=None,
              ira_money=float("inf")):  # fmt: skip
    """The plan's edge over having no plan, and the pre-tax or Roth choice that gives it."""
    if case.get("spouse_pay"):
        # Under age 50 only, so every deferral is a regular one.
        amounts = {"roth": 0.0, "pretax": add_spouse(row, key, case)["deferral"]}
        row = add_spouse(row, key, case)
    else:
        amounts = pretax_choices(key, row, case)
    start = net(case, ira_money=ira_money)
    results = {
        s: net(case, row, key, pretax=a, plan_cost=plan_cost, credit=credit, offset=offset,
               ira_money=ira_money) - start
        for s, a in amounts.items() if style in (None, s)
    }  # fmt: skip
    best = max(results, key=results.get)
    return results[best], best


def table(case, target=10**9, *, joining=1.0, offset=0.0, plan_cost=PLAN_COST, **change):
    """Every plan for one owner. Deferrals are pre-tax or Roth, whichever is worth more
    after the credits end."""
    c = {**case, **change}
    rows = plans(year=c["year"], entity=c["entity"], pay=c["pay"], age=c["age"],
                 staff=c["staff"], payroll=c["payroll"], joining=joining, target=target)  # fmt: skip
    out = {}
    for key in KEYS:
        row = rows[key]
        fee = 0 if key in NO_FEE else plan_cost
        later, style = advantage(c, row, key, plan_cost=fee, offset=offset)
        res = {k: round(v, 4 if k == "per_dollar" else 0) for k, v in row.items()}
        res["style"] = style
        res["profit_used"] = round(row["employer"] + row["staff"] * (1 - offset) + fee)
        res["years"], res["credits"] = [], []
        for y in range(1, 6):
            cr = credits(key=key, staff=c["staff"], payroll=c["payroll"], joining=joining,
                         staff_money=row["staff"], plan_cost=fee, credit_year=y)  # fmt: skip
            res["credits"].append(round(cr))
            res["years"].append(round(advantage(c, row, key, plan_cost=fee, credit=cr,
                                                offset=offset, style=style)[0]))  # fmt: skip
        res["first_five"] = sum(res["years"])
        res["later"] = round(later)
        res["later_without_iras"] = round(advantage(c, row, key, plan_cost=fee, offset=offset,
                                                    ira_money=0.0)[0])  # fmt: skip

        # Share of the staff money that would have to replace pay for the owner to
        # break even once the credits end.
        def at(share, row=row, key=key, fee=fee, style=style):
            return advantage(c, row, key, plan_cost=fee, offset=share, style=style)[0]

        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if at(mid) < 0 else (lo, mid)
        res["break_even_offset"] = 0 if at(0) >= 0 else None if at(1) < 0 else round(hi, 3)
        out[key] = res
    return out


def sensitivity():
    """The yearly result once credits end, changing one thing at a time."""
    changes = {
        "as_shown": {},
        "years_10": dict(years=10),
        "years_30": dict(years=30),
        "later_12": dict(later=0.12),
        "later_32": dict(later=0.32),
        "fee_1400": dict(plan_cost=1_400),
        "fee_4100": dict(plan_cost=4_100),
        "offset_30": dict(offset=0.30),
        "joining_50": dict(joining=0.50),
        "joining_70": dict(joining=0.70),
        "spouse_plan": dict(spouse_plan=True),
        "spouse_pay_40k": dict(spouse_pay=40_000),
        "age_55": dict(age=55),
        "profit_200k": dict(profit=200_000),
        "profit_400k": dict(profit=400_000),
        "profit_600k": dict(profit=600_000),
        "profit_900k": dict(profit=900_000),
    }
    return {
        name: {k: {p: r["later"] for p, r in table(case, **change).items()}
               for k, change in changes.items()}
        for name, case in CASES.items()
    }  # fmt: skip


def iras_given_up(case):
    """What a plan costs the household in IRA value, by kind of plan."""
    start = net(case)
    return dict(best_without_plan=round(start), with_401k=round(net(case, key="safe")),
                with_simple=round(net(case, key="simple2")))  # fmt: skip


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
    rich = dict(year=2027, entity="scorp", pay=200_000, staff=6, payroll=300_000)
    grid = [
        dict(rich, age=45, joining=1.0, target=50_000),
        dict(rich, age=45, joining=0.67, target=10**9),
        dict(year=2027, entity="scorp", pay=150_000, age=52, staff=5, payroll=210_000, joining=0.8, target=10**9),
        dict(year=2026, entity="sole", pay=180_000, age=61, staff=4, payroll=170_000, joining=1.0, target=60_000),
        dict(year=2027, entity="sole", pay=500_000, age=40, staff=30, payroll=1_500_000, joining=1.0, target=10**9),
        dict(year=2027, entity="scorp", pay=450_000, age=66, staff=60, payroll=3_000_000, joining=0.5, target=10**9),
        dict(year=2027, entity="scorp", pay=120_000, age=38, staff=0, payroll=0, joining=1.0, target=10**9),
        dict(year=2026, entity="sole", pay=150_000, age=55, staff=0, payroll=0, joining=1.0, target=10**9),
        dict(year=2027, entity="scorp", pay=20_000, age=30, staff=0, payroll=0, joining=1.0, target=10**9),
        dict(rich, age=45, joining=1.0, target=20_000),
        dict(year=2027, entity="sole", pay=40_000, age=45, staff=3, payroll=90_000, joining=1.0, target=10**9),
        dict(year=2027, entity="sole", pay=30_000, age=55, staff=0, payroll=0, joining=1.0, target=10**9),
        dict(rich, age=45, joining=1.0, target=0),
        dict(rich, age=45, joining=0.5, target=5_000),
        dict(rich, age=45, joining=1.0, target=10_000),
        dict(rich, age=45, joining=1.0, target=16_000),
        dict(rich, age=55, joining=1.0, target=10**9),
        dict(rich, age=61, joining=1.0, target=10**9),
        dict(year=2027, entity="sole", pay=140_000, age=45, staff=3, payroll=120_000, joining=1.0, target=8_000),
        dict(year=2026, entity="scorp", pay=155_000, age=58, staff=4, payroll=170_000, joining=1.0, target=10**9),
    ]  # fmt: skip
    settings = [
        dict(filing="joint", profit=300_000, other=0, state=0.0, spouse_plan=False),
        dict(filing="joint", profit=600_000, other=90_000, state=0.05, spouse_plan=True),
        dict(filing="single", profit=80_000, other=0, state=0.093, spouse_plan=False),
        dict(filing="joint", profit=60_000, other=0, state=0.0, spouse_plan=False),
        dict(filing="joint", profit=45_000, other=50_000, state=0.05, spouse_plan=True),
        dict(filing="single", profit=10_000, other=0, state=0.0, spouse_plan=False),
    ]
    money = dict(later=0.24, years=20, gains_tax=0.15)
    offset = 0.25
    out = []
    for i, g in enumerate(grid):
        # Every owner is run in two of the households.
        for extra in (settings[i % 6], settings[(i + 3) % 6]):
            case = {**g, **extra, **money}
            res = {}
            for key, row in plans(**g).items():
                fee = 0 if key in NO_FEE else PLAN_COST
                entry = {k: round(row[k], 4) for k in ("deferral", "employer", "owner", "staff")}
                later, style = advantage(case, row, key, plan_cost=fee, offset=offset)
                entry["style"], entry["later"], entry["years"] = style, round(later, 4), []
                for y in range(1, 6):
                    cr = credits(key=key, staff=g["staff"], payroll=g["payroll"],
                                 joining=g["joining"], staff_money=row["staff"],
                                 plan_cost=fee, credit_year=y)  # fmt: skip
                    v, _ = advantage(case, row, key, plan_cost=fee, credit=cr, offset=offset,
                                     style=style)  # fmt: skip
                    entry["years"].append(round(v, 4))
                res[key] = entry
            out.append(dict(inputs={**g, **extra}, money=money, offset=offset,
                            plan_cost=PLAN_COST, plans=res))  # fmt: skip
    return out


def main():
    uneven = [115_000, 35_000, 25_000, 20_000, 15_000]
    result = dict(
        assumptions=dict(return_=0.07, dividend=0.015, plan_cost=PLAN_COST, cases=CASES),
        typical=table(CASES["typical"]),
        high=table(CASES["high"]),
        years_ahead={n: {k: years_ahead(r) for k, r in table(c).items()}
                     for n, c in CASES.items()},
        iras={k: iras_given_up(c) for k, c in CASES.items()},
        sensitivity=sensitivity(),
        roth_simple={
            k: round(net(CASES["typical"], r, k, pretax=r["deferral"]) - net(CASES["typical"]))
            for k, r in plans(**{f: CASES["typical"][f] for f in
                                 ("year", "entity", "pay", "age", "staff", "payroll")}).items()
            if k in ("simple", "simple2")
        },
        uneven_credit=dict(
            pays=uneven,
            equal=round(contribution_credit([sum(uneven) / 5] * 5, 0.03, 1, 2027)),
            uneven=round(contribution_credit(uneven, 0.03, 1, 2027)),
            first_five=uneven_pay(CASES["typical"], uneven),
        ),
        saving_needed={n: {k: saving_needed(c, k) for k in ("simple2", "safe")}
                       for n, c in CASES.items()},
        marginal={str(y): marginal(y) for y in (2026, 2027)},
        needed_pay={str(y): needed_pay(y) for y in (2026, 2027)},
        calculator=calculator_cases(),
    )  # fmt: skip
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1) + "\n")

    for name in CASES:
        print(f"\n{name}: after credits end; IRAs {result['iras'][name]}")
        print(f"{'':10}{'owner':>9}{'staff':>9}{'per $':>7}{'year 1':>9}{'first 5':>9}{'later':>9}"
              f"{'no IRAs':>9}{'BE offset':>10}{'profit used':>12}  deferral")  # fmt: skip
        for key, r in result[name].items():
            print(f"{key:10}{r['owner']:9,.0f}{r['staff']:9,.0f}{r['per_dollar']:7.2f}"
                  f"{r['years'][0]:9,.0f}{r['first_five']:9,.0f}{r['later']:9,.0f}"
                  f"{r['later_without_iras']:9,.0f}{str(r['break_even_offset']):>10}"
                  f"{r['profit_used']:12,.0f}  {r['style']}")  # fmt: skip
        for change, r in result["sensitivity"][name].items():
            print(f"  {change:16}" + "".join(f"{k} {v:>8,}  " for k, v in r.items()))
    print("\npre-tax SIMPLE, typical", result["roth_simple"], "credit", result["uneven_credit"])
    print("saving needed", result["saving_needed"], "years ahead", result["years_ahead"])
    print("marginal", json.dumps(result["marginal"]["2027"]))
    print("needed pay", result["needed_pay"])


if __name__ == "__main__":
    main()
