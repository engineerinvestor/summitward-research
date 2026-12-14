"""Numbers behind https://summitward.com/learn/forward-pe-vs-cape.

1. The gap between CAPE and forward P/E, which equals forecast earnings divided
   by the 10-year average of real earnings, and where today's gap comes from.
2. Trailing real earnings divided by their 10-year average, monthly since 1881.
   This is the part of the gap that can be measured without a forecast archive.
3. What followed each time that ratio first crossed 1.5 (and 1.4).
4. Real earnings growth over the five years after each December, for Decembers
   with the ratio at 1.4 or higher and for the rest, and how much of later real
   earnings growth and real stock returns the ratio and CAPE line up with. The
   same split at other cutoffs, start years and horizons, and how often a gap
   that large appears when every shock to earnings is permanent.
5. The ratio against later Fama-French value (HML) and profitability (RMW)
   premiums since 1963.
6. The P/E that results from six views of sustainable earnings.
7. Real growth in earnings per share over long windows, and the growth that a
   given real return needs when the P/E does not change.

Standard library only (Python 3.10+). Reads data/, which fetch_data.py rebuilds.
Writes output/forward-pe-vs-cape.json, identical to
web/src/data/forward-pe-vs-cape.json in the site repo.

    python3 analyze.py
"""

from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path
from statistics import correlation, fmean, median

HERE = Path(__file__).resolve().parent

# FactSet Earnings Insight, December 11, 2026 (prices at the December 10 close).
FACTSET = {
    "asOf": "2026-12-10",
    "price": 7046.57,
    "forwardPE": 16.6,
    "forwardPE10yAvg": 19.1,
    "trailingPE": 22.6,
}
# The same edition, page 31: bottom-up EPS for Q4 2025 through Q3 2026, on the
# basis most analysts use for each company. Q3 had one company left to report.
FACTSET_QUARTERS = (74.39, 80.99, 100.31, 93.29)
# J.P. Morgan Guide to the Markets, 4Q 2026, pages 4 and 5 (September 30, 2026).
JPM = {
    "asOf": "2026-09-30",
    "forwardPE": 19.0,
    "cape": 40.9,
    "forwardPE30yAvg": 17.2,
    "cape30yAvg": 28.9,
    "dividendYield": 1.4,
    "price": 7652,
}
# The same guide, page 4: index level and forward P/E at each high and low it dates.
JPM_TURNS = [
    ("1997-01", 741, 15.9),
    ("2000-03", 1527, 25.2),
    ("2002-10", 777, 14.1),
    ("2007-10", 1565, 15.1),
    ("2009-03", 677, 10.4),
    ("2020-02", 3386, 19.2),
    ("2020-03", 2237, 13.3),
    ("2022-01", 4797, 21.4),
    ("2022-10", 3577, 15.7),
]
# Goldman Sachs, "Over-earning, but not an earnings bubble", September 17, 2026.
GS_EXPENSED = -0.22
TIPS_10Y = 2.79  # Treasury par real yield, December 11, 2026


def num(s: str) -> float | None:
    return float(s) if s else None


def read(name: str) -> list[dict]:
    with open(HERE / "data" / name) as f:
        return list(csv.DictReader(f))


def r2(x: list[float], y: list[float]) -> float:
    return correlation(x, y) ** 2


S = read("shiller_monthly.csv")
MONTHS = [r["month"] for r in S]
REAL_EPS = [num(r["real_eps"]) for r in S]
CAPE = [num(r["cape"]) for r in S]
REAL_PRICE = [num(r["real_price"]) for r in S]
REAL_TR = [num(r["real_total_return"]) for r in S]
PRICE = [num(r["price"]) for r in S]
CAPE_TR = [num(r["cape_total_return"]) for r in S]
IDX = {m: i for i, m in enumerate(MONTHS)}
# The 10-year average of real earnings is the real price divided by CAPE.
AVG10 = [p / c if c else None for p, c in zip(REAL_PRICE, CAPE)]
RATIO = [e / a if e and a else None for e, a in zip(REAL_EPS, AVG10)]
VALID = [i for i, r in enumerate(RATIO) if r is not None]


# 1 ---------------------------------------------------------------------------
def trailing_pe_median(start: str) -> float:
    return median(REAL_PRICE[i] / REAL_EPS[i] for i in VALID if MONTHS[i] >= start)


