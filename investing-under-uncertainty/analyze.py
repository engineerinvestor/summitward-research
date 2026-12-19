"""What would knowing the economy in advance have been worth to a US investor?

Prints every number the Summitward guide "How to Invest When Nobody Can Predict
the Future" attributes to our own calculation.

    python3 analyze.py            # print
    python3 analyze.py --write    # also write output/investing-under-uncertainty.json

Needs numpy. All inputs are in data/.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
FIRST, LAST = 1948, 2025
YEARS = list(range(FIRST, LAST + 1))

# NBER business cycle peaks and troughs (nber.org/research/data). The peak month is
# the last month of the expansion and the trough month is the last of the recession.
RECESSIONS = [
    ((1948, 11), (1949, 10)),
    ((1953, 7), (1954, 5)),
    ((1957, 8), (1958, 4)),
    ((1960, 4), (1961, 2)),
    ((1969, 12), (1970, 11)),
    ((1973, 11), (1975, 3)),
    ((1980, 1), (1980, 7)),
    ((1981, 7), (1982, 11)),
    ((1990, 7), (1991, 3)),
    ((2001, 3), (2001, 11)),
    ((2007, 12), (2009, 6)),
    ((2020, 2), (2020, 4)),
]

# Tax assumptions for a taxable account, constant for the whole period.
TAX_GAIN = 0.15  # long-term gains and qualified dividends
TAX_INTEREST = 0.24  # T-bill interest, federal


# Ten-year US large-cap (or US total market, for Vanguard) return forecasts, nominal,
# percent a year. Each was read on the firm's own public page on December 18, 2026.
# "horizon" is the firm's wording. Vanguard's band is its 5th and 95th percentile.
FORECASTS = [
    {
        "firm": "Schwab",
        "value": 5.9,
        "horizon": "10 years",
        "asOf": "Oct 2025",
        "url": "https://www.schwab.com/learn/story/schwabs-long-term-capital-market-expectations",
    },
    {
        "firm": "Vanguard",
        "value": 6.0,
        "horizon": "10 years",
        "asOf": "Oct 2026",
        "p5": -2.3,
        "p25": 2.7,
        "p75": 9.7,
        "p95": 15.1,
        "url": "https://corporate.vanguard.com/content/corporatesite/us/en/corp/vemo/vemo-return-forecasts.html",
    },
    {
        "firm": "AQR",
        "value": 6.3,
        "horizon": "5 to 10 years",
        "asOf": "Dec 2025",
        "url": "https://www.aqr.com/insights/research/alternative-thinking/2026-capital-market-assumptions-for-major-asset-classes",
    },
    {
        "firm": "JPMorgan",
        "value": 7.5,
        "horizon": "10 to 15 years",
        "asOf": "Oct 2026",
        "url": "https://am.jpmorgan.com/us/en/asset-management/institutional/about-us/media/press-releases/jp-morgan-releases-2027-long-term-capital-market-assumptions/",
    },
    {
        "firm": "BlackRock",
        "value": 9.8,
        "horizon": "10 years",
        "asOf": "Sep 2026",
        "url": "https://www.blackrock.com/us/financial-professionals/insights/capital-market-assumptions",
    },
]


# ------------------------------------------------------------------ load


def french_monthly() -> dict[tuple[int, int], tuple[float, float]]:
    """(year, month) -> (market total return, one-month bill), decimals."""
    out = {}
    with open(DATA / "F-F_Research_Data_Factors.csv") as fh:
        for row in csv.reader(fh):
            if len(row) == 5 and len(row[0].strip()) == 6 and row[0].strip().isdigit():
                ym = row[0].strip()
                mkt_rf, rf = float(row[1]) / 100, float(row[4]) / 100
                out[(int(ym[:4]), int(ym[4:]))] = (mkt_rf + rf, rf)
    return out


def gdp_growth(average: bool = False) -> dict[int, float]:
    """Real GDP growth, fourth quarter over fourth quarter, or year average over year
    average (the figure usually quoted for a calendar year)."""
    with open(DATA / "gdp.csv") as fh:
        q = {r["quarter"]: float(r["real_gdp"]) for r in csv.DictReader(fh)}

    def level(y: int) -> float:
        if average:
            return sum(q[f"{y}-Q{i}"] for i in range(1, 5))
        return q[f"{y}-Q4"]

    return {
        y: level(y) / level(y - 1) - 1 for y in range(FIRST, LAST + 1) if f"{y}-Q4" in q
    }


M = french_monthly()
GDP = gdp_growth()
DAM = json.loads((DATA / "damodaran_returns.json").read_text())
SHILLER = {r["year"]: r for r in json.loads((DATA / "shiller_annual.json").read_text())["data"]}
MONTHS = [(y, m) for y in YEARS for m in range(1, 13)]
MKT = np.array([M[k][0] for k in MONTHS])
BILL = np.array([M[k][1] for k in MONTHS])
MKT_Y = np.array([np.prod([1 + M[(y, m)][0] for m in range(1, 13)]) - 1 for y in YEARS])
BILL_Y = np.array([np.prod([1 + M[(y, m)][1] for m in range(1, 13)]) - 1 for y in YEARS])
G = np.array([GDP[y] for y in YEARS])


# ------------------------------------------------------------------ helpers


def annual(monthly: np.ndarray) -> float:
    return float(np.prod(1 + monthly) ** (12 / len(monthly)) - 1) * 100


def geo(yearly: np.ndarray) -> float:
    return float(np.prod(1 + yearly) ** (1 / len(yearly)) - 1) * 100


def by_year(flag: np.ndarray) -> np.ndarray:
    """Repeat a yearly in-stocks flag across its 12 months."""
    return np.repeat(flag, 12)


def pre_tax(in_stocks: np.ndarray) -> float:
    n = len(in_stocks)
    return annual(np.where(in_stocks, MKT[:n], BILL[:n]))


def after_tax(
    in_stocks: np.ndarray,
    gain: float = TAX_GAIN,
    interest: float = TAX_INTEREST,
    short_gain: float | None = None,
    carry_losses: bool = False,
) -> float:
    """Taxable account. Dividends and interest are taxed monthly, gains on each sale and
    at the end. Losses are deducted at the gains rate when realized, or with carry_losses
    only against later gains. short_gain taxes stock held 12 months or less at its own
    rate. The dividend yield is the S&P Composite's each January (Shiller), used for the
    whole market."""
    value, basis, holding, held, unused = 1.0, 0.0, False, 0, 0.0
    months = MONTHS[: len(in_stocks)]

    def tax_on(profit: float) -> float:
        nonlocal unused
        rate = short_gain if short_gain is not None and held <= 12 else gain
        if not carry_losses:
            return rate * profit
        if profit < 0:
            unused -= profit
            return 0.0
        used = min(unused, profit)
        unused -= used
        return rate * (profit - used)

    for k, (year, _) in enumerate(months):
        if in_stocks[k] and not holding:
            basis, holding, held = value, True, 0
        elif not in_stocks[k] and holding:
            value -= tax_on(value - basis)
            holding = False
        if holding:
            held += 1
            row = SHILLER[year]
            dy = row["dividend"] / row["price"] / 12
            net_div = value * dy * (1 - gain)
            value = value * (1 + MKT[k] - dy) + net_div
            basis += net_div
        else:
            value *= 1 + BILL[k] * (1 - interest)
    if holding:
        value -= tax_on(value - basis)
    return float(value ** (12 / len(months)) - 1) * 100


def steady_mix(share: float) -> np.ndarray:
    """Monthly returns of a fixed stock share, the rest in bills, rebalanced each January."""
    out = []
    for y in range(len(YEARS)):
        stocks, bills = share, 1 - share
        for k in range(12 * y, 12 * y + 12):
            before = stocks + bills
            stocks *= 1 + MKT[k]
            bills *= 1 + BILL[k]
            out.append((stocks + bills) / before - 1)
    return np.array(out)


def worst_drop(monthly: np.ndarray) -> float:
    level = np.concatenate([[1.0], np.cumprod(1 + monthly)])
    return float((1 - level / np.maximum.accumulate(level)).max()) * 100


def yearly(monthly: np.ndarray) -> np.ndarray:
    return np.prod(1 + monthly.reshape(-1, 12), axis=1) - 1


def r_squared(cols: list[np.ndarray], y: np.ndarray) -> tuple[float, float]:
    x = np.column_stack([np.ones(len(y)), *cols])
    beta, *_ = np.linalg.lstsq(x, y, rcond=None)
    err = y - x @ beta
    n, k = x.shape
    r2 = 1 - err @ err / ((y - y.mean()) @ (y - y.mean()))
    return float(r2), float(1 - (1 - r2) * (n - 1) / (n - k))


def recession_flag(sell_early: int = 0, buy_early: int = 0) -> np.ndarray:
    """True in stocks. Sells at the end of the peak month, buys at the end of the trough
    month, each moved earlier by the given number of months. sell_early=1 counts the peak
    month itself as part of the recession."""
    idx = np.array([y * 12 + m for y, m in MONTHS])
    out = np.zeros(len(MONTHS), bool)
    for (py, pm), (ty, tm) in RECESSIONS:
        out |= (idx > py * 12 + pm - sell_early) & (idx <= ty * 12 + tm - buy_early)
    return ~out


def sharpe(yearly: np.ndarray) -> float:
    ex = yearly - BILL_Y
    return float(ex.mean() / ex.std(ddof=1))


# ------------------------------------------------------------------ 1. foresight


def foresight() -> dict:
    print(f"1. Perfect foresight, US market and one-month bills, {FIRST}-{LAST}\n")
    q25, q50 = np.percentile(G, 25), np.percentile(G, 50)
    always = np.ones(len(YEARS), bool)
    know = {
        "bills": by_year(~always),
        "slowHalf": by_year(G >= q50),
        "hold": by_year(always),
        "recessions": recession_flag(),
        "recessionsEarly": recession_flag(0, 4),
        "slowQuarter": by_year(G >= q25),
        "market": by_year(MKT_Y > BILL_Y),
    }
    rows = []
    for key, flag in know.items():
        switches = int(np.abs(np.diff(flag.astype(int))).sum())
        rows.append(
            {
                "id": key,
                "pre": round(pre_tax(flag), 2),
                "after": round(after_tax(flag), 2),
                "shareInStocks": round(float(flag.mean()), 3),
                "switches": switches,
            }
        )
        print(
            f"   {key:15s} before tax {rows[-1]['pre']:6.2f}%  after tax {rows[-1]['after']:6.2f}%"
            f"  in stocks {flag.mean():.0%}  switches {switches}"
        )

    timer = np.where(G >= q50, MKT_Y, BILL_Y)
    mix = 0.5 * MKT_Y + 0.5 * BILL_Y
    rng = np.random.default_rng(20261218)
    n_in = int((G >= q50).sum())
    draws = []
    for _ in range(20_000):
        pick = np.zeros(len(YEARS), bool)
        pick[rng.choice(len(YEARS), n_in, replace=False)] = True
        draws.append(geo(np.where(pick, MKT_Y, BILL_Y)))
    draws_a = np.array(draws)
    beat = float((draws_a < geo(timer)).mean())
    up = G >= q50
    stats = {
        "medianGrowth": round(float(q50) * 100, 2),
        "quarterGrowth": round(float(q25) * 100, 2),
        "sharpeHold": round(sharpe(MKT_Y), 2),
        "sharpeTimer": round(sharpe(timer), 2),
        "sharpeQuarter": round(sharpe(np.where(G >= q25, MKT_Y, BILL_Y)), 2),
        "volHold": round(float(MKT_Y.std(ddof=1)) * 100, 1),
        "volTimer": round(float(timer.std(ddof=1)) * 100, 1),
        "constantHalf": round(geo(mix), 2),
        "beatsRandom": round(beat, 3),
        "randomMean": round(float(draws_a.mean()), 2),
        "meanFastHalf": round(float(MKT_Y[up].mean()) * 100, 1),
        "meanSlowHalf": round(float(MKT_Y[~up].mean()) * 100, 1),
        "beatBillsFast": round(float((MKT_Y[up] > BILL_Y[up]).mean()), 3),
        "beatBillsSlow": round(float((MKT_Y[~up] > BILL_Y[~up]).mean()), 3),
        "beatBillsAll": round(float((MKT_Y > BILL_Y).mean()), 3),
        "growthOf1Hold": round(float(np.prod(1 + MKT_Y))),
        "growthOf1Timer": round(float(np.prod(1 + timer))),
    }
    print("\n  ", stats)

    print("\n   GDP cutoff percentile, return before and after tax, years out of stocks")
    cutoffs = []
    for q in (0, 10, 20, 25, 30, 40, 50, 60):
        flag = G >= np.percentile(G, q)
        cutoffs.append(
            {
                "pct": q,
                "pre": round(pre_tax(by_year(flag)), 2),
                "after": round(after_tax(by_year(flag)), 2),
                "yearsOut": int((~flag).sum()),
            }
        )
        print("    ", cutoffs[-1])

    print("\n   Best cutoff of all, picked in hindsight")
    best = max(((pre_tax(by_year(t <= G)), after_tax(by_year(t <= G)), t) for t in G))
    print(f"     {best[0]:.2f}% before tax, {best[1]:.2f}% after, stocks when growth >= {best[2]:.2%}")

    print("\n   Two halves of the sample, median cutoff within each")
    halves = []
    for a, z in ((1948, 1986), (1987, 2025)):
        i = np.array([a <= y <= z for y in YEARS])
        f = G[i] >= np.median(G[i])
        halves.append(
            {
                "span": f"{a}-{z}",
                "hold": round(geo(MKT_Y[i]), 2),
                "timer": round(geo(np.where(f, MKT_Y[i], BILL_Y[i])), 2),
            }
        )
        print("    ", halves[-1])

    print("\n   Recession dates known exactly; buying back N months before the end")
    rec = []
    for buy in range(10):
        f = recession_flag(0, buy)
        rec.append({"buyEarly": buy, "pre": round(pre_tax(f), 2), "after": round(after_tax(f), 2)})
        print("    ", rec[-1])
    out = ~recession_flag()
    print(
        f"     {out.sum()} recession months: market {annual(MKT[out]):.2f}% a year, "
        f"bills {annual(BILL[out]):.2f}%"
    )

    def both(flag: np.ndarray) -> dict:
        return {"pre": round(pre_tax(flag), 2), "after": round(after_tax(flag), 2)}

    print("\n   Peak month counted as part of the recession")
    peak = both(recession_flag(1, 0))
    print("    ", peak)

    print("\n   Growth measured year average over year average, instead of Q4 over Q4")
    avg = np.array([gdp_growth(average=True)[y] for y in YEARS])
    average = {
        "slowHalf": both(by_year(avg >= np.percentile(avg, 50))),
        "slowQuarter": both(by_year(avg >= np.percentile(avg, 25))),
    }
    print("    ", average)

    print(f"\n   Knowing this year and next, weakest quarter skipped, {FIRST}-{LAST - 1}")
    two = G[:-1] + G[1:]
    ahead = {
        "timer": both(by_year(two >= np.percentile(two, 25))),
        "hold": both(by_year(np.ones(len(two), bool))),
        "yearsOut": int((two < np.percentile(two, 25)).sum()),
    }
    print("    ", ahead)

    print("\n   Ten slowest GDP years")
    slow = sorted(YEARS, key=lambda y: GDP[y])[:10]
    slowest = [
        {
            "year": y,
            "gdp": round(GDP[y] * 100, 1),
            "stocks": round(float(MKT_Y[YEARS.index(y)]) * 100, 1),
        }
        for y in slow
    ]
    for r in slowest:
        print("    ", r)

    return {
        "rows": rows,
        "stats": stats,
        "cutoffs": cutoffs,
        "halves": halves,
        "bestCutoff": {"pre": round(best[0], 2), "after": round(best[1], 2)},
        "recessionBuyback": rec,
        "recessionPeakMonth": peak,
        "yearAverage": average,
        "twoYearsAhead": ahead,
        "recessionMonths": int(out.sum()),
        "marketInRecessions": round(annual(MKT[out]), 1),
        "billsInRecessions": round(annual(BILL[out]), 1),
        "slowest": slowest,
    }


# ------------------------------------------------------------------ 1b. same stock share


def same_share() -> list[dict]:
    """Each rule against a fixed mix that holds the same share in stocks, before tax."""
    avg = np.array([gdp_growth(average=True)[y] for y in YEARS])

    def skip(growth: np.ndarray, pct: int) -> np.ndarray:
        return by_year(growth >= np.percentile(growth, pct))

    rules = {
        "slowHalf": skip(G, 50),
        "slowQuarter": skip(G, 25),
        "slowHalfAverage": skip(avg, 50),
        "slowQuarterAverage": skip(avg, 25),
        "recessions": recession_flag(),
        "recessionsEarly": recession_flag(0, 4),
    }
    print("\n1b. Against a steady mix with the same share in stocks, before tax")
    rng = np.random.default_rng(20261218)
    log_mkt, log_bill = np.log1p(MKT_Y), np.log1p(BILL_Y)
    rows = []
    for key, flag in rules.items():
        rule = np.where(flag, MKT, BILL)
        mix = steady_mix(float(flag.mean()))
        row = {
            "id": key,
            "share": round(float(flag.mean()), 3),
            "rule": round(annual(rule), 2),
            "mix": round(annual(mix), 2),
            "edge": round(annual(rule) - annual(mix), 2),
            "sharpe": round(sharpe(yearly(rule)), 2),
            "mixSharpe": round(sharpe(yearly(mix)), 2),
            "drop": round(worst_drop(rule), 1),
            "mixDrop": round(worst_drop(mix), 1),
        }
        if key.startswith("slow"):  # whole calendar years, so schedules can be shuffled
            in_year = flag[::12]
            wins = 0
            for _ in range(20_000):
                pick = np.zeros(len(YEARS), bool)
                pick[rng.choice(len(YEARS), int(in_year.sum()), replace=False)] = True
                wins += np.where(pick, log_mkt, log_bill).sum() < np.log1p(rule).sum()
            row["beatsRandom"] = round(int(wins) / 20_000, 3)
        rows.append(row)
        print("    ", row)
    return rows


def tax_cases() -> dict:
    """How the after-tax comparison moves with the tax rates and the loss rules."""
    always = np.ones(len(MONTHS), bool)
    half, quarter = (by_year(G >= np.percentile(G, p)) for p in (50, 25))
    cases = {
        "none": {"gain": 0.0, "interest": 0.0},
        "low": {"gain": 0.0, "interest": 0.12},
        "base": {},
        "top": {"gain": 0.238, "interest": 0.408},
        "baseCarryLosses": {"carry_losses": True},
        "baseShortTerm": {"short_gain": 0.24},
    }
    print("\n1c. After-tax return by tax case: none is a Roth IRA or 401(k), low is 0% and 12%,")
    print("    base is 15% and 24%, top is 23.8% and 40.8%")
    out = {}
    for key, kw in cases.items():
        out[key] = {
            "slowHalf": round(after_tax(half, **kw), 2),
            "slowQuarter": round(after_tax(quarter, **kw), 2),
            "hold": round(after_tax(always, **kw), 2),
        }
        print(f"     {key:16s}", out[key])
    return out


# ------------------------------------------------------------------ 2. explained variance


def explained() -> dict:
    """Share of yearly market returns a straight-line fit on known outcomes explains."""
    yrs = [y for y in YEARS if y + 1 in GDP]
    i = [YEARS.index(y) for y in yrs]
    y = MKT_Y[i]
    now = np.array([GDP[v] for v in yrs])
    nxt = np.array([GDP[v + 1] for v in yrs])
    infl = np.array([DAM["inflation"][str(v)] for v in yrs])
    earn = np.array([SHILLER[v + 1]["earnings"] / SHILLER[v]["earnings"] - 1 for v in yrs])
    bond = np.array([DAM["assets"]["tbond"]["nominal"][str(v)] for v in yrs])
    avg = gdp_growth(average=True)
    avg_now = np.array([avg[v] for v in yrs])
    avg_nxt = np.array([avg[v + 1] for v in yrs])
    fits = {
        "gdp": [now],
        "gdpBoth": [now, nxt],
        "average": [avg_now],
        "averageBoth": [avg_now, avg_nxt],
        "all": [now, nxt, infl, earn, bond],
    }
    print(f"\n2. Share of yearly return variance explained, {yrs[0]}-{yrs[-1]}, n={len(yrs)}")
    out = {}
    for k, cols in fits.items():
        r2, adj = r_squared(cols, y)
        out[k] = {"r2": round(r2, 4), "adj": round(adj, 4)}
        print(f"   {k:8s} R2 {r2:.3f}  adjusted {adj:.3f}")
    return {"first": yrs[0], "last": yrs[-1], "n": len(yrs), **out}


# ------------------------------------------------------------------ 3. decades


def decades() -> dict:
    """Real return by decade for six US stock and Treasury mixes, rebalanced yearly."""
    s = {int(k): v for k, v in DAM["assets"]["sp500"]["real"].items()}
    b = {int(k): v for k, v in DAM["assets"]["tbond"]["real"].items()}
    weights = [100, 80, 60, 40, 20, 0]

    def ret(w: int, a: int, z: int) -> float:
        return geo(np.array([w / 100 * s[y] + (1 - w / 100) * b[y] for y in range(a, z + 1)]))

    eras = [(a, a + 9) for a in range(1930, 2020, 10)] + [(2020, 2025)]
    table = [
        {
            "label": f"{a}s" if z - a == 9 else f"{a}-{str(z)[2:]}",
            "real": [round(ret(w, a, z), 1) for w in weights],
        }
        for a, z in eras
    ]
    raw = np.array([[ret(w, a, z) for w in weights] for a, z in eras])
    gap = raw.max(1, keepdims=True) - raw
    for row, g in zip(table, gap, strict=True):
        row["behind"] = [round(float(v), 1) for v in g]
    worst = [round(float(v), 1) for v in gap.max(0)]
    print("\n3. Real return by decade, % a year; stocks share", weights)
    for row in table:
        print("  ", row["label"], row["real"], "behind best", row["behind"])
    print("   worst gap", worst, "-> smallest at", weights[int(np.argmin(gap.max(0)))])

    print("   Same test with the ten-year blocks starting in other years")
    shifts = {}
    for off in range(1928, 1938):
        blocks = [(a, a + 9) for a in range(off, LAST - 8, 10)]
        m = np.array([[ret(w, a, z) for w in weights] for a, z in blocks])
        g = (m.max(1, keepdims=True) - m).max(0)
        shifts[off] = weights[int(np.argmin(g))]
        print(f"     from {off}: {[round(float(v), 1) for v in g]} -> {shifts[off]}")
    roll = np.array([[ret(w, a, a + 9) for w in weights] for a in range(1928, LAST - 8)])
    wins = {w: int((roll.argmax(1) == j).sum()) for j, w in enumerate(weights)}
    print(f"   best mix across {len(roll)} rolling decades: {wins}")
    return {
        "weights": weights,
        "table": table,
        "worstGap": worst,
        "shiftWinner": shifts,
        "rolling": {"n": len(roll), "wins": wins},
    }


# ------------------------------------------------------------------ 4. calculator example


def plan_b() -> dict:
    """The guide's worked example, solved independently of the site's TypeScript.
    Monthly compounding, saving at month-end, everything in today's dollars."""
    start, save, years, spend, rate = 250_000, 30_000, 20, 58_000, 0.04
    hoped, got = 0.04, 0.02
    target = spend / rate

    def i_of(r: float) -> float:
        return (1 + r) ** (1 / 12) - 1

    def fv(p: float, yearly: float, r: float, n: int) -> float:
        i = i_of(r)
        return p * (1 + i) ** n + yearly / 12 * ((1 + i) ** n - 1) / i

    planned, actual = fv(start, save, hoped, years * 12), fv(start, save, got, years * 12)
    out = {
        "inputs": {
            "saved": start,
            "saving": save,
            "years": years,
            "spend": spend,
            "rate": rate,
            "planned": hoped,
            "actual": got,
        },
        "target": round(target),
        "plannedEnd": round(planned),
        "actualEnd": round(actual),
        "shortfall": round(target - actual),
    }
    print(f"\n4. Worked example: target {target:,.0f}, plan {planned:,.0f}, actual {actual:,.0f}")
    fixes = []
    i = i_of(got)
    for notice in (0, 5, 10, 15):
        have = fv(start, save, got, notice * 12) if notice else start
        n = (years - notice) * 12
        need = (target - have * (1 + i) ** n) * i / ((1 + i) ** n - 1) * 12
        fixes.append({"notice": notice, "extraSaving": round(need - save)})
        print(f"   notice after {notice:2d} years: save {need - save:,.0f} more a year")
    w, m = float(start), 0
    while w < target:
        w = w * (1 + i) + save / 12
        m += 1
    behind = {
        n: round(100 * (1 - fv(start, save, got, n * 12) / fv(start, save, hoped, n * 12)), 1)
        for n in (5, 10)
    }
    print(f"   percent behind the plan after 5 and 10 years: {behind[5]}, {behind[10]}")
    # A plan whose return really is the hoped-for one, with 12% yearly volatility.
    rng = np.random.default_rng(20261218)
    vol = 0.12 / 12**0.5
    draws = rng.normal(np.log(1 + hoped) / 12, vol, (200_000, 60))
    bal = np.full(len(draws), float(start))
    for k in range(60):
        bal = bal * np.exp(draws[:, k]) + save / 12
    line = fv(start, save, hoped, 60) * (1 - behind[5] / 100)
    unlucky = round(float((bal <= line).mean()), 3)
    print(f"   chance a sound plan is at least that far behind after 5 years: {unlucky:.1%}")
    out |= {
        "behind": behind,
        "behindByLuck": unlucky,
        "extraMonths": m - years * 12,
        "spendLess": round((target - actual) * rate),
        "fixes": fixes,
    }
    print(f"   work {m - years * 12} more months, or spend {out['spendLess']:,} less a year")

    careful = 0.035
    left, lasts = 1.0, 0
    while left >= rate:  # withdraw at the start of each year, then earn the low return
        left = (left - rate) * (1 + got)
        lasts += 1
    out |= {
        "lowerRate": {
            "rate": careful,
            "target": round(spend / careful),
            "shortfall": round(spend / careful - actual),
        },
        "withdrawalYears": lasts,
    }
    print(f"   at a {careful:.1%} withdrawal rate: {out['lowerRate']}")
    print(f"   a {rate:.0%} withdrawal, raised with inflation, lasts {lasts} years at {got:.0%} real")
    return out


