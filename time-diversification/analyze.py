"""Numbers behind https://summitward.com/learn/time-diversification.

1. Samuelson's 1963 coin bet: one bet, 10 bets, 100 bets, and 100 bets at
   1/100 the size (adding risks vs. subdividing one).
2. US stocks, real, 1928-2025: the same windows read as annualized returns and
   as ending wealth.
3. A firm inflation-adjusted bill priced on Treasury's par real yield curve,
   and the chance the same money in stocks falls short of it. Also: the cost at
   the lowest 30-year TIPS yield of 2021, the result with half the needed money,
   where the growth the bill requires sits in a 38-country bootstrap, and the
   miss rate if stock returns partly reverse over 30 years.
4. Samuelson's 1989 reserve rule: the stock share by horizon with one dated
   bill (his Eq. 21) and with a bill every year (his Eqs. 24-27).
5. The constant stock share when the expected return is itself uncertain:
   closed form against simulation. Also the no-bill share with yearly instead of
   continuous rebalancing.
6. Four measures of risk by horizon for one base case.

Standard library only. Writes output/time-diversification.json, which is
identical to web/src/data/time-diversification.json in the site repo.

Usage:
    python3 analyze.py
"""

from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path
from statistics import NormalDist, median

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
N = NormalDist()

CURVE_DATE = "12/11/2026"
STOCK_REAL = 0.05  # compound real return assumed for stocks
STOCK_VOL = 0.18
SENSITIVITY = (0.04, 0.05, 0.07)  # 7% is near the 1928-2025 US compound average
ONE_BILL = 0.40  # one bill, as a share of today's portfolio, in today's dollars
YEARLY_BILL = 0.04  # a bill every year, same units
GAMMA = 2  # constant relative risk aversion

# Anarkulova, Cederburg and O'Doherty, "Long-Horizon Losses in Stocks, Bonds, and
# Bills" (August 2023 draft), Table III: what $1 becomes in 30 years, real.
ACO_30Y = {
    "domestic stocks": {0.05: 0.46, 0.10: 0.82, 0.25: 1.87, 0.50: 4.06, 0.75: 8.23},
    "international stocks": {0.05: 1.09, 0.10: 1.52, 0.25: 2.61, 0.50: 4.68, 0.75: 8.47},
}


# 1 ---------------------------------------------------------------------------
def coin(n: int, win: float, lose: float) -> dict:
    """n independent 50/50 bets: win `win`, lose `lose`."""
    p_loss = sum(
        math.comb(n, k) for k in range(n + 1) if k * win - (n - k) * lose < 0
    ) / 2**n
    return {
        "bets": n,
        "win": win,
        "lose": lose,
        "expected": n * (win - lose) / 2,
        "sd": (win + lose) / 2 * math.sqrt(n),
        "probLoss": p_loss,
        "worst": -n * lose,
    }


# 2 ---------------------------------------------------------------------------
def windows(real: dict[int, float], bills: dict[int, float], h: int) -> dict:
    years = sorted(real)
    rows = []
    behind = 0
    for s in range(years[0], years[-1] - h + 2):
        span = range(s, s + h)
        w = math.prod(1 + real[y] for y in span)
        b = math.prod(1 + bills[y] for y in span)
        behind += w < b
        rows.append((w, s))
    rows.sort()
    lo, hi = rows[0], rows[-1]
    return {
        "years": h,
        "windows": len(rows),
        "worstAnn": lo[0] ** (1 / h) - 1,
        "bestAnn": hi[0] ** (1 / h) - 1,
        "worstWealth": lo[0],
        "medianWealth": median(w for w, _ in rows),
        "bestWealth": hi[0],
        "worstStart": lo[1],
        "bestStart": hi[1],
        "loss": sum(w < 1 for w, _ in rows) / len(rows),
        "behindBills": behind / len(rows),
    }


# 3 ---------------------------------------------------------------------------
def par_rows(name: str) -> dict[str, dict[int, float]]:
    with (DATA / name).open() as f:
        return {
            r["Date"]: {
                int(k.split()[0]): float(v) / 100 for k, v in r.items() if k != "Date"
            }
            for r in csv.DictReader(f)
        }


