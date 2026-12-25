"""Do index funds still make sense if AI creates extreme winners?

Prints every number the Summitward guide "Will Index Funds Still Work in the Age of
AI?" attributes to our own calculation.

    python3 fetch_data.py         # once, downloads the inputs
    python3 analyze.py            # print
    python3 analyze.py --write    # also write output/index-funds-age-of-ai.json

Needs numpy and openpyxl.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import openpyxl

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
CACHE = HERE / ".cache"

# Vanguard's count of AI companies as a share of two index funds, November 30, 2026.
AI_SHARE = {"VTI": 0.37, "VT": 0.30}

# Starting inputs of the guide's calculator. The return multiples are placeholders the
# reader is meant to change; they are not forecasts.
CALC = {"aiWin": 5.0, "restWin": 1.5, "aiLose": 0.3, "restLose": 1.2}

# Cited inputs behind the guide's own arithmetic. Sources are in the README.
CITED = {
    # Ritter, IPO Statistics, Table 4d: market value at the first closing price, $M.
    "vcIpoAll": 7_538_690,
    "vcIpo2026": 4_025_293,
    # The same total in January 2026 dollars, from the text above the table.
    "vcIpoAllReal": 9_270_000,
    # Destiny Tech100: price and net asset value per share, two dates each.
    "dxyz": {
        "priceMay21": 61.66,
        "navMar31": 24.56,
        "priceDec24": 25.25,
        "navSep30": 38.32,
    },
}

# The six largest "first listed 2017-2025" companies, by dollars gained or lost, that I
# recognized as spin-offs, conversions or re-registrations of businesses the market already
# owned. DuPont is the one with a loss.
CARVE_OUTS = (
    "G E VERNOVA INC",
    "LINDE PLC NEW",
    "CONSTELLATION ENERGY CORP",
    "BLACKSTONE INC",
    "K K R & CO INC",
    "DUPONT DE NEMOURS INC",
)


# ---------------------------------------------------------------- French data


def french_block(path: Path, title: str) -> tuple[list[str], dict[int, list[float]]]:
    lines = path.read_text(encoding="latin1").splitlines()
    start = next(i for i, x in enumerate(lines) if x.strip().startswith(title))
    names = [x.strip() for x in lines[start + 1].split(",")[1:]]
    rows: dict[int, list[float]] = {}
    for line in lines[start + 2 :]:
        parts = line.split(",")
        if not parts[0].strip().isdigit():
            break
        rows[int(parts[0])] = [float(x) for x in parts[1:]]
    return names, rows


def factors() -> tuple[dict[int, float], dict[int, float]]:
    market, bills = {}, {}
    path = DATA / "F-F_Research_Data_Factors.csv"
    for line in path.read_text(encoding="latin1").splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) == 5 and len(p[0]) == 6 and p[0].isdigit():
            market[int(p[0])] = float(p[1]) + float(p[4])
            bills[int(p[0])] = float(p[4])
    return market, bills


class Industries:
    """Value-weighted industry returns, cumulative logs, and market shares."""

    def __init__(self, filename: str):
        path = DATA / filename
        self.names, ret = french_block(
            path, "Average Value Weighted Returns -- Monthly"
        )
        _, firms = french_block(path, "Number of Firms in Portfolios")
        _, size = french_block(path, "Average Firm Size")
        market, bills = factors()
        self.months = sorted(set(ret) & set(market))
        r = np.array([ret[m] for m in self.months])
        self.missing = r < -99
        r = np.where(self.missing, np.nan, r)
        self.cum = self._cum(np.log1p(r / 100))
        self.mkt = self._cum(np.log1p(np.array([market[m] for m in self.months]) / 100))
        self.bills = self._cum(
            np.log1p(np.array([bills[m] for m in self.months]) / 100)
        )
        cap = np.array([np.multiply(firms[m], size[m]) for m in self.months])
        cap = np.where(cap > 0, cap, np.nan)
        self.share = cap / np.nansum(cap, axis=1, keepdims=True)
        self.gaps = np.vstack([np.zeros(r.shape[1]), np.cumsum(self.missing, axis=0)])

    @staticmethod
    def _cum(logs: np.ndarray) -> np.ndarray:
        zero = np.zeros((1, *logs.shape[1:]))
        return np.concatenate([zero, np.nancumsum(logs, axis=0)])

    def rel(self, i: int, a: int, b: int) -> float:
        """Log wealth of industry i over the market, months a..b-1."""
        if self.gaps[b, i] > self.gaps[a, i]:
            return math.nan
        return (self.cum[b, i] - self.cum[a, i]) - (self.mkt[b] - self.mkt[a])


def tech_study() -> dict:
    ind = Industries("10_Industry_Portfolios.csv")
    h = ind.names.index("HiTec")
    ms = ind.months

    def period(first: int, last: int) -> dict:
        a, b = ms.index(first), ms.index(last) + 1
        n = b - a

        def ann(c: np.ndarray) -> float:
            return 100 * math.expm1((c[b] - c[a]) * 12 / n)

        def grew(c: np.ndarray) -> float:
            return math.exp(c[b] - c[a])

        tech = ind.cum[:, h]
        return {
            "first": first,
            "last": last,
            "tech": round(ann(tech), 1),
            "market": round(ann(ind.mkt), 1),
            "bills": round(ann(ind.bills), 1),
            "techGrew": round(grew(tech), 1),
            "marketGrew": round(grew(ind.mkt), 1),
            "billsGrew": round(grew(ind.bills), 1),
            "ratio": round(math.exp(ind.rel(h, a, b)), 2),
        }

    def windows(start: int, years: int) -> dict:
        n = years * 12
        s0 = ms.index(start)
        rel = np.array([ind.rel(h, s, s + n) for s in range(s0, len(ms) - n + 1)])
        lo, hi = int(rel.argmin()), int(rel.argmax())
        return {
            "start": start,
            "years": years,
            "count": len(rel),
            "beatPct": round(100 * float((rel > 0).mean())),
            "median": round(math.exp(float(np.median(rel))), 2),
            # Averages and percentiles of ending wealth over the market's, not of logs,
            # so a few very large wins count in full.
            "mean": round(float(np.exp(rel).mean()), 2),
            "p10": round(float(np.percentile(np.exp(rel), 10)), 2),
            "p90": round(float(np.percentile(np.exp(rel), 90)), 2),
            "worst": {"start": ms[s0 + lo], "ratio": round(math.exp(rel[lo]), 2)},
            "best": {"start": ms[s0 + hi], "ratio": round(math.exp(rel[hi]), 2)},
        }

    # The most an all-tech portfolio could have beaten the market by from each date, if
    # every other stock had gone to zero: 1 / tech's share of market value.
    def ceiling(month: int) -> float:
        return round(1 / float(ind.share[ms.index(month), h]), 1)

    # One point per January start, for the chart.
    january = []
    for s, m in enumerate(ms):
        if m % 100 == 1 and s + 240 <= len(ms):
            january.append(
                {"start": m // 100, "ratio": round(math.exp(ind.rel(h, s, s + 240)), 3)}
            )

    peak = int(np.nanargmax(ind.share[:, h]))
    return {
        "through": ms[-1],
        "periods": {
            "pcEra": period(197001, 198912),
            "since1990": period(199001, ms[-1]),
            "since2000": period(200004, ms[-1]),
            "all": period(ms[0], ms[-1]),
        },
        "windows": {
            "all20": windows(ms[0], 20),
            "since1960_20": windows(196001, 20),
            "all10": windows(ms[0], 10),
            "since1960_10": windows(196001, 10),
        },
        "january20": january,
        "share": {
            str(m): round(100 * float(ind.share[ms.index(m), h]), 1)
            for m in (197001, 199001, 200003, 201612, ms[-1])
        },
        "ceiling": {str(m): ceiling(m) for m in (199001, ms[-1])},
        "sharePeak": {
            "month": ms[peak],
            "pct": round(100 * float(ind.share[peak, h]), 1),
        },
    }


def leader_study() -> dict:
    """Each month buy the industry with the best trailing return, hold 10 years."""
    ind = Industries("49_Industry_Portfolios.csv")
    k, t = len(ind.names), len(ind.months)
    variants = []
    for floor in (0, 0.01, 0.02, 0.03, 0.05):
        for years in (3, 5, 10):
            form, hold, out, pool = years * 12, 120, [], []
            for s in range(form, t - hold + 1):
                past = np.array(
                    [
                        ind.rel(i, s - form, s)
                        if ind.share[s, i] >= floor
                        else math.nan
                        for i in range(k)
                    ]
                )
                if np.isnan(past).all():
                    continue
                f = ind.rel(int(np.nanargmax(past)), s, s + hold)
                if not math.isnan(f):
                    out.append(f)
                # Every industry the rule could have picked that month, for comparison.
                pool += [
                    ind.rel(i, s, s + hold) for i in np.flatnonzero(~np.isnan(past))
                ]
            o, q = np.array(out), np.array(pool)
            variants.append(
                {
                    "minShare": floor,
                    "lookbackYears": years,
                    "months": len(o),
                    "beatPct": round(100 * float((o > 0).mean())),
                    "randomBeatPct": round(100 * float((q[~np.isnan(q)] > 0).mean())),
                    "median": round(math.exp(float(np.median(o))), 2),
                    # Average ending wealth over the market's, so big wins count in full.
                    "mean": round(float(np.exp(o).mean()), 2),
                }
            )
    # What the largest-industry version of the rule (5% floor) points to now.
    now = {
        str(y): ind.names[
            int(
                np.nanargmax(
                    [
                        ind.rel(i, t - 12 * y, t)
                        if ind.share[t - 1, i] >= 0.05
                        else math.nan
                        for i in range(k)
                    ]
                )
            )
        ]
        for y in (3, 5, 10)
    }
    every = [ind.rel(i, s, s + 120) for s in range(0, t - 119) for i in range(k)]
    every = np.array([x for x in every if not math.isnan(x)])
    return {
        "variants": variants,
        "beatPctRange": [
            min(v["beatPct"] for v in variants),
            max(v["beatPct"] for v in variants),
        ],
        "medianRange": [
            min(v["median"] for v in variants),
            max(v["median"] for v in variants),
        ],
        "meanRange": [
            min(v["mean"] for v in variants),
            max(v["mean"] for v in variants),
        ],
        "leaderNow": now,
        "anyIndustryBeatPct": round(100 * float((every > 0).mean())),
    }


# ---------------------------------------------------------- wealth creation


def wealth_file(year: int) -> list[tuple[str, float, datetime]]:
    wb = openpyxl.load_workbook(
        CACHE / f"wc{year}.xlsx", read_only=True, data_only=True
    )
    ws = next(w for w in wb.worksheets if w.title.startswith("WealthCreation"))
    rows = []
    for r in ws.iter_rows(min_row=3, values_only=True):
        # The 2019 file ends in a Total row with no dates; skip it.
        if r[0] and isinstance(r[1], (int, float)) and isinstance(r[4], datetime):
            first = r[4]
            if first.year > year:  # the 2016 file stores 1926-29 as 2026-29
                first = first.replace(year=first.year - 100)
            rows.append((str(r[0]).strip(), float(r[1]), first))
    return sorted(rows, key=lambda r: -r[1])


# Name in the 2016 file, name in the 2025 file, name to print. A selection chosen to
# show both kinds of leader, the ones already on top and the ones far down the list.
NAMES = [
    ("APPLE INC", "APPLE INC", "Apple"),
    ("MICROSOFT CORP", "MICROSOFT CORP", "Microsoft"),
    ("ALPHABET INC", "ALPHABET INC", "Alphabet"),
    ("NVIDIA CORP", "NVIDIA CORP", "Nvidia"),
    ("BROADCOM LTD", "BROADCOM INC", "Broadcom"),
    ("TESLA MOTORS INC", "TESLA INC", "Tesla"),
    ("MICRON TECHNOLOGY INC", "MICRON TECHNOLOGY INC", "Micron"),
    ("ADVANCED MICRO DEVICES INC", "ADVANCED MICRO DEVICES INC", "AMD"),
    ("EXXON MOBIL CORP", "EXXON MOBIL CORP", "Exxon Mobil"),
    ("GENERAL ELECTRIC CO", "GENERAL ELECTRIC CO", "General Electric"),
    ("INTEL CORP", "INTEL CORP", "Intel"),
]


def wealth_study() -> dict:
    files = {y: wealth_file(y) for y in (2016, 2019, 2022, 2024, 2025)}
    counts = {}
    for y, rows in files.items():
        total, run, half, full = sum(r[1] for r in rows), 0.0, None, None
        for i, r in enumerate(rows, 1):
            run += r[1]
            if half is None and run >= total / 2:
                half = i
            if run >= total:
                full = i
                break
        counts[str(y)] = {
            "firms": len(rows),
            "totalTrillion": round(total / 1e6, 1),
            "firmsForHalf": half,
            "firmsForAll": full,
        }

    # Wealth creation is stated in end-date dollars, so 2016's total has to grow at the
    # bill rate before it is subtracted from 2025's.
    _, bills = factors()
    grow = math.prod(1 + v / 100 for m, v in bills.items() if 201612 < m <= 202512)
    t16 = sum(r[1] for r in files[2016])
    t25 = sum(r[1] for r in files[2025])
    new = t25 - t16 * grow

    def cohort(rows: list, y0: int, y1: int) -> dict:
        v = [r[1] for r in rows if y0 <= r[2].year <= y1]
        return {
            "listed": f"{y0}-{y1}",
            "firms": len(v),
            "netTrillion": round(sum(v) / 1e6, 2),
            "gainersTrillion": round(sum(x for x in v if x > 0) / 1e6, 2),
            "losersTrillion": round(sum(x for x in v if x < 0) / 1e6, 2),
            "positivePct": round(100 * sum(x > 0 for x in v) / len(v)),
        }

    carve = [r for r in files[2025] if r[2].year >= 2017 and r[0] in CARVE_OUTS]
    fresh = sum(r[1] for r in files[2025] if r[2].year >= 2017)
    older = sorted(
        (r for r in files[2025] if 2007 <= r[2].year <= 2016), key=lambda r: -r[1]
    )
    rank16 = {r[0]: i for i, r in reversed(list(enumerate(files[2016], 1)))}
    rank25 = {r[0]: i for i, r in reversed(list(enumerate(files[2025], 1)))}
    amd = next(r for r in files[2016] if r[0].startswith("ADVANCED MICRO"))
    return {
        "counts": counts,
        "billGrowth2017to2025": round(grow, 4),
        "newWealthTrillion": round(new / 1e6, 1),
        "newListings": cohort(files[2025], 2017, 2025),
        "carveOuts": {
            "names": [r[0] for r in carve],
            "netTrillion": round(sum(r[1] for r in carve) / 1e6, 2),
            "newListingsWithoutThem": round(
                (fresh - sum(r[1] for r in carve)) / 1e6, 2
            ),
        },
        "earlierListingsTop3": {
            "names": [r[0] for r in older[:3]],
            "sharePct": round(
                100 * sum(r[1] for r in older[:3]) / sum(r[1] for r in older)
            ),
        },
        "earlierListingsAt2016": cohort(files[2016], 2007, 2016),
        "earlierListingsAt2025": cohort(files[2025], 2007, 2016),
        "ranks": [
            {"name": label, "rank2016": rank16[a], "rank2025": rank25[b]}
            for a, b, label in NAMES
        ],
        "amdLifetime2016Billion": round(amd[1] / 1e3, 1),
    }


# ------------------------------------------------------------- arithmetic


def skew_example() -> list[dict]:
    """100 equal stocks, one winner, the rest halve. How often must a five-stock
    picker hold the winner to match the index's expected log wealth?"""
    out = []
    for g in (100, 1_000, 1_000_000):
        index = (g + 99 * 0.5) / 100
        hit = (g + 4 * 0.5) / 5
        need = (math.log(index) - math.log(0.5)) / (math.log(hit) - math.log(0.5))
        average = (index - 0.5) / (hit - 0.5)
        out.append(
            {
                "winner": g,
                "index": round(index, 2),
                "hit": round(hit, 1),
                "needPct": round(100 * need),
                "needAveragePct": round(100 * average),
            }
        )
    return out


