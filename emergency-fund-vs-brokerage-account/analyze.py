"""Numbers behind https://summitward.com/learn/emergency-fund-vs-brokerage-account.

The question: if your pay stops, how large does a taxable stock account have to be
before it can do the job of an emergency fund?

Units. Everything is in months of spending: essential monthly spending less any
income that would continue, in today's dollars. Returns are monthly, after
inflation (CPI-U). A month's spending is taken out at the start of the month, then
the rest earns that month's return. Taxes on selling enter as a flat share of each
sale. Nobody adds money after today, and nothing is borrowed.

The test. "Today" is the start of any month in the sample. The job loss comes 0 to
24 months later, and then pay is zero for a set number of months.

1. The portfolio needed today to get through, for the worst start, by market.
2. The same by month of job loss, for the chart.
3. The same total wealth split between stocks and T-bills.
4. How much of the stock a year (or two) without pay uses up.
5. What a cash reserve did to wealth over the following years.
6. Whether people lose jobs when stocks are down.
7. Test cases for the calculator on the page.

Standard library only. Writes output/emergency-fund-vs-brokerage-account.json and
output/income-loss-returns.json, identical to the files in web/src/data/ in the site
repo. jst_check.py writes output/jst.json separately, and this script copies it in.

Usage: python3 analyze.py
"""

from __future__ import annotations

import csv
import json
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "output"

MAX_DELAY = 24  # months from today to the job loss
TAX_SHARE = 0.075  # half of each sale is gain, taxed at 15%
MONTHS_OUT = (6, 12, 18, 24, 36)
POSTWAR = 194601


# data ------------------------------------------------------------------------
def month_back(ym: int) -> int:
    return ym - 1 if ym % 100 > 1 else ym - 89


def load_bls() -> dict[str, dict[int, float]]:
    out: dict[str, dict[int, float]] = {}
    with open(DATA / "bls.csv") as f:
        for row in csv.DictReader(f):
            for k, v in row.items():
                if k != "month" and v:
                    out.setdefault(k, {})[int(row["month"])] = float(v)
    return out


BLS = load_bls()
CPI = BLS["CUUR0000SA0"]
# BLS did not publish an October 2025 index (government shutdown).
CPI.setdefault(202510, (CPI[202509] * CPI[202511]) ** 0.5)


def monthly_rows(name: str) -> list[list[str]]:
    """The first block of monthly rows in a French library file."""
    rows, started = [], False
    for line in (DATA / name).read_text(encoding="latin-1").splitlines():
        if re.match(r"^ *\d{6} *,", line):
            rows.append([c.strip() for c in line.split(",")])
            started = True
        elif started:
            break
    return rows


def real(nominal: float, ym: int) -> float:
    return round((1 + nominal) / (CPI[ym] / CPI[month_back(ym)]) - 1, 5)


def factor_file(name: str) -> tuple[list[int], list[float], list[float], list[float]]:
    """Months, nominal market return, real market return, real T-bill return."""
    months, nominal, stock, bill = [], [], [], []
    for r in monthly_rows(name):
        ym, mkt_rf, rf = int(r[0]), float(r[1]), float(r[-1])
        months.append(ym)
        nominal.append((mkt_rf + rf) / 100)
        stock.append(real((mkt_rf + rf) / 100, ym))
        bill.append(real(rf / 100, ym))
    return months, nominal, stock, bill


# engine ----------------------------------------------------------------------
def growth(r: list[float]) -> list[float]:
    """Value of $1 at the start of each month."""
    g = [1.0]
    for x in r:
        g.append(g[-1] * (1 + x))
    return g


def needed(g: list[float], s: int, delay: int, months: int) -> float:
    """Months of spending to hold at s to pay for `months` months starting at s + delay."""
    return sum(g[s] / g[s + delay + i] for i in range(months))


def worst_need(months: list[int], r: list[float], out: int, first: int = 0) -> dict:
    g = growth(r)
    start = next(i for i, m in enumerate(months) if m >= first)
    n = len(r)
    best = (0.0, 0, 0)
    per_start = []
    for s in range(start, n - MAX_DELAY - out + 1):
        w = max((needed(g, s, h, out), h) for h in range(MAX_DELAY + 1))
        per_start.append(w[0])
        if w[0] > best[0]:
            best = (w[0], months[s], w[1])
    return {
        "monthsOut": out,
        "need": round(best[0], 1),
        "start": best[1],
        "delay": best[2],
        "starts": len(per_start),
        "p99": round(quantile(per_start, 0.99), 1),
        "median": round(median(per_start), 1),
    }


