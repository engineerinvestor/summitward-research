"""US momentum before, during and after Morningstar's original star rating.

Supports https://summitward.com/learn/is-momentum-investing-dead.

Requires numpy.

Question. Ben-David, Li, Rossi and Song (2024) argue that Morningstar's June
2002 change to its star rating removed a source of US stock momentum. Their US
sample starts in 1987. This script asks two things the paper does not test:
  1. What did US momentum earn before star ratings existed (1927 to 1984)?
  2. If the break date is treated as unknown, do the data pick June 2002?
It also compares momentum outside the US and the other US factors over the same
dates, and rebuilds the 1940-2023 chart in the Wall Street Journal (Mark
Hulbert, December 3, 2023) from public data.

Eras.
  before     1927-01 to 1984-12   no star ratings
  ratings    1985-01 to 2002-06   original rating (Morningstar: debuted 1985)
  after      2002-07 to the last month in the files

Sources (committed in ./data/): Ken French data library, CRSP 202610 cut.
  F-F_Momentum_Factor               US momentum factor (Mom)
  10_Portfolios_Prior_12_2          US momentum deciles, value weighted
  6_Portfolios_ME_Prior_12_2        US size x momentum, value weighted
  F-F_Research_Data_Factors         US market, value (HML) since 1926, T-bills
  F-F_Research_Data_5_Factors_2x3   US five factors since 1963
  Developed_ex_US_5_Factors, {region}_Mom_Factor, Emerging_MOM_Factor
Federal Reserve Z.1 year-end levels, read from FRED (./data/z1_fund_share.csv):
  BOGZ1LM653064100A mutual funds' corporate equities
  BOGZ1LM893064105A all corporate equities

Methods. Averages are arithmetic, in percent a month, with Newey-West
(Bartlett) standard errors, 6 lags; 12 lags are printed as a check. Changes
between two non-overlapping periods add the two squared standard errors.
US-minus-foreign changes use the month-by-month difference. The break-date
p-value is a circular block bootstrap (12-month blocks) of the largest |t|
over every split between 15% and 85% of the sample. All returns are gross of
trading costs, taxes and short-sale fees. They describe named past windows and
are not forecasts.

    python3 analyze.py            # use ./data
    python3 analyze.py --refresh  # download the source files again
"""

from __future__ import annotations

import csv
import io
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "output"
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{}_CSV.zip"
FILES = [
    "F-F_Momentum_Factor",
    "10_Portfolios_Prior_12_2",
    "6_Portfolios_ME_Prior_12_2",
    "F-F_Research_Data_Factors",
    "F-F_Research_Data_5_Factors_2x3",
    "Developed_ex_US_5_Factors",
    "Developed_ex_US_Mom_Factor",
    "Europe_Mom_Factor",
    "Japan_Mom_Factor",
    "Asia_Pacific_ex_Japan_MOM_Factor",
    "Emerging_MOM_Factor",
]
LAGS = 6
BEFORE = ("192701", "198412")
RATINGS = ("198501", "200206")
AFTER_START = "200207"
INTL_START = "199011"  # first month of French's developed ex-US momentum
WSJ_END = "202310"  # last full month before the December 3, 2023 column
CRASH = ("200903", "200905")
SCAN_START = "196307"  # start of French's five-factor sample
# Months at which the market slope may change, three versions
SLOPES = {
    "by_era": ["194001", AFTER_START],
    "by_decade": [f"{y}01" for y in range(1930, 2030, 10)],
    "by_5_years": [f"{y}01" for y in range(1930, 2030, 5)],
}
BUBBLE = ("199801", "200012")
BLOCK, DRAWS, SEED = 12, 20_000, 20021
# From ../engineer-investor-factor-model/output/momentum_sleeve.txt: MTUM minus
# VTI on French's US factors, May 2013 to October 2026. The shortfall is the
# regression constant, fees included (t -0.57).
MTUM_LOADING, MTUM_SHORTFALL, ADDED_FEE, SLEEVE = 0.45, 0.87, 0.12, 0.10
MTUM_SHORTFALL_T, MTUM_LOADING_RANGE = 0.57, (0.33, 0.56)  # same source
MTUM_OTHER = {"SMB": -0.15, "HML": -0.03, "RMW": -0.30, "CMA": 0.07}

Series = dict[str, float]