def tilt(share: float, moved: float) -> dict:
    c = CALC
    win = share * c["aiWin"] + (1 - share) * c["restWin"]
    lose = share * c["aiLose"] + (1 - share) * c["restLose"]
    pwin = (1 - moved) * win + moved * c["aiWin"]
    plose = (1 - moved) * lose + moved * c["aiLose"]
    # Log utility: halving wealth hurts as much as doubling it helps.
    up, down = math.log(pwin / win), math.log(lose / plose)
    # Relative risk aversion of 2, utility -1/wealth: halving hurts twice as much as
    # doubling helps.
    up2, down2 = 1 / win - 1 / pwin, 1 / plose - 1 / lose
    return {
        "share": share,
        "moved": moved,
        "shareAfter": round((1 - moved) * share + moved, 4),
        "winRatio": round(pwin / win, 4),
        "loseRatio": round(plose / lose, 4),
        "sureCautious": round(down / (up + down), 4),
        "sureMoreCautious": round(down2 / (up2 + down2), 4),
        "sureAverage": round((lose - plose) / ((pwin - win) + (lose - plose)), 4),
        "ceiling": round(1 / share, 4),
    }


def cited_arithmetic() -> dict:
    c, d = CITED, CITED["dxyz"]
    return {
        "vcIpo2026Trillion": round(c["vcIpo2026"] / 1e6, 2),
        "vcIpo1980to2025Trillion": round((c["vcIpoAll"] - c["vcIpo2026"]) / 1e6, 2),
        "vcIpo1980to2025RealTrillion": round(
            (c["vcIpoAllReal"] - c["vcIpo2026"]) / 1e6, 1
        ),
        "dxyz": {
            **d,
            "premiumMayPct": round(100 * (d["priceMay21"] / d["navMar31"] - 1)),
            "discountDecPct": round(100 * (1 - d["priceDec24"] / d["navSep30"])),
            "navChangePct": round(100 * (d["navSep30"] / d["navMar31"] - 1)),
            "priceChangePct": round(100 * (d["priceDec24"] / d["priceMay21"] - 1)),
        },
        # Tax on selling a position that is half gain, and the lead the new holding
        # then needs just to catch up. Ignores state tax.
        "switchTax": [
            {
                "ratePct": r,
                "costPct": round(r / 2, 1),
                "catchUpPct": round(100 * (1 / (1 - r / 200) - 1), 1),
            }
            for r in (15, 23.8)
        ],
    }


def main() -> None:
    result = {
        "tech": tech_study(),
        "leaders": leader_study(),
        "wealth": wealth_study(),
        "skew": skew_example(),
        "cited": cited_arithmetic(),
        "calculator": {
            "aiShare": AI_SHARE,
            "inputs": CALC,
            "vectors": [
                tilt(s, m) for s in AI_SHARE.values() for m in (0.1, 0.25, 0.5, 1.0)
            ],
        },
    }
    text = json.dumps(result, indent=2) + "\n"
    print(text, end="")
    if "--write" in sys.argv:
        (HERE / "output").mkdir(exist_ok=True)
        (HERE / "output" / "index-funds-age-of-ai.json").write_text(text)


if __name__ == "__main__":
    main()