def discount_factors(par: dict[int, float], horizon: int = 30) -> list[float]:
    """Annual-pay bootstrap, par yields interpolated linearly, flat below 5 years."""
    ks = sorted(par)

    def y(t: int) -> float:
        if t <= ks[0]:
            return par[ks[0]]
        for a, b in zip(ks, ks[1:], strict=False):
            if a <= t <= b:
                return par[a] + (par[b] - par[a]) * (t - a) / (b - a)
        raise ValueError(t)

    df: list[float] = []
    for t in range(1, horizon + 1):
        df.append((1 - y(t) * sum(df)) / (1 + y(t)))
    return df


# Same authors, "Beyond the Status Quo" (August 27, 2026 version), Internet Appendix
# Table C.I, domestic stocks: variance per year over 30 years divided by one-year
# variance, in their baseline bootstrap (10-year blocks) and in the actual data.
REVERSAL_30Y = {"simulated": 0.79, "history": 0.47}


def bill_row(df: list[float], t: int, real: float, vol: float) -> dict:
    """$1 real bill in t years: matched cost, and the same money in stocks."""
    cost = df[t - 1]
    mu, sd = math.log(1 + real), vol * math.sqrt(t)
    d = (-math.log(cost) - mu * t) / sd
    miss = N.cdf(d)
    paid = cost * math.exp(mu * t + sd * sd / 2) * N.cdf(d - sd) / miss
    return {
        "years": t,
        "zeroYield": cost ** (-1 / t) - 1,
        "cost": cost,
        "stockReal": real,
        "miss": miss,
        "medianMultiple": cost * math.exp(mu * t),
        "avgGapWhenMissed": 1 - paid,
        "stocksFor5pctMiss": math.exp(-mu * t - N.inv_cdf(0.05) * sd),
        "stocksFor1pctMiss": math.exp(-mu * t - N.inv_cdf(0.01) * sd),
    }


def history_misses(real: dict[int, float], cost: float, t: int) -> dict:
    """How often `cost` left in stocks for t calendar years ended below $1, real."""
    first, last = min(real), max(real)
    ends = [
        cost * math.prod(1 + real[y] for y in range(s, s + t))
        for s in range(first, last - t + 2)
    ]
    return {"years": t, "windows": len(ends), "missed": sum(e < 1 for e in ends)}


def part_funded(cost: float, t: int, real: float, vol: float, part: float) -> dict:
    """Savings cover only `part` of the matched cost of a $1 real bill.

    Matching then pays `part` of the bill for certain. The same savings in stocks
    may pay all of it, or less than matching would have.
    """
    mu, sd = math.log(1 + real) * t, vol * math.sqrt(t)
    return {
        "years": t,
        "part": part,
        "savings": part * cost,
        "stocksPayAll": 1 - N.cdf((-math.log(part * cost) - mu) / sd),
        "stocksPayLessThanMatch": N.cdf((-math.log(cost) - mu) / sd),
    }


def share_below(percentiles: dict[float, float], need: float) -> float:
    """Percentile of `need`, interpolated on log wealth between published points."""
    ps = sorted(percentiles)
    for a, b in zip(ps, ps[1:], strict=False):
        lo, hi = percentiles[a], percentiles[b]
        if lo <= need <= hi:
            return a + (b - a) * math.log(need / lo) / math.log(hi / lo)
    raise ValueError(need)


# 4 ---------------------------------------------------------------------------
def reserve_rows(no_bill: float, safe: float) -> list[dict]:
    """Reserve the bills at a flat real yield, hold `no_bill` of the rest in stocks."""
    out = []
    for t in range(1, 41):
        one = ONE_BILL * (1 + safe) ** -t
        every = YEARLY_BILL * (1 - (1 + safe) ** -t) / safe
        out.append(
            {
                "years": t,
                "oneReserve": one,
                "oneShare": no_bill * (1 - one),
                "yearlyReserve": every,
                "yearlyShare": no_bill * (1 - every),
            }
        )
    assert max(r["yearlyReserve"] for r in out) < 1
    return out