def turns() -> list[dict]:
    """CAPE divided by forward P/E at J.P. Morgan's dated highs and lows.

    Shiller's CAPE uses the month's average price, so it is first restated at the
    index level J.P. Morgan used. Otherwise the two prices would not cancel."""
    out = []
    for month, level, pe in JPM_TURNS:
        cape = CAPE[IDX[month]] * level / PRICE[IDX[month]]
        out.append({"month": month, "cape": cape, "forwardPE": pe, "gap": cape / pe})
    return out


def gap() -> dict:
    avg10 = AVG10[-1]
    fwd = FACTSET["price"] / FACTSET["forwardPE"]
    reported = float(next(r["eps"] for r in reversed(S) if r["eps"]))
    adjusted = sum(FACTSET_QUARTERS)
    normal = median(RATIO[i] for i in VALID)
    recent = median(RATIO[i] for i in VALID if MONTHS[i] >= "1996-10")
    total = math.log(fwd / avg10)
    return {
        "forwardEPS": fwd,
        "avg10RealEPS": avg10,
        "reportedEPS": reported,
        "reportedMonth": MONTHS[VALID[-1]],
        "adjustedEPS": adjusted,
        "forecastVsReported": fwd / reported - 1,
        "forecastVsAdjusted": fwd / adjusted - 1,
        "capeShillerDec": CAPE[-1],
        "capeAtClose": FACTSET["price"] / avg10,
        "gap": fwd / avg10,
        "gapWeekEarlier": 7405.98 / 17.5 / avg10,  # FactSet, December 4 edition
        "normalRatio": normal,
        "shareNormalLag": math.log(normal) / total,
        "shareTrailing": math.log(reported / avg10 / normal) / total,
        "shareAccounting": math.log(adjusted / reported) / total,
        "shareForecast": math.log(fwd / adjusted) / total,
        "normalRatio30y": recent,
        "shareNormalLag30y": math.log(recent) / total,
        "shareTrailing30y": math.log(reported / avg10 / recent) / total,
        "trailingPEMedian": trailing_pe_median("1881-01"),
        "trailingPEMedian30y": trailing_pe_median("1996-10"),
        "jpmGap": JPM["cape"] / JPM["forwardPE"],
        "jpmGap30y": JPM["cape30yAvg"] / JPM["forwardPE30yAvg"],
        "usualReportedEPS30y": recent * avg10,
        "usualReportedPE30y": FACTSET["price"] / (recent * avg10),
        "capeVs30yAvg": FACTSET["price"] / avg10 / JPM["cape30yAvg"] - 1,
        "capeMean": fmean(c for c in CAPE if c),
        "capeMedian": median(c for c in CAPE if c),
        # Shiller's CAPE adjusted for buybacks, moved to the December 10 price.
        "capeTrAtClose": CAPE_TR[-1] * FACTSET["price"] / PRICE[-1],
        "capeTrMean": fmean(c for c in CAPE_TR if c),
        "capeTrMean30y": fmean(
            c for c, m in zip(CAPE_TR, MONTHS) if "1996-10" <= m <= "2026-09"
        ),
    }


# 2 and 3 ---------------------------------------------------------------------
def change(series: list, i: int, years: int) -> float | None:
    j = i + 12 * years
    if j >= len(series) or series[j] is None:
        return None
    return series[j] / series[i] - 1


def episodes(cut: float) -> list[dict]:
    """First month at or above `cut` after at least five years below it."""
    out, last = [], None
    for i in VALID:
        if RATIO[i] >= cut:
            if last is None or i - last > 60:
                ret = change(REAL_TR, i, 10)
                out.append(
                    {
                        "month": MONTHS[i],
                        "ratio": RATIO[i],
                        "cape": CAPE[i],
                        "eps3": change(REAL_EPS, i, 3),
                        "eps5": change(REAL_EPS, i, 5),
                        "ret10": None if ret is None else (1 + ret) ** 0.1 - 1,
                    }
                )
            last = i
    return out


# 4 ---------------------------------------------------------------------------
DECEMBERS = [i for i in VALID if MONTHS[i].endswith("-12")]


def yearly(series: list, i: int, years: int) -> float | None:
    g = change(series, i, years)
    return None if g is None else math.log1p(g) / years