def quantile(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    k = q * (len(xs) - 1)
    lo = int(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def spell(
    stock: float,
    cash: float,
    gs: list[float],
    gb: list[float],
    s: int,
    delay: int,
    out: int,
    tax: float,
) -> tuple[float, bool]:
    """Share of the stock sold during the spell, and whether the money ran out.

    Cash is spent first. Shares are counted, so a price fall alone sells nothing.
    """
    t = s + delay
    c = cash * gb[t] / gb[s]
    e = stock * gs[t] / gs[s]
    kept = 1.0
    for i in range(out):
        use = min(c, 1.0)
        c -= use
        sale = (1.0 - use) / (1 - tax)
        if sale > 1e-12:
            if sale > e + 1e-9:
                return 1.0, True
            kept *= 1 - sale / e if e > 0 else 0
            e -= sale
        e *= gs[t + i + 1] / gs[t + i]
        c *= gb[t + i + 1] / gb[t + i]
    return 1 - kept, False


def history(
    stock: float, cash: float, gs, gb, months, out: int, tax: float, first: int = 0
) -> dict:
    """Run one household through every start month and every delay."""
    start = next(i for i, m in enumerate(months) if m >= first)
    n = len(gs) - 1
    shares, ran_out, bad_starts = [], 0, []
    total = 0
    for s in range(start, n - MAX_DELAY - out + 1):
        fails = 0
        for h in range(MAX_DELAY + 1):
            x, short = spell(stock, cash, gs, gb, s, h, out, tax)
            shares.append(x)
            fails += short
        total += 1
        if fails:
            ran_out += 1
            bad_starts.append(months[s])
    return {
        "starts": total,
        "ranOut": ran_out,
        "firstBad": bad_starts[0] if bad_starts else None,
        "lastBad": bad_starts[-1] if bad_starts else None,
        "soldMedian": round(median(shares), 4),
        "soldP95": round(quantile(shares, 0.95), 4),
        "soldWorst": round(max(shares), 4),
    }


# sections --------------------------------------------------------------------
def sold_row(key: tuple[int, int, int]) -> dict:
    """One line of the share-of-stock-sold table."""
    years, out, cash = key
    months, _, stock, bill = factor_file("F-F_Research_Data_Factors.csv")
    gs, gb = growth(stock), growth(bill)
    row = {"years": years, "monthsOut": out, "cash": cash}
    for label, first in (("since1926", 0), ("since1946", POSTWAR)):
        row[label] = history(years * 12, cash, gs, gb, months, out, TAX_SHARE, first)
    return row


def split_test(gs, gb, months) -> list[dict]:
    """Same total wealth with different amounts in T-bills. `today`: the job is lost
    today. `later`: it is lost 0 to 24 months from now, and a start counts if any of
    those dates ran out."""
    rows = []
    n = len(gs) - 1
    for total in (18, 24, 30, 36, 60):
        for out in (12, 24):
            row: dict = {"total": total, "monthsOut": out, "today": {}, "later": {}}
            for cash in (0, 3, 6, 12):

                def short(s: int, h: int, cash=cash) -> bool:
                    return spell(total - cash, cash, gs, gb, s, h, out, 0.0)[1]

                today = [short(s, 0) for s in range(n - out + 1)]
                later = [
                    any(short(s, h) for h in range(MAX_DELAY + 1))
                    for s in range(n - MAX_DELAY - out + 1)
                ]
                bad = [months[s] for s, x in enumerate(later) if x]
                row["today"][cash] = sum(today)
                row["later"][cash] = {
                    "ranOut": len(bad),
                    "since1946": sum(m >= POSTWAR for m in bad),
                    "last": bad[-1] if bad else None,
                }
            row["startsToday"], row["startsLater"] = len(today), len(later)
            rows.append(row)
    return rows


def reserve_cost(
    gs, gb, months, total: float, cash: float, before: int, after: int
) -> dict:
    """Ending wealth with a cash reserve less ending wealth without, as a share of
    starting wealth: `before` months of work, 12 months without pay, `after` months of
    work. The reserve is topped back up from stocks when the job loss starts and again
    when it ends, and nothing else is added."""

    def path(c0: float, s: int) -> float:
        def grow(e, c, a, b):
            return e * gs[b] / gs[a], c * gb[b] / gb[a]

        e, c = grow(total - c0, c0, s, s + before)
        e, c = (e + c - c0, c0) if c0 else (e, c)
        t = s + before
        for i in range(12):
            use = min(c, 1.0)
            c -= use
            e -= 1 - use
            if e < 0:
                return 0.0
            e, c = grow(e, c, t + i, t + i + 1)
        t += 12
        if c0:
            keep = min(c0, e + c)
            e, c = e + c - keep, keep
        e, c = grow(e, c, t, t + after)
        return e + c

    length = before + 12 + after
    diffs, plain, held = [], [], []
    for s in range(len(gs) - 1 - length + 1):
        a, b = path(0, s), path(cash, s)
        plain.append(a)
        held.append(b)
        diffs.append((b - a) / total)
    return {
        "total": total,
        "cash": cash,
        "yearsBefore": before // 12,
        "yearsAfter": after // 12,
        "starts": len(diffs),
        "median": round(median(diffs), 4),
        "p5": round(quantile(diffs, 0.05), 4),
        "p95": round(quantile(diffs, 0.95), 4),
        "cashAhead": round(sum(d > 0 for d in diffs) / len(diffs), 4),
        "lowPlain": round(quantile(plain, 0.05) / total, 4),
        "lowHeld": round(quantile(held, 0.05) / total, 4),
    }


def layoffs(months: list[int], nominal: list[float]) -> dict:
    """New unemployment (jobless under five weeks) when stocks were well below a high.

    Each month's inflow is a share of the labor force, divided by its average over the
    121 months centered on it (fewer at the ends), because the rate drifted down over
    the decades. March to June 2020 is left out of the main figure and reported beside it.
    """
    peak, level, dd = 0.0, 1.0, {}
    for m, r in zip(months, nominal):
        level *= 1 + r
        peak = max(peak, level)
        dd[m] = level / peak - 1
    out = {}
    for key, series, name in (
        ("new", "LNS13008396", "unemployed less than five weeks"),
        ("losers", "LNS13023621", "job losers, all durations"),
    ):
        num, lf = BLS[series], BLS["LNS11000000"]
        ks = [m for m in months if m in num and m in lf]
        for label, skip in (
            ("exCovid", {202003, 202004, 202005, 202006}),
            ("all", set()),
        ):
            use = [m for m in ks if m not in skip]
            rate = [num[m] / lf[m] for m in use]
            idx = [r / mean(rate[max(0, i - 60) : i + 61]) for i, r in enumerate(rate)]
            res = {"series": name, "first": use[0], "last": use[-1], "months": len(use)}
            for cut in (0.10, 0.20, 0.30):
                low = [x for x, m in zip(idx, use) if dd[m] <= -cut]
                high = [x for x, m in zip(idx, use) if dd[m] > -cut]
                res[f"down{int(cut * 100)}"] = {
                    "months": len(low),
                    "shareOfMonths": round(len(low) / len(use), 4),
                    "shareOfInflow": round(sum(low) / sum(idx), 4),
                    "vsOther": round(mean(low) / mean(high) - 1, 4),
                }
            out[f"{key}_{label}"] = res
    return out


def main() -> None:
    OUT.mkdir(exist_ok=True)
    months, nominal, stock, bill = factor_file("F-F_Research_Data_Factors.csv")
    gs, gb = growth(stock), growth(bill)
    result: dict = {
        "meta": {
            "first": months[0],
            "last": months[-1],
            "maxDelay": MAX_DELAY,
            "taxShare": TAX_SHARE,
            "postwar": POSTWAR,
        }
    }

    # average real returns, for the cost of holding cash
    k = next(i for i, m in enumerate(months) if m >= POSTWAR)
    n = len(stock)
    result["averageReal"] = {
        "stock1926": round(gs[n] ** (12 / n) - 1, 4),
        "bill1926": round(gb[n] ** (12 / n) - 1, 4),
        "stock1946": round((gs[n] / gs[k]) ** (12 / (n - k)) - 1, 4),
        "bill1946": round((gb[n] / gb[k]) ** (12 / (n - k)) - 1, 4),
    }

    # 1. portfolio needed
    markets = []
    for label, m, r, first in (
        ("US since 1926", months, stock, 0),
        ("US since 1946", months, stock, POSTWAR),
        ("Developed markets since 1990", *pick("Developed_3_Factors.csv"), 0),
        ("Developed ex US since 1990", *pick("Developed_ex_US_3_Factors.csv"), 0),
        ("Europe since 1990", *pick("Europe_3_Factors.csv"), 0),
        ("Japan since 1990", *pick("Japan_3_Factors.csv"), 0),
    ):
        markets.append(
            {"market": label, "rows": [worst_need(m, r, d, first) for d in MONTHS_OUT]}
        )
    result["needed"] = markets

    # does a longer wait before the job loss change the worst case?
    waits = []
    for first in (0, POSTWAR):
        k = next(i for i, m in enumerate(months) if m >= first)
        for out in (12, 24):
            waits.append(
                {
                    "since": months[k],
                    "monthsOut": out,
                    "need": {
                        w: round(
                            max(
                                needed(gs, s, h, out)
                                for s in range(k, len(stock) - out - w + 1)
                                for h in range(w + 1)
                            ),
                            1,
                        )
                        for w in (0, 12, 24, 60)
                    },
                }
            )
    result["longerWait"] = waits

    # stocks and T-bills in one account, rebalanced monthly
    mixes = []
    for w in (1.0, 0.8, 0.6):
        r = [round(w * a + (1 - w) * b, 6) for a, b in zip(stock, bill)]
        mixes.append(
            {
                "stockShare": w,
                "since1926": [worst_need(months, r, d)["need"] for d in (12, 24)],
                "since1946": [
                    worst_need(months, r, d, POSTWAR)["need"] for d in (12, 24)
                ],
            }
        )
    result["mixes"] = mixes

    # single industries
    rows = monthly_rows("12_Industry_Portfolios.csv")
    head = next(
        line
        for line in (DATA / "12_Industry_Portfolios.csv")
        .read_text("latin-1")
        .splitlines()
        if "BusEq" in line
    )
    names = [c.strip() for c in head.split(",")]
    inds = []
    for j, name in enumerate(names):
        if not name:
            continue
        m = [int(r[0]) for r in rows]
        x = [real(float(r[j]) / 100, int(r[0])) for r in rows]
        inds.append(
            {
                "industry": name,
                "since1926": worst_need(m, x, 12)["need"],
                "since1946": worst_need(m, x, 12, POSTWAR)["need"],
                "since1946Start": worst_need(m, x, 12, POSTWAR)["start"],
            }
        )
    result["industries"] = inds

    # 2. chart: the worst start month in each calendar year
    by_year: dict[int, list[float]] = {}
    for s in range(len(stock) - MAX_DELAY - 24 + 1):
        row = by_year.setdefault(months[s] // 100, [0.0, 0.0])
        for j, out in enumerate((12, 24)):
            row[j] = max(row[j], *(needed(gs, s, h, out) for h in range(MAX_DELAY + 1)))
    result["byYear"] = [[y, round(a, 1), round(b, 1)] for y, (a, b) in by_year.items()]

    # 3-4
    result["split"] = split_test(gs, gb, months)
    grid = [
        (years, out, cash)
        for years in (1, 2, 3, 5, 7, 10, 15, 25)
        for out in (12, 24)
        for cash in (0, 1, 3, 6)
    ]
    with ProcessPoolExecutor() as pool:
        sold = list(pool.map(sold_row, grid))
    result["sold"] = sold

    # 5
    result["reserveCost"] = [
        reserve_cost(gs, gb, months, years * 12, 6, before, 60)
        for years in (2, 5, 10, 25)
        for before in (0, 60)
    ]

    # 6
    result["layoffs"] = layoffs(months, nominal)

    # other countries, annual data
    jst = OUT / "jst.json"
    if jst.exists():
        result["countries"] = json.loads(jst.read_text())

    # 7. calculator cases: monthly dollars in, compared by the site's tests
    cases = []
    for ess, other, cash, stk, out, tax in (
        (5000, 0, 15000, 300000, 12, 0.075),
        (5000, 0, 0, 120000, 12, 0.075),
        (8000, 3000, 24000, 600000, 24, 0.075),
        (6000, 0, 36000, 60000, 12, 0.0),
        (10000, 0, 10000, 3000000, 18, 0.15),
        (4000, 0, 48000, 0, 12, 0.0),
        (4000, 0, 60000, 0, 12, 0.0),
    ):
        net = ess - other
        cases.append(
            {
                "essentials": ess,
                "otherIncome": other,
                "cash": cash,
                "stock": stk,
                "monthsOut": out,
                "tax": tax,
                "since1926": history(stk / net, cash / net, gs, gb, months, out, tax),
                "since1946": history(
                    stk / net, cash / net, gs, gb, months, out, tax, POSTWAR
                ),
            }
        )
    result["calculator"] = cases

    (OUT / "emergency-fund-vs-brokerage-account.json").write_text(
        json.dumps(result, indent=1) + "\n"
    )
    series = {"first": months[0], "last": months[-1], "stock": stock, "bill": bill}
    (OUT / "income-loss-returns.json").write_text(
        json.dumps(series, separators=(",", ":")) + "\n"
    )
    report(result)


def pick(name: str) -> tuple[list[int], list[float]]:
    m, _, r, _ = factor_file(name)
    return m, r


def report(x: dict) -> None:
    print(
        f"US monthly returns {x['meta']['first']} to {x['meta']['last']}, after inflation"
    )
    print(f"   average real return a year: {x['averageReal']}\n")
    print(
        "1. Months of spending needed in stocks today, worst start (job loss 0-24 months later)"
    )
    for m in x["needed"]:
        cells = "  ".join(
            f"{r['monthsOut']}m: {r['need']} ({r['start']}+{r['delay']}, p99 {r['p99']}, med {r['median']})"
            for r in m["rows"]
        )
        print(f"  {m['market']:30s} {cells}")
    print("\n   Stock/T-bill mixes, 12 and 24 months out")
    for m in x["mixes"]:
        print(
            f"  {m['stockShare']:.0%} stocks  since 1926 {m['since1926']}  since 1946 {m['since1946']}"
        )
    print("\n   One industry, 12 months out")
    for i in x["industries"]:
        print(
            f"  {i['industry']:6s} since 1926 {i['since1926']:6.1f}  since 1946 {i['since1946']:5.1f} ({i['since1946Start']})"
        )
    print("\n   Worst need if the job loss can come up to 0, 12, 24 or 60 months later")
    for w in x["longerWait"]:
        print(f"  since {w['since']}, {w['monthsOut']} out: {w['need']}")
    print("\n3. Same total wealth: starts that ran out, by months of it in T-bills")
    for r in x["split"]:
        f = "  ".join(f"{k}: {v}" for k, v in r["today"].items())
        g = "  ".join(
            f"{k}: {v['ranOut']} ({v['since1946']} since 1946)"
            for k, v in r["later"].items()
        )
        print(
            f"  {r['total']} total, {r['monthsOut']} out  today [{r['startsToday']}] {f}  | within 24 months [{r['startsLater']}] {g}"
        )
    print(
        "\n4. Share of stock sold, stock in years of spending, cash on top (7.5% tax cost)"
    )
    for r in x["sold"]:
        a, b = r["since1926"], r["since1946"]
        print(
            f"  {r['years']:2d}y {r['monthsOut']}m cash {r['cash']}: "
            f"1926 ran out {a['ranOut']}/{a['starts']} med {a['soldMedian']:.0%} p95 {a['soldP95']:.0%} max {a['soldWorst']:.0%}"
            f" | 1946 ran out {b['ranOut']}/{b['starts']} med {b['soldMedian']:.0%} p95 {b['soldP95']:.0%} max {b['soldWorst']:.0%}"
        )
    print(
        "\n5. Six months in T-bills vs. all stocks, ending wealth difference / starting wealth"
    )
    for r in x["reserveCost"]:
        print(
            f"  {r['total'] / 12:.0f}y wealth, {r['yearsBefore']}y before + 1y out + {r['yearsAfter']}y after: median {r['median']:.1%}"
            f" (5th {r['p5']:.1%}, 95th {r['p95']:.1%}), cash ahead {r['cashAhead']:.0%};"
            f" poor-case wealth {r['lowPlain']:.0%} vs {r['lowHeld']:.0%}"
        )
    print("\n6. New unemployment when stocks were below their high")
    for k, r in x["layoffs"].items():
        cells = "  ".join(
            f"-{c}%: {r[f'down{c}']['shareOfMonths']:.1%} of months, {r[f'down{c}']['shareOfInflow']:.1%} of inflow, {r[f'down{c}']['vsOther']:+.0%}"
            for c in (10, 20, 30)
        )
        print(f"  {k:15s} {r['first']}-{r['last']}  {cells}")
    if "countries" in x:
        c = x["countries"]
        print("\n   16 countries, annual data: worst need for 12 months out")
        for r in c["rows"]:
            print(
                f"  {r['country']:12s} since 1950 {r['since1950']:6.1f} ({r['since1950Start']})  all years {r['all']} ({r['allStart']})"
            )
    print("\n7. Calculator cases")
    for c in x["calculator"]:
        print(
            f"  {c['essentials']}-{c['otherIncome']} cash {c['cash']} stock {c['stock']} {c['monthsOut']}m tax {c['tax']}: {c['since1926']}"
        )


if __name__ == "__main__":
    main()