# 5 ---------------------------------------------------------------------------
def best_share(prem: float, vol: float, gamma: float, doubt: float, t: float) -> float:
    """Constant-mix share maximizing CRRA utility of wealth at t.

    `prem` is the log premium over the safe asset, known only up to a normal
    error with standard deviation `doubt`. Log wealth over the safe asset is
    normal with mean w*a*t - w^2 vol^2 t/2 and variance w^2 (vol^2 t + doubt^2 t^2),
    where a = prem + vol^2/2, so the first-order condition is linear in w.
    The investor sets w once and rebalances to it; learning is ignored.
    """
    a = prem + vol * vol / 2
    return a / (gamma * vol * vol + (gamma - 1) * doubt * doubt * t)


def simulated_share(
    prem: float, vol: float, gamma: float, doubt: float, t: float, n: int = 120_000
) -> float:
    rng = random.Random(1963)
    a = prem + vol * vol / 2
    draws = [
        rng.gauss(0, 1) * vol * math.sqrt(t) + rng.gauss(0, 1) * doubt * t
        for _ in range(n)
    ]
    draws += [-x for x in draws]

    def ce(w: float) -> float:
        base = w * a * t - 0.5 * w * w * vol * vol * t
        mean = sum(math.exp((1 - gamma) * (base + w * x)) for x in draws) / len(draws)
        return math.log(mean) / (1 - gamma)

    lo, hi = 0.0, 1.5
    phi = (math.sqrt(5) - 1) / 2
    for _ in range(18):
        x1, x2 = hi - phi * (hi - lo), lo + phi * (hi - lo)
        if ce(x1) > ce(x2):
            hi = x2
        else:
            lo = x1
    return (lo + hi) / 2


def yearly_rebalanced_share(real: float, vol: float, safe: float, gamma: float) -> float:
    """Best share when the mix is reset once a year: maximize E[R^(1-gamma)]/(1-gamma)."""
    zs = [-8 + 16 * i / 4000 for i in range(4001)]
    ps = [math.exp(-z * z / 2) for z in zs]
    rs = [(1 + real) * math.exp(vol * z) for z in zs]

    def utility(w: float) -> float:
        total = sum(
            p * (w * r + (1 - w) * (1 + safe)) ** (1 - gamma)
            for p, r in zip(ps, rs, strict=True)
        )
        return total / (1 - gamma)

    lo, hi = 0.0, 0.999
    for _ in range(60):
        a, b = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if utility(a) < utility(b):
            lo = a
        else:
            hi = b
    return (lo + hi) / 2


# 6 ---------------------------------------------------------------------------
def risk_row(prem: float, vol: float, t: float) -> dict:
    sd = vol * math.sqrt(t)
    return {
        "years": t,
        "behind": N.cdf(-prem * t / sd),
        "annSpread": vol / math.sqrt(t),
        "p5": math.exp(prem * t - 1.6448536 * sd),
        "p50": math.exp(prem * t),
        "p95": math.exp(prem * t + 1.6448536 * sd),
        "insurance": 2 * N.cdf(sd / 2) - 1,
    }