def refresh() -> None:
    DATA.mkdir(exist_ok=True)
    for name in FILES:
        req = urllib.request.Request(
            FRENCH.format(name), headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
        (DATA / f"{name}.csv").write_bytes(z.read(z.namelist()[0]))


def table(name: str, heading: str = "") -> dict[str, list[float]]:
    """First block of YYYYMM rows, or the block after a line containing heading."""
    lines = (DATA / f"{name}.csv").read_text(encoding="latin1").splitlines()
    if heading:
        first = next(i for i, s in enumerate(lines) if heading in s)
        lines = lines[first:]
    out: dict[str, list[float]] = {}
    for line in lines:
        cells = [c.strip() for c in line.split(",")]
        if re.fullmatch(r"\d{6}", cells[0]) and len(cells) > 1:
            row = [float(c) for c in cells[1:] if c]
            if min(row) <= -99:
                raise ValueError(f"missing value in {name} {cells[0]}")
            out[cells[0]] = row
        elif out:
            break
    return out


def col(rows: dict[str, list[float]], i: int) -> Series:
    return {k: v[i] for k, v in rows.items()}


def cut(s: Series, a: str, b: str) -> np.ndarray:
    return np.array([s[k] for k in sorted(s) if a <= k <= b])


def nw(x: np.ndarray, lags: int = LAGS) -> tuple[float, float]:
    """Mean and its Newey-West standard error."""
    n, e = len(x), x - x.mean()
    s = e @ e / n
    for k in range(1, lags + 1):
        s += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return float(x.mean()), float(np.sqrt(s / n))


def stat(x: np.ndarray, lags: int = LAGS) -> dict:
    m, se = nw(x, lags)
    return {
        "mean": round(m, 3),
        "se": round(se, 3),
        "t": round(m / se, 2),
        "lo": round(m - 1.96 * se, 3),
        "hi": round(m + 1.96 * se, 3),
        "n": len(x),
    }


def change(later: np.ndarray, earlier: np.ndarray, lags: int = LAGS) -> dict:
    (a, sa), (b, sb) = nw(later, lags), nw(earlier, lags)
    d, se = a - b, float(np.hypot(sa, sb))
    return {
        "diff": round(d, 3),
        "se": round(se, 3),
        "t": round(d / se, 2),
        "lo": round(d - 1.96 * se, 2),
        "hi": round(d + 1.96 * se, 2),
    }


def without_market(y: Series, market: Series, a: str, b: str, edges: list) -> Series:
    """y less its fitted market part, so the mean is the adjusted average."""
    keys = [k for k in sorted(y) if k in market and a <= k <= b]
    part = np.array([sum(k >= e for e in edges) for k in keys])
    m = np.array([market[k] for k in keys])
    v = np.array([y[k] for k in keys])
    cols = np.column_stack([m * (part == g) for g in set(part)])
    x = np.column_stack([np.ones(len(keys)), cols])
    slopes = np.linalg.lstsq(x, v, rcond=None)[0][1:]
    return dict(zip(keys, v - cols @ slopes, strict=True))


def market_adjusted(y: Series, market: Series, a: str, b: str, edges: list) -> dict:
    """Intercept of y on the market's excess return, Newey-West errors.

    The slope is re-estimated from each month in `edges`. Momentum's slope has
    changed a lot (-0.56 in 1927-39, -0.01 in 1940-84), and forcing one slope on
    a period that spans such a change distorts the intercept.
    """
    keys = [k for k in sorted(y) if k in market and a <= k <= b]
    v = np.array([y[k] for k in keys])
    m = np.array([market[k] for k in keys])
    part = np.array([sum(k >= e for e in edges) for k in keys])
    x = np.column_stack([np.ones(len(keys))] + [m * (part == g) for g in set(part)])
    inv = np.linalg.inv(x.T @ x)
    coef = inv @ x.T @ v
    u = x * (v - x @ coef)[:, None]
    meat = u.T @ u
    for k in range(1, LAGS + 1):
        g = u[k:].T @ u[:-k]
        meat += (1 - k / (LAGS + 1)) * (g + g.T)
    c, se = float(coef[0]), float((inv @ meat @ inv)[0, 0] ** 0.5)
    return {"mean": round(c, 3), "se": round(se, 3), "t": round(c / se, 2)}


def gap(a: dict, b: dict) -> dict:
    """Difference between two estimates from non-overlapping periods."""
    d, se = a["mean"] - b["mean"], float(np.hypot(a["se"], b["se"]))
    return {
        "diff": round(d, 2),
        "se": round(se, 2),
        "t": round(d / se, 2),
        "lo": round(d - 1.96 * se, 2),
        "hi": round(d + 1.96 * se, 2),
    }


def cagr(x: np.ndarray) -> float:
    """Annual rate from compounding a percent-a-month spread."""
    return round(float((np.prod(1 + x / 100) ** (12 / len(x)) - 1) * 100), 1)


def split_ts(x: np.ndarray, splits: range) -> np.ndarray:
    return np.array([change(x[i:], x[:i])["t"] for i in splits])


def all_t(x: np.ndarray, splits: range) -> np.ndarray:
    """t of the change at every split, for each row of x. Same formula as nw()."""
    i = np.array(splits)
    n = x.shape[1]

    def prefix(v: np.ndarray) -> np.ndarray:
        return np.concatenate([np.zeros((len(v), 1)), np.cumsum(v, axis=1)], axis=1)

    s = prefix(x)
    total = 0.0
    means = []
    for a, b in ((np.zeros_like(i), i), (i, np.full_like(i, n))):
        m = b - a
        mu = (s[:, b] - s[:, a]) / m
        var = 0.0
        for lag in range(LAGS + 1):
            c = prefix(x[:, lag:] * x[:, : n - lag])
            cross = c[:, b - lag] - c[:, a]
            ends = s[:, b] - s[:, a + lag] + s[:, b - lag] - s[:, a]
            g = cross - mu * ends + (m - lag) * mu**2
            var = var + (1 if lag == 0 else 2 * (1 - lag / (LAGS + 1))) * g
        means.append(mu)
        total = total + var / m**2
    return (means[1] - means[0]) / np.sqrt(total)


def max_abs_t(x: np.ndarray, splits: range) -> np.ndarray:
    return np.abs(all_t(x, splits)).max(axis=1)


def best_split(s: Series, start: str) -> str:
    keys = [k for k in sorted(s) if k >= start]
    x = np.array([s[k] for k in keys])
    splits = range(int(0.15 * len(x)), int(0.85 * len(x)))
    return keys[splits[int(all_t(x[None, :], splits)[0].argmin())]]


def planted_break(x: np.ndarray, splits: range, reform: int, at: int | None) -> float:
    """How often the sharpest drop lands within 12 months of the reform.

    The simulated break has the observed size and sits at `at`, or nowhere.
    """
    rng = np.random.default_rng(SEED)
    n = len(x)
    before, after = x[:reform].mean(), x[reform:].mean()
    noise = np.concatenate([x[:reform] - before, x[reform:] - after])
    step = np.zeros(n)
    if at is not None:
        step[at:] = after - before
    hits = []
    for _ in range(12):
        starts = rng.integers(0, n, (500, n // BLOCK + 1))
        idx = (starts[:, :, None] + np.arange(BLOCK)).reshape(500, -1)[:, :n] % n
        t = all_t(noise[idx] + step, splits)
        hits.append(np.abs(np.array(splits)[t.argmin(axis=1)] - reform) <= 12)
    return round(float(np.concatenate(hits).mean()), 2)


def bootstrap_p(x: np.ndarray, splits: range, block: int) -> tuple[float, float]:
    rng = np.random.default_rng(SEED)
    n = len(x)
    observed = float(max_abs_t(x[None, :], splits)[0])
    hits = 0
    for _ in range(DRAWS // 500):
        starts = rng.integers(0, n, (500, n // block + 1))
        idx = (starts[:, :, None] + np.arange(block)).reshape(500, -1)[:, :n] % n
        hits += int((max_abs_t(x[idx], splits) >= observed).sum())
    return observed, (hits + 1) / (DRAWS + 1)


def main() -> None:
    if "--refresh" in sys.argv:
        refresh()
    OUT.mkdir(exist_ok=True)
    mom = col(table("F-F_Momentum_Factor"), 0)
    dec = table("10_Portfolios_Prior_12_2", "Value Weight")
    spread = {k: v[-1] - v[0] for k, v in dec.items()}
    ff3 = table("F-F_Research_Data_Factors")
    ff5 = table("F-F_Research_Data_5_Factors_2x3")
    dx5 = table("Developed_ex_US_5_Factors")
    six = table("6_Portfolios_ME_Prior_12_2", "Value Weighted")
    end = max(mom)
    after = (AFTER_START, end)
    eras = {"before": BEFORE, "ratings": RATINGS, "after": after}
    res: dict = {"meta": {"end": end, "lags": LAGS}}

    # 1. US momentum by era
    res["us"] = {k: stat(cut(mom, *w)) for k, w in eras.items()}
    res["us_12_lags"] = {k: stat(cut(mom, *w), 12) for k, w in eras.items()}
    res["us_full"] = stat(cut(mom, "192701", end))
    res["us_1927_1939"] = stat(cut(mom, "192701", "193912"))
    res["us_1940_1984"] = stat(cut(mom, "194001", "198412"))
    res["us_1963_1984"] = stat(cut(mom, "196307", "198412"))
    res["us_changes"] = {
        "ratings_minus_before": change(cut(mom, *RATINGS), cut(mom, *BEFORE)),
        "after_minus_ratings": change(cut(mom, *after), cut(mom, *RATINGS)),
        "after_minus_before": change(cut(mom, *after), cut(mom, *BEFORE)),
    }
    no_crash = {k: v for k, v in mom.items() if not CRASH[0] <= k <= CRASH[1]}
    res["us_after_ex_crash"] = stat(cut(no_crash, *after))
    res["us_change_ex_crash"] = change(cut(no_crash, *after), cut(no_crash, *BEFORE))
    res["crash_months"] = {k: mom[k] for k in sorted(mom) if CRASH[0] <= k <= CRASH[1]}
    usm = col(ff3, 0)
    res["us_adjusted"] = {}
    for name, edges in SLOPES.items():
        adj = {k: market_adjusted(mom, usm, *w, edges) for k, w in eras.items()}
        res["us_adjusted"][name] = adj | {
            "after_minus_before": gap(adj["after"], adj["before"])
        }
    res["us_1985_1997"] = stat(cut(mom, "198501", "199712"))
    res["us_1998_200206"] = stat(cut(mom, "199801", RATINGS[1]))
    calm = cut(
        {k: v for k, v in mom.items() if not BUBBLE[0] <= k <= BUBBLE[1]}, *RATINGS
    )
    up = change(calm, cut(mom, *BEFORE))["diff"]
    down = change(cut(mom, *after), calm)["diff"]
    res["ratings_ex_1998_2000"] = {
        "minus_before": up,
        "after_minus": down,
        "ratio": round(-up / down, 2),
    }
    full = res["us_full"]["mean"]
    res["half_premium"] = {"month": round(full / 2, 2), "year": round(full * 6, 1)}

    # What a 10% MTUM sleeve taken from VTI adds, in points a year
    premiums = {
        "long_run": full * 12,
        "half": full * 6,
        "since_2002": res["us"]["after"]["mean"] * 12,
        "zero": 0.0,
        "low_end": res["us"]["after"]["lo"] * 12,
    }
    res["sleeve"] = {
        k: {
            "premium": round(v, 1),
            "after_fee": round(SLEEVE * (MTUM_LOADING * v - ADDED_FEE), 2),
            "with_shortfall": round(SLEEVE * (MTUM_LOADING * v - MTUM_SHORTFALL), 2),
        }
        for k, v in premiums.items()
    }

    half_width = 1.96 * MTUM_SHORTFALL / MTUM_SHORTFALL_T
    res["mtum"] = {
        "loading": [MTUM_LOADING, *MTUM_LOADING_RANGE],
        "gap": [
            -MTUM_SHORTFALL,
            round(-MTUM_SHORTFALL - half_width, 1),
            round(-MTUM_SHORTFALL + half_width, 1),
        ],
    }

    # 2. The WSJ chart: top minus bottom decile, compounded
    res["wsj"] = {
        "1927_1939": cagr(cut(spread, "192701", "193912")),
        "1940_200206": cagr(cut(spread, "194001", "200206")),
        "1940_1984": cagr(cut(spread, "194001", "198412")),
        "1985_200206": cagr(cut(spread, *RATINGS)),
        "200207_202310": cagr(cut(spread, AFTER_START, WSJ_END)),
        "200207_end": cagr(cut(spread, *after)),
        "200207_202310_mean_month": stat(cut(spread, AFTER_START, WSJ_END))["mean"],
    }
    mkt = {k: v[0] + v[3] for k, v in ff3.items()}
    sides = {
        "winners": {k: v[-1] for k, v in dec.items()},
        "market": mkt,
        "losers": {k: v[0] for k, v in dec.items()},
    }
    windows = {
        "1927_1939": ("192701", "193912"),
        "1940_200206": ("194001", "200206"),
        "200207_202310": (AFTER_START, WSJ_END),
        "200207_end": after,
    }
    res["deciles"] = {
        w: {k: cagr(cut(s, *p)) for k, s in sides.items()} for w, p in windows.items()
    }
    res["decile_mean_year_200207_202310"] = {
        k: round(float(cut(s, AFTER_START, WSJ_END).mean() * 12), 1)
        for k, s in sides.items()
    }
    res["spread_sd_year"] = round(float(cut(spread, *after).std() * 12**0.5), 1)
    res["crash_2009"] = {
        k: round(float(np.prod(1 + cut(s, *CRASH) / 100) - 1) * 100)
        for k, s in sides.items()
    }
    crash_1932 = {k: v for k, v in spread.items() if k not in ("193207", "193208")}
    res["wsj"]["1927_1939_without_jul_aug_1932"] = cagr(
        cut(crash_1932, "192701", "193912")
    )
    level, line = 1.0, []
    for k in sorted(spread):
        level *= 1 + spread[k] / 100
        if k[4:] in ("03", "06", "09", "12") or k == end:
            line.append([f"{k[:4]}-{k[4:]}", float(f"{level:.4g}")])

    # 3. Outside the US
    regions = {
        "us": mom,
        "devx": col(table("Developed_ex_US_Mom_Factor"), 0),
        "europe": col(table("Europe_Mom_Factor"), 0),
        "asia": col(table("Asia_Pacific_ex_Japan_MOM_Factor"), 0),
        "japan": col(table("Japan_Mom_Factor"), 0),
        "em": col(table("Emerging_MOM_Factor"), 0),
    }
    pre = (INTL_START, RATINGS[1])
    res["regions"] = {
        k: {
            "pre": stat(cut(s, *pre)),
            "post": stat(cut(s, *after)),
            "change": change(cut(s, *after), cut(s, *pre)),
        }
        for k, s in regions.items()
    }
    res["devx_since_2007"] = stat(cut(regions["devx"], "200701", end))
    res["us_minus"] = {}
    for k in ("devx", "em"):
        lead = {m: mom[m] - regions[k][m] for m in mom if m in regions[k]}
        res["us_minus"][k] = change(cut(lead, *after), cut(lead, *pre))
    res["regions_adjusted"] = {
        name: {
            k: {
                "pre": market_adjusted(y, m, *pre, edges)["mean"],
                "post": market_adjusted(y, m, *after, edges)["mean"],
            }
            for k, y, m in (
                ("us", mom, usm),
                ("devx", regions["devx"], col(dx5, 0)),
            )
        }
        for name, edges in SLOPES.items()
    }
    res["us_minus_devx_adjusted"] = {}
    for name, edges in SLOPES.items():
        lead = []
        for w in (pre, after):
            u = without_market(mom, usm, *w, edges)
            d = without_market(regions["devx"], col(dx5, 0), *w, edges)
            lead.append(np.array([u[k] - d[k] for k in sorted(u) if k in d]))
        res["us_minus_devx_adjusted"][name] = change(lead[1], lead[0])
    res["value_momentum_correlation"] = {}
    for k, s, h in (
        ("us", mom, col(ff5, 2)),
        ("devx", regions["devx"], col(dx5, 2)),
    ):
        both = np.corrcoef(cut(s, *after), cut(h, *after))
        res["value_momentum_correlation"][k] = round(float(both[0, 1]), 2)

    # 4. Other factors over the same dates
    names = {"SMB": 1, "HML": 2, "RMW": 3, "CMA": 4}
    us_f = {n: col(ff5, i) for n, i in names.items()}
    dx_f = {n: col(dx5, i) for n, i in names.items()}
    res["others"] = {
        n: {
            "us_1963_1984": stat(cut(us_f[n], "196307", "198412")),
            "us_ratings": stat(cut(us_f[n], *RATINGS)),
            "us_pre": stat(cut(us_f[n], *pre)),
            "us_post": stat(cut(us_f[n], *after)),
            "us_change": change(cut(us_f[n], *after), cut(us_f[n], *RATINGS)),
            "us_change_since_1963": change(
                cut(us_f[n], *after), cut(us_f[n], "196307", RATINGS[1])
            ),
            "devx_pre": stat(cut(dx_f[n], *pre)),
            "devx_post": stat(cut(dx_f[n], *after)),
        }
        for n in names
    }
    # The half-premium sleeve with MTUM's other style exposures counted too
    other = sum(
        b * stat(cut(us_f[n], "196307", end))["mean"] * 6 for n, b in MTUM_OTHER.items()
    )
    res["sleeve_half_all_styles"] = {
        "after_fee": round(SLEEVE * (MTUM_LOADING * full * 6 + other - ADDED_FEE), 2),
        "with_shortfall": round(
            SLEEVE * (MTUM_LOADING * full * 6 + other - MTUM_SHORTFALL), 2
        ),
    }
    res["hml_before"] = stat(cut(col(ff3, 2), *BEFORE))
    rel = {m: mom[m] - np.mean([us_f[n][m] for n in names]) for m in us_f["SMB"]}
    res["mom_minus_other_four"] = {
        a: change(cut(rel, *after), cut(rel, a, RATINGS[1]))
        for a in ("196307", "198501", INTL_START)
    }

    # 5. Winners against the market, the part a long-only fund holds
    big = {k: six[k][5] - mkt[k] for k in six if k in mkt}
    both = {k: (six[k][2] + six[k][5]) / 2 - mkt[k] for k in six if k in mkt}
    res["big_winners_minus_market"] = {k: stat(cut(big, *w)) for k, w in eras.items()}
    res["winners_minus_market"] = {k: stat(cut(both, *w)) for k, w in eras.items()}
    parts = {
        "small_winners_minus_neutral": lambda k: six[k][2] - six[k][1],
        "small_neutral_minus_losers": lambda k: six[k][1] - six[k][0],
        "small_spread": lambda k: six[k][2] - six[k][0],
        "large_spread": lambda k: six[k][5] - six[k][3],
    }
    small = {k: v[2] - v[0] for k, v in six.items()}
    res["small_spread_change_from_1963"] = change(
        cut(small, *RATINGS), cut(small, "196307", BEFORE[1])
    )
    for name, f in parts.items():
        s = {k: f(k) for k in six if k in mkt}
        res[name] = {k: stat(cut(s, *w)) for k, w in eras.items()}
        res[name]["ratings_minus_before"] = change(cut(s, *RATINGS), cut(s, *BEFORE))

    # 6. Break date treated as unknown
    keys = [k for k in sorted(mom) if k >= SCAN_START]
    x = np.array([mom[k] for k in keys])
    splits = range(int(0.15 * len(x)), int(0.85 * len(x)))
    ts = split_ts(x, splits)
    order = np.argsort(ts)
    observed, p = bootstrap_p(x, splits, BLOCK)
    assert abs(observed - np.abs(ts).max()) < 0.006  # the two formulas agree
    clear = [keys[i] for i, t in zip(splits, ts, strict=True) if t <= -2]
    i0 = keys.index(AFTER_START)
    res["break"] = {
        "first_split": keys[splits[0]],
        "last_split": keys[splits[-1]],
        "best": [[keys[splits[i]], round(float(ts[i]), 2)] for i in order[:5]],
        "at_reform": round(float(ts[i0 - splits[0]]), 2),
        "sup_abs_t": round(observed, 2),
        "sharpest_within_12_months": {
            "break_200207": planted_break(x, splits, i0, i0),
            "break_200101": planted_break(x, splits, i0, keys.index("200101")),
            "no_break": planted_break(x, splits, i0, None),
        },
        "best_from_1927": best_split(mom, "192701"),
        "bootstrap_p": round(p, 3),
        "bootstrap_p_by_block": {
            b: round(bootstrap_p(x, splits, b)[1], 3) for b in (1, 24)
        },
        "splits_with_t_below_minus_2": [clear[0], clear[-1], len(clear)],
        "by_january": {
            keys[i]: round(float(t), 2)
            for i, t in zip(splits, ts, strict=True)
            if keys[i].endswith("01")
        },
    }

    # 7. How much of the market funds owned
    share_file = DATA / "z1_fund_share.csv"
    if share_file.exists():
        with share_file.open() as f:
            res["fund_share"] = {
                r["year"]: round(100 * float(r["funds"]) / float(r["total"]), 1)
                for r in csv.DictReader(f)
            }

    (OUT / "results.json").write_text(json.dumps(res, indent=1) + "\n")
    site = {k: v for k, v in res.items() if k != "us_12_lags"} | {"line": line}
    (OUT / "site.json").write_text(json.dumps(site, separators=(",", ":")) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