def decembers(h: int = 5, cut: float = 1.4) -> dict:
    """Later earnings growth after high and ordinary ratios, and the R2 of that
    growth on the ratio, overall and on either side of its median."""
    pts = [(RATIO[i], yearly(REAL_EPS, i, h), MONTHS[i]) for i in DECEMBERS]
    pts = [p for p in pts if p[1] is not None]
    mid = median(x for x, _g, _m in pts)

    def fit(sel: list) -> float:
        return r2([math.log(x) for x, _g, _m in sel], [g for _x, g, _m in sel])

    top = [p for p in pts if p[0] >= cut]
    rest = [p for p in pts if p[0] < cut]
    return {
        "years": h,
        "cut": cut,
        "topYears": [int(m[:4]) for _x, _g, m in top],
        "topMedianGrowth": math.expm1(median(g for _x, g, _m in top)),
        "topLower": sum(g < 0 for _x, g, _m in top),
        "topN": len(top),
        "restMedianGrowth": math.expm1(median(g for _x, g, _m in rest)),
        "restLower": sum(g < 0 for _x, g, _m in rest),
        "restN": len(rest),
        "r2": fit(pts),
        "r2AboveMedian": fit([p for p in pts if p[0] > mid]),
        "r2BelowMedian": fit([p for p in pts if p[0] <= mid]),
    }


def grid() -> list[dict]:
    """The December split at other cutoffs, start years and horizons."""
    out = []
    for start in ("1881", "1926", "1957"):
        for cut in (1.25, 1.3, 1.4, 1.5):
            for h in (3, 5, 10):
                pts = [
                    (RATIO[i], yearly(REAL_EPS, i, h))
                    for i in DECEMBERS
                    if MONTHS[i] >= start
                ]
                top = [g for x, g in pts if g is not None and x >= cut]
                rest = [g for x, g in pts if g is not None and x < cut]
                out.append(
                    {
                        "start": int(start),
                        "cut": cut,
                        "years": h,
                        "topN": len(top),
                        "topLower": sum(g < 0 for g in top) / len(top),
                        "topGrowth": math.expm1(median(top)),
                        "restN": len(rest),
                        "restLower": sum(g < 0 for g in rest) / len(rest),
                        "restGrowth": math.expm1(median(rest)),
                    }
                )
    return out


def chance(sims: int = 5000, seed: int = 1881) -> list[dict]:
    """How often would luck alone produce the December split?

    Each history strings together blocks of actual monthly changes in log real
    earnings, so no jump or drop has a lasting tendency to reverse, and the split
    is measured the same way. `meanGap` is the average difference in the share of
    later declines and `share` is how often a history shows one at least as large
    as the real one. Blocks of one to three years keep the short-run pattern of
    12-month earnings.

    This does not test for regression to the mean. Today's earnings are in the
    ratio and in the base for later growth, so any temporary spike would widen
    the split, and these histories leave temporary spikes out."""
    eps = [e for e in REAL_EPS if e]
    steps = [math.log(b / a) for a, b in zip(eps, eps[1:])]
    n = len(steps)

    def split(level: list[float]) -> float | None:
        cum = [0.0]
        for e in level:
            cum.append(cum[-1] + e)
        top, rest = [], []
        for i in range(131, len(level) - 60, 12):  # Decembers from 1881
            high = level[i] / ((cum[i] - cum[i - 120]) / 120) >= 1.4
            (top if high else rest).append(level[i + 60] < level[i])
        return fmean(top) - fmean(rest) if len(top) >= 5 else None

    real = split(eps)
    out = []
    for block in (12, 24, 36):
        rng = random.Random(seed + block)
        gaps = []
        for _ in range(sims):
            path: list[float] = []
            while len(path) < n:
                s = rng.randrange(n)
                path += [steps[(s + k) % n] for k in range(block)]
            level = [1.0]
            for v in path[:n]:
                level.append(level[-1] * math.exp(v))
            g = split(level)
            if g is not None:
                gaps.append(g)
        out.append(
            {
                "blockMonths": block,
                "histories": len(gaps),
                "realGap": real,
                "meanGap": fmean(gaps),
                "share": sum(g >= real - 1e-9 for g in gaps) / len(gaps),
            }
        )
    return out


def returns(h: int = 10) -> dict:
    pts = [(RATIO[i], CAPE[i], yearly(REAL_TR, i, h), MONTHS[i]) for i in DECEMBERS]
    pts = [p for p in pts if p[2] is not None]
    ys = [p[2] for p in pts]
    return {
        "years": h,
        "first": pts[0][3],
        "last": pts[-1][3],
        "n": len(pts),
        "r2Ratio": r2([math.log(p[0]) for p in pts], ys),
        "r2Cape": r2([math.log(p[1]) for p in pts], ys),
    }