def main() -> None:
    coins = [coin(1, 200, 100), coin(10, 200, 100), coin(100, 200, 100), coin(100, 2, 1)]
    print("1. Coin bets")
    for c in coins:
        print(
            f"   {c['bets']:>3} bets of +{c['win']}/-{c['lose']}: expected {c['expected']:,.0f}, "
            f"sd {c['sd']:,.0f}, P(net loss) {c['probLoss']:.4%}, worst {c['worst']:,.0f}"
        )

    raw = json.loads((DATA / "damodaran_returns.json").read_text())["assets"]
    sp = {int(k): v for k, v in raw["sp500"]["real"].items()}
    tb = {int(k): v for k, v in raw["tbill"]["real"].items()}
    win = [windows(sp, tb, h) for h in range(1, 31)]
    logs = [math.log(1 + r) for r in sp.values()]
    geo = math.exp(sum(logs) / len(logs)) - 1
    print(f"\n   compound real return {min(sp)}-{max(sp)}: {geo:.2%} a year")
    print(f"2. S&P 500, real, {min(sp)}-{max(sp)}, calendar-year windows")
    for w in win:
        if w["years"] in (1, 5, 10, 20, 30):
            print(
                f"   {w['years']:>2}y ({w['windows']} windows): annualized {w['worstAnn']:+.1%} ({w['worstStart']}) "
                f"to {w['bestAnn']:+.1%} ({w['bestStart']}); $1 becomes {w['worstWealth']:.2f} / "
                f"{w['medianWealth']:.2f} / {w['bestWealth']:.2f}, best/worst {w['bestWealth'] / w['worstWealth']:.1f}x; "
                f"lost purchasing power {w['loss']:.0%}; behind T-bills {w['behindBills']:.0%}"
            )

    par = par_rows("treasury_par_real_2026-12.csv")[CURVE_DATE]
    df = discount_factors(par)
    print(f"\n3. Firm real bill of $100,000, Treasury par real curve {CURVE_DATE} {par}")
    bills = [bill_row(df, t, r, STOCK_VOL) for r in SENSITIVITY for t in (5, 10, 20, 30)]
    for b in bills:
        print(
            f"   stocks {b['stockReal']:.1%} real, {b['years']:>2}y: zero {b['zeroYield']:.2%}, match ${100_000 * b['cost']:,.0f}; "
            f"same money in stocks misses {b['miss']:.1%}, median {b['medianMultiple']:.2f}x the bill, "
            f"average gap when missed {b['avgGapWhenMissed']:.0%}; stocks for a 5% miss ${100_000 * b['stocksFor5pctMiss']:,.0f}, "
            f"1% ${100_000 * b['stocksFor1pctMiss']:,.0f}"
        )

    history = [history_misses(sp, df[t - 1], t) for t in (5, 10, 20, 30)]
    for h in history:
        print(
            f"   US history: {h['years']}-year bill missed in {h['missed']} of "
            f"{h['windows']} windows (growth needed {1 / df[h['years'] - 1]:.2f}x)"
        )

    par21 = par_rows("treasury_par_real_2021.csv")
    low_date = min(par21, key=lambda d: par21[d][30])
    low = {
        "date": low_date,
        "par30": par21[low_date][30],
        "cost30": discount_factors(par21[low_date])[29],
        "daysBelowZero": sum(c[30] < 0 for c in par21.values()),
        "days": len(par21),
    }
    print(
        f"   2021: 30-year TIPS par yield below zero on {low['daysBelowZero']} of {low['days']} days; "
        f"lowest {low['par30']:.2%} on {low_date}, when the 30-year bill cost ${100_000 * low['cost30']:,.0f} to match"
    )

    half = [
        part_funded(df[y - 1], y, STOCK_REAL, STOCK_VOL, 0.5) for y in (1, 2, 5, 10, 20, 30)
    ]
    for h in half:
        print(
            f"   half-funded {h['years']}-year bill (${100_000 * h['savings']:,.0f} saved): matching pays 50%; "
            f"all stocks pay it in full {h['stocksPayAll']:.1%}, pay less than half {h['stocksPayLessThanMatch']:.1%}"
        )

    boot = {k: share_below(v, 1 / df[29]) for k, v in ACO_30Y.items()}
    for k, v in boot.items():
        print(
            f"   38-country bootstrap, {k}: {v:.0%} of 30-year outcomes below the {1 / df[29]:.2f}x "
            "the bill needs (interpolated from published percentiles)"
        )

    reversal = {
        k: {"ratio": v, "miss": bill_row(df, 30, STOCK_REAL, STOCK_VOL * math.sqrt(v))["miss"]}
        for k, v in REVERSAL_30Y.items()
    }
    for k, v in reversal.items():
        print(
            f"   30-year variance ratio {v['ratio']} ({k}): all stocks miss the 30-year bill {v['miss']:.1%}"
        )

    safe = df[29] ** (-1 / 30) - 1
    prem = math.log(1 + STOCK_REAL) - math.log(1 + safe)
    no_bill = best_share(prem, STOCK_VOL, GAMMA, 0.0, 30)
    shares = reserve_rows(no_bill, safe)
    print(
        f"\n4. Stock share of the whole portfolio; {no_bill:.1%} with no bills "
        f"(risk aversion {GAMMA}, stocks {STOCK_REAL:.0%} real, safe {safe:.2%}); "
        f"one bill = {ONE_BILL:.0%} of the portfolio, or {YEARLY_BILL:.0%} every year"
    )
    for s in shares:
        if s["years"] in (1, 5, 10, 20, 30, 40):
            print(
                f"   {s['years']:>2}y: one bill {s['oneShare']:.0%} (reserve {s['oneReserve']:.0%}); "
                f"yearly {s['yearlyShare']:.0%} (reserve {s['yearlyReserve']:.0%})"
            )

    print(f"\n5. Best constant share, premium {prem:.2%} log over the 30-year TIPS zero, risk aversion {GAMMA}")
    doubt_rows = []
    for d in (0.0, 0.01, 0.02):
        for t in (1, 10, 20, 30):
            row = {"doubt": d, "years": t, "share": best_share(prem, STOCK_VOL, GAMMA, d, t)}
            doubt_rows.append(row)
            sim = f", simulated {simulated_share(prem, STOCK_VOL, GAMMA, d, t):.1%}" if t in (1, 30) else ""
            print(f"   doubt {d:.0%}, {t:>2}y: {row['share']:.1%}{sim}")

    yearly_rebal = yearly_rebalanced_share(STOCK_REAL, STOCK_VOL, safe, GAMMA)
    print(f"   no doubt, rebalanced once a year instead of continuously: {yearly_rebal:.1%}")

    risk = [risk_row(prem, STOCK_VOL, t) for t in (1, 5, 10, 20, 30, 40)]
    print("\n6. Base case by horizon, all stocks against the matched safe asset")
    for r in risk:
        print(
            f"   {r['years']:>2}y: behind {r['behind']:.1%}, spread of annual average {r['annSpread']:.1%}, "
            f"wealth {r['p5']:.2f}/{r['p50']:.2f}/{r['p95']:.2f}x, insurance {r['insurance']:.1%}"
        )
    print(f"   check: insurance at 20% volatility, 30y {2 * N.cdf(0.2 * math.sqrt(30) / 2) - 1:.2%} (Bodie 2020, Table 3: 41.61%)")

    def rnd(x: object) -> object:
        if isinstance(x, float):
            return round(x, 10)
        if isinstance(x, dict):
            return {k: rnd(v) for k, v in x.items()}
        if isinstance(x, list):
            return [rnd(v) for v in x]
        return x

    out = {
        "meta": {
            "firstYear": min(sp),
            "lastYear": max(sp),
            "curveDate": "2026-12-11",
            "parReal": {str(k): v for k, v in par.items()},
            "historicalReal": geo,
            "stockReal": STOCK_REAL,
            "stockVol": STOCK_VOL,
            "safeReal": safe,
            "noBillShare": no_bill,
            "oneBill": ONE_BILL,
            "yearlyBill": YEARLY_BILL,
            "gamma": GAMMA,
            "logPremium": prem,
        },
        "coins": coins,
        "windows": win,
        "bills": bills,
        "billHistory": history,
        "lowYield2021": low,
        "halfFunded": half,
        "bootstrapBelowBill": boot,
        "reversal": reversal,
        "shares": shares,
        "doubt": doubt_rows,
        "risk": risk,
    }
    path = HERE / "output" / "time-diversification.json"
    path.write_text(json.dumps(rnd(out), indent=1) + "\n")
    print(f"\nSaved {path.relative_to(HERE)}")


if __name__ == "__main__":
    main()