def worst_since_1926() -> dict:
    m = french_monthly()
    months = sorted(k for k in m if k[0] <= LAST)
    level = np.cumprod([1 + m[k][0] for k in months])
    fall = 1 - level / np.maximum.accumulate(level)
    low = int(fall.argmax())
    top = int(level[: low + 1].argmax())
    out = {
        "fall": round(float(fall[low]) * 100, 1),
        "peak": "{}-{:02d}".format(*months[top]),
        "trough": "{}-{:02d}".format(*months[low]),
    }
    print(f"   since 1926: {out['fall']}% from {out['peak']} to {out['trough']}")
    return out


def fast_growth_loss() -> dict:
    """The guide's example of a year when the economy grew fast and stocks fell."""
    y = 1973
    out = {
        "year": y,
        "gdp": round(GDP[y] * 100, 1),
        "stocks": round(float(MKT_Y[YEARS.index(y)]) * 100, 1),
    }
    print(f"\n7. Fast growth with a loss: {out}")
    return out


def declines() -> list[dict]:
    """Deepest peak-to-trough falls, month-end total return, 1948 on."""
    m = french_monthly()
    level, peak, peak_at, worst, out = 1.0, 1.0, None, None, []
    for ym in sorted(k for k in m if FIRST <= k[0] <= LAST):
        level *= 1 + m[ym][0]
        if level >= peak:
            if worst and worst["fall"] >= 20:
                out.append(worst)
            peak, peak_at, worst = level, ym, None
        else:
            fall = 100 * (1 - level / peak)
            if worst is None or fall > worst["fall"]:
                worst = {"fall": fall, "peak": peak_at, "trough": ym}
    rows = sorted(out, key=lambda r: -r["fall"])[:4]
    print("\n6. Deepest falls in the US market, month-end, dividends included")
    for r in rows:
        r["fall"] = round(r["fall"], 1)
        r["peak"], r["trough"] = ("{}-{:02d}".format(*r[k]) for k in ("peak", "trough"))
        print(f"   {r['fall']:.1f}% from {r['peak']} to {r['trough']}")
    return rows