def since(month: str) -> dict:
    """Growth from `month` to the latest earnings and the latest price."""
    i, e = IDX[month], VALID[-1]
    years = (len(MONTHS) - 1 - i) / 12
    return {
        "month": month,
        "eps": REAL_EPS[e] / REAL_EPS[i] - 1,
        "returnPerYear": (REAL_TR[-1] / REAL_TR[i]) ** (1 / years) - 1,
        "eps3After1955": change(REAL_EPS, IDX["1955-12"], 3),
        "lastAbove1_5Before2026": max(
            MONTHS[k] for k in VALID if RATIO[k] >= 1.5 and MONTHS[k] < "2026"
        ),
    }


# 5 ---------------------------------------------------------------------------
def factors() -> list[dict]:
    rows = read("french_monthly.csv")
    out = []
    for name in ("hml", "rmw"):
        cum, total = {}, 0.0
        for r in rows:
            total += math.log1p(float(r[name]) / 100)
            cum[IDX[r["month"]]] = total
        for h in (1, 3, 5):
            x, y = [], []
            for i in cum:
                if i + 12 * h in cum and RATIO[i]:
                    x.append(math.log(RATIO[i]))
                    y.append((cum[i + 12 * h] - cum[i]) / h)
            out.append(
                {"factor": name, "years": h, "corr": correlation(x, y), "n": len(x)}
            )
    return out


# 6 ---------------------------------------------------------------------------
def landmarks(g: dict) -> list[dict]:
    fwd, price = g["forwardEPS"], FACTSET["price"]
    views = [
        ("forecast", fwd),
        ("adjusted", g["adjustedEPS"]),
        ("expensed", fwd * (1 + GS_EXPENSED)),
        ("normalGap", g["avg10RealEPS"] * g["jpmGap30y"]),
        ("reported", g["reportedEPS"]),
        ("average", g["avg10RealEPS"]),
    ]
    return [
        {"id": k, "eps": e, "vsForecast": e / fwd - 1, "pe": price / e}
        for k, e in views
    ]


# 7 ---------------------------------------------------------------------------
def growth() -> dict:
    """With an unchanged P/E, real return is about the dividend yield plus real
    growth in earnings per share, which already includes the effect of buybacks."""
    e = VALID[-1]

    def since_year(y: str) -> float:
        i = IDX[f"{y}-09"]
        return (REAL_EPS[e] / REAL_EPS[i]) ** (12 / (e - i)) - 1

    dy = JPM["dividendYield"] * JPM["price"] / FACTSET["price"]
    return {
        "since1881": since_year("1881"),
        "since1957": since_year("1957"),
        "since1996": since_year("1996"),
        "dividendYield": dy,
        "needed": {str(r): r - dy for r in (2.5, 4, 5, 6)},
    }


def main() -> None:
    g = gap()
    now = RATIO[VALID[-1]]
    ratios = [RATIO[i] for i in VALID]
    out = {
        "meta": {
            "factset": FACTSET,
            "jpm": JPM,
            "tips10y": TIPS_10Y,
            "ratioStart": MONTHS[VALID[0]],
            "ratioEnd": MONTHS[VALID[-1]],
            "ratioNow": now,
            "ratioMedian": median(ratios),
            "ratioPercentile": sum(r < now for r in ratios) / len(ratios),
            "ratioMonths": len(ratios),
        },
        "gap": g,
        "turns": turns(),
        "landmarks": landmarks(g),
        "episodes": episodes(1.5),
        "episodes14": episodes(1.4),
        "since2021": since("2021-10"),
        "decembers": decembers(),
        "grid": [r for r in grid() if r["years"] in (5, 10)],
        "chance": chance(),
        "returns": returns(),
        "factors": factors(),
        "growth": growth(),
        "ratio": [round(r, 3) for r in ratios],
    }

    def tidy(o):
        if isinstance(o, float):
            return round(o, 4)
        if isinstance(o, dict):
            return {k: tidy(v) for k, v in o.items()}
        return [tidy(v) for v in o] if isinstance(o, list) else o

    out = tidy(out)
    (HERE / "output").mkdir(exist_ok=True)
    path = HERE / "output" / "forward-pe-vs-cape.json"
    path.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    for k, v in out.items():
        if k == "ratio":
            continue
        print(f"\n## {k}")
        for r in v if isinstance(v, list) else v.items():
            print("  ", r)
    print("\n## grid, all horizons")
    for r in tidy(grid()):
        print("  ", r)


if __name__ == "__main__":
    main()