def forecasts() -> dict:
    """What each forecast would turn $100,000 into over ten years."""
    print("\n5. $100,000 after ten years at each firm's forecast")

    def grow(pct: float) -> int:
        return round(100_000 * (1 + pct / 100) ** 10)

    for f in FORECASTS:
        print(f"   {f['firm']:13s} {f['value']:4.1f}%  {grow(f['value']):,}")
    values = [f["value"] for f in FORECASTS]
    vg = next(f for f in FORECASTS if "p5" in f)
    out = {
        "firms": FORECASTS,
        "gap": round(max(values) - min(values), 1),
        "band": round(vg["p95"] - vg["p5"], 1),
        "low": grow(min(values)),
        "high": grow(max(values)),
        "bandLow": grow(vg["p5"]),
        "bandHigh": grow(vg["p95"]),
    }
    print(f"   firms span {out['gap']} points; Vanguard's 5th-95th band {out['band']}")
    print(f"   that band is {out['bandLow']:,} to {out['bandHigh']:,}")
    return out


def main() -> None:
    result = {
        "meta": {
            "first": FIRST,
            "last": LAST,
            "taxGain": TAX_GAIN,
            "taxInterest": TAX_INTEREST,
            "sources": [
                "Kenneth R. French Data Library, monthly US market and one-month bill",
                "BEA real GDP",
                "NBER business cycle dates",
                "Aswath Damodaran, annual returns",
                "Robert Shiller, S&P Composite dividends and earnings",
            ],
        },
        "foresight": foresight(),
        "sameShare": same_share(),
        "taxCases": tax_cases(),
        "explained": explained(),
        "decades": decades(),
        "example": plan_b(),
        "forecasts": forecasts(),
        "declines": declines(),
        "worstSince1926": worst_since_1926(),
        "fastGrowthLoss": fast_growth_loss(),
    }
    if "--write" in sys.argv:
        path = HERE / "output" / "investing-under-uncertainty.json"
        path.write_text(json.dumps(result, indent=1) + "\n")
        print(f"\nwrote output/{path.name}")


if __name__ == "__main__":
    main()
