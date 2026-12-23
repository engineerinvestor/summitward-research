"""2026 factor review: what the academic factors earned, what factor funds
returned, and whether each fund did what its earlier exposures implied.

Supports https://summitward.com/learn/2026-factor-investing-review.

    pip install numpy pandas yfinance
    python3 review.py                 # latest common close
    python3 review.py --asof 2026-12-31

Inputs
  * Kenneth R. French Data Library, monthly, percent. Downloaded on first run
    into ./data/ (committed, with the vintage line French writes at the top);
    pass --refresh to replace them.
  * Yahoo Finance closes and distributions, cached in ./.cache/ (not
    committed). Total returns are built as (close + distribution) / previous
    close. Yahoo's adjusted close is not used.
  * ISSUER and MISSING below: issuer NAV returns and distributions that Yahoo
    had not recorded, typed in with their source.

Grading rules (fixed on Dec 22, 2026, before the full table was run; rule 4 was
amended later that day, see below; do not change them when later months arrive)
  1. Loadings: ordinary least squares of monthly fund return minus the T-bill
     return on the five Fama-French factors plus momentum, using the 60 months
     ending December 2025, or the fund's whole life if shorter. A fund with
     fewer than 36 months is shown without a grade.
  2. Factors: U.S. factors for U.S. funds, developed ex-U.S. for developed
     ex-U.S. funds, emerging for emerging, developed for global funds (a rough
     match, since those funds also hold emerging markets).
  3. Implied return: T-bill return plus loadings times the 2026 factor returns.
     The estimated intercept is not credited to the fund.
  4. Gap: actual minus implied, both compounded. It equals a weighted sum of
     the monthly differences, and its standard error applies the same weights to
     the fund's month-to-month residual and to the uncertainty in the loadings.
  5. Verdict on |gap / standard error|: under 1 "in line", 1 to 2 "normal
     error", over 2 "outside" (the guide prints "large gap").
  6. The same rules are applied to every earlier year with enough history, so
     the reader can see how often the bands held.

Amendment to rule 4. The first edition summed the monthly differences, so the
gap did not equal the two compounded returns printed beside it (MTUM: 14.4
implied, 14.0 actual, gap +1.6). The change moves one verdict, AVEM from in line
(0.99) to normal error (1.07), and none into or out of "outside". The original
measure is still written to results.json (gap_summed, z_summed,
verdict_summed).

Added after the first full run, and labeled that way in the guide: the split of
the value premium into large and small companies (1b), the U.S. grades with that
split (3b), the Micron, South Korea and emerging-market checks (3c), other
windows and benchmarks (3d), and the comparisons for the stacked funds (5). They
explain gaps already seen, so they are not evidence that the original bands were
right or wrong.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import urllib.request
import zipfile
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA, CACHE, OUT = HERE / "data", HERE / ".cache", HERE / "output"
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{}_CSV.zip"
FACTORS = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "MOM"]
STYLE = FACTORS[1:]
REGIONS = {
    "us": ("F-F_Research_Data_5_Factors_2x3", "F-F_Momentum_Factor"),
    "dev": ("Developed_5_Factors", "Developed_Mom_Factor"),
    "devx": ("Developed_ex_US_5_Factors", "Developed_ex_US_Mom_Factor"),
    "em": ("Emerging_5_Factors", "Emerging_MOM_Factor"),
}
SIX = {
    "us": "6_Portfolios_2x3",
    "devx": "Developed_ex_US_6_Portfolios_ME_BE-ME",
    "em": "Emerging_Markets_6_Portfolios_ME_BE-ME",
}
YEAR = 2026
HIST_START = 1991  # first year with every region's market, size and value data

# ticker: (family, what it holds, factor region)
FUNDS = {
    "VTI": ("Vanguard", "Total U.S. market", "us"),
    "AVUV": ("Avantis", "U.S. small value", "us"),
    "DFSVX": ("Dimensional", "U.S. small value", "us"),
    "VBR": ("Vanguard", "U.S. small value index", "us"),
    "AVLV": ("Avantis", "U.S. large value", "us"),
    "DFUV": ("Dimensional", "U.S. large value", "us"),
    "DFAC": ("Dimensional", "U.S. core, mild tilt", "us"),
    "VLUE": ("iShares", "U.S. value index", "us"),
    "MTUM": ("iShares", "U.S. momentum index", "us"),
    "QUAL": ("iShares", "U.S. quality index", "us"),
    "VEA": ("Vanguard", "Developed ex-U.S. market", "devx"),
    "AVDV": ("Avantis", "Developed ex-U.S. small value", "devx"),
    "DISV": ("Dimensional", "Developed ex-U.S. small value", "devx"),
    "AVIV": ("Avantis", "Developed ex-U.S. large value", "devx"),
    "DFIV": ("Dimensional", "Developed ex-U.S. large value", "devx"),
    "VWO": ("Vanguard", "Emerging market", "em"),
    "AVEM": ("Avantis", "Emerging core, mild tilt", "em"),
    "AVES": ("Avantis", "Emerging value", "em"),
    "DFEV": ("Dimensional", "Emerging value", "em"),
    "VT": ("Vanguard", "Total world market", "dev"),
    "AVGE": ("Avantis", "Global core, mild tilt", "dev"),
    "AVGV": ("Avantis", "Global value", "dev"),
}
# Longer-lived relatives, used only to test the method on earlier years.
CALIBRATION = {
    "IWN": "us", "VTV": "us", "USMV": "us", "EFV": "devx", "DISVX": "devx",
    "DFIVX": "devx", "DFEVX": "em",
}  # fmt: skip
STACKED = {
    "RSST": ("SPY", "U.S. stocks", "Trend following"),
    "RSSB": ("VT", "Global stocks", "Treasury futures"),
    "RSSY": ("SPY", "U.S. stocks", "Futures carry"),
    "RSSX": ("SPY", "U.S. stocks", "Gold and bitcoin"),
}
ASSETS = {
    "VT": "World stocks", "VTI": "U.S. stocks", "VXUS": "International stocks",
    "BND": "U.S. bonds", "SGOV": "Treasury bills", "GLD": "Gold",
    "BCI": "Commodities (broad)", "DBC": "Commodities (oil-heavy)",
    "IBIT": "Bitcoin", "EWY": "South Korea", "EWT": "Taiwan", "EWJ": "Japan",
    "EWU": "United Kingdom", "EWG": "Germany", "INDA": "India",
    "MCHI": "China", "EIDO": "Indonesia",
}  # fmt: skip
OTHER = [
    "DFSV", "SPY", "DBMF", "KMLM", "CTA", "IEF", "BIL", "AGG", "RSBT", "RSBY",
    "KRE", "IWO", "MU", "IDEV", "^GSPC", "^SP500TR",
]  # fmt: skip
# Stock fund plus one other fund minus Treasury bills, rebalanced daily.
HOMEMADE = {
    "RSST": [("SPY", "DBMF"), ("SPY", "KMLM"), ("SPY", "CTA")],
    "RSSB": [("VT", "IEF")],
}
# The issuer's bond versions of the same second layers.
SISTERS = {"RSST": ("RSBT", "AGG"), "RSSY": ("RSBY", "AGG")}
# South Korea's share of VEA on Sep 30, 2026, percent of common stock, from
# Vanguard fact sheet F0936. French's developed markets leave South Korea out.
VEA_KOREA_SEP30 = 9.2
# Emerging-market funds on Sep 30, 2026, percent of the fund, from the Avantis
# and Dimensional quarterly fact sheets. FTSE classes South Korea as developed,
# and it is not among the ten largest markets on VWO's fact sheet (F0964).
# AVES's tenth-largest holding is 0.88%, and neither Korean stock is above it.
EM_SEP30 = {
    "AVEM": {"korea": 20.54, "avg_cap_bn": 443.0, "000660.KS": 5.95, "005930.KS": 5.54},
    "DFEV": {"korea": 21.16, "avg_cap_bn": 146.6, "000660.KS": 5.68, "005930.KS": 2.60},
    "AVES": {"korea": 20.65, "avg_cap_bn": 18.1},
}
KOREAN = {"000660.KS": "SK hynix", "005930.KS": "Samsung Electronics"}

# Declared amounts read Dec 22, 2026.
SA = "https://stockanalysis.com/etf/{}/dividend/"
# Distributions Yahoo had not recorded when this was run. Applied only when
# Yahoo shows nothing within three days of the ex-date.
MISSING = {
    "AVUV": ("2026-12-16", 0.5969, SA.format("avuv")),
    "AVDV": ("2026-12-16", 0.9047, SA.format("avdv")),
    "AVES": ("2026-12-16", 0.3686, SA.format("aves")),
    "AVLV": ("2026-12-16", 0.3604, SA.format("avlv")),
    "AVGV": ("2026-12-18", 0.42, SA.format("avgv")),
    "AVGE": ("2026-12-18", 0.4546, SA.format("avge")),
    "AVIV": ("2026-12-16", 0.4025, SA.format("aviv")),
    "AVEM": ("2026-12-16", 0.5605, SA.format("avem")),
    "DFAC": ("2026-12-10", 0.1296, SA.format("dfac")),
    "DFSVX": (
        "2026-12-15",
        0.29037,
        "https://stockanalysis.com/quote/mutf/DFSVX/dividend/",
    ),
    "VT": ("2026-12-18", 1.1642, SA.format("vt")),
    "VEA": ("2026-12-18", 1.2198, SA.format("vea")),
    "VWO": ("2026-12-18", 1.0648, SA.format("vwo")),
    "BND": ("2026-12-17", 0.264, SA.format("bnd")),
}
# Issuer NAV total return, percent, year to date through Nov 30, 2026.
ISSUER_YTD_NOV = {
    "AVUV": 17.96, "AVDV": 8.74, "AVES": 2.51, "AVLV": 22.20, "AVGV": 14.88,
    "AVGE": 12.27, "VT": 8.01, "VXUS": 7.06, "BND": -0.35, "RSST": 14.37,
    "RSSB": 3.03, "RSSY": 28.53, "RSSX": -18.88, "DBMF": 14.77, "KMLM": 12.15, "CTA": -1.97,
}  # fmt: skip


# ------------------------------------------------------------------- inputs
def french(name: str, refresh: bool) -> tuple[pd.DataFrame, str]:
    f = DATA / f"{name}.csv"
    if refresh or not f.exists():
        req = urllib.request.Request(
            FRENCH.format(name), headers={"User-Agent": "Mozilla/5.0"}
        )
        z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(req, timeout=60).read()))
        f.write_bytes(z.read(z.namelist()[0]))
    text = f.read_text(encoding="latin1")
    head, rows = None, {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.split(",")]
        if head is None:
            if len(cells) > 1 and cells[0] == "":
                head = cells[1:]
        elif re.fullmatch(r"\d{6}", cells[0]):
            rows[cells[0]] = [float(c) for c in cells[1:]]
        elif rows:
            break  # the annual block follows; only the monthly block is wanted
    df = pd.DataFrame.from_dict(rows, orient="index", columns=head)
    df.index = pd.PeriodIndex(df.index, freq="M")
    vintage = re.search(r"using the (\d{6})", text)
    return df.mask(df <= -99), vintage.group(1) if vintage else "?"


def factor_sets(refresh: bool) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    sets, vintages = {}, {}
    for region, (five, mom) in REGIONS.items():
        df, vintages[region] = french(five, refresh)
        df["MOM"] = french(mom, refresh)[0].iloc[:, 0]
        sets[region] = df
    return sets, vintages


def prices(asof: str | None) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    import yfinance as yf

    tickers = sorted({*FUNDS, *CALIBRATION, *STACKED, *ASSETS, *OTHER})
    end = pd.Timestamp(asof or pd.Timestamp.today().date()) + pd.offsets.Day(1)
    f = CACHE / f"yahoo_{end:%Y%m%d}.pkl"
    raw = pd.read_pickle(f) if f.exists() else None
    if raw is None or not set(tickers) <= set(raw["Close"].columns):
        raw = yf.download(
            tickers, start="2012-12-01", end=f"{end:%Y-%m-%d}", auto_adjust=False,
            actions=True, progress=False, threads=False,
        )  # fmt: skip
        raw.to_pickle(f)
    close, div = raw["Close"], raw["Dividends"].fillna(0.0)
    applied = []
    for t, (day, amount, _) in MISSING.items():
        d = pd.Timestamp(day)
        near = div.loc[d - pd.offsets.Day(3) : d + pd.offsets.Day(3), t]
        if d in close.index and near.sum() == 0:
            div.loc[d, t] = amount
            applied.append(f"{t} {day} ${amount}")
    return close, div, applied


def korean_stocks() -> pd.DataFrame:
    """Prices of the two Korean chip makers in dollars (dividends left out)."""
    import yfinance as yf

    f = CACHE / "korea_202610.pkl"
    if not f.exists():
        yf.download(
            [*KOREAN, "KRW=X"], start="2025-12-20", end="2026-11-02",
            auto_adjust=False, progress=False, threads=False,
        )["Close"].to_pickle(f)  # fmt: skip
    p = pd.read_pickle(f).ffill()
    return p[list(KOREAN)].div(p["KRW=X"], axis=0)


def daily_returns(close: pd.DataFrame, div: pd.DataFrame, t: str) -> pd.Series:
    c = close[t].dropna()
    return ((c + div[t].reindex(c.index)) / c.shift(1) - 1).iloc[1:]


def compound(r: pd.Series) -> float:
    return float(((1 + r).prod() - 1) * 100)


# ------------------------------------------------------------------- grading
def linked(r: np.ndarray, i: np.ndarray) -> np.ndarray:
    """Weights w with sum(w * (r - i)) == prod(1 + r) - prod(1 + i)."""
    before = np.r_[1.0, np.cumprod(1 + r)[:-1]]
    after = np.r_[np.cumprod((1 + i)[::-1])[::-1][1:], 1.0]
    return before * after


def verdict(z: float, months: int) -> str | None:
    if months < 36:
        return None
    return "in line" if abs(z) < 1 else "normal error" if abs(z) < 2 else "outside"


def grade(
    r: pd.Series,
    f: pd.DataFrame,
    year: int,
    last: int = 12,
    factors: list[str] = FACTORS,
    window: int = 60,
) -> dict | None:
    """Rules 1 to 5 for one fund and one year. r is a monthly return in percent."""
    j = pd.concat([r.rename("r"), f], axis=1).dropna()
    est = j[: f"{year - 1}-12"].iloc[-window:]
    test = j[f"{year}-01" : f"{year}-{last:02d}"]
    if len(test) < last or len(est) < 24:
        return None
    x = np.c_[np.ones(len(est)), est[factors]]
    y = (est["r"] - est["RF"]).to_numpy()
    b, *_ = np.linalg.lstsq(x, y, rcond=None)
    e = y - x @ b
    s2 = e @ e / (len(y) - x.shape[1])
    inv = np.linalg.inv(x.T @ x)
    n, ft = len(test), test[factors].to_numpy()
    actual = test["r"].to_numpy()

    def gap_and_se(constant: bool) -> tuple[float, float, np.ndarray]:
        i = test["RF"].to_numpy() + ft @ b[1:] + (b[0] if constant else 0.0)
        w = linked(actual / 100, i / 100)
        v = np.r_[w.sum() if constant else 0.0, w @ ft]
        return float(w @ (actual - i)), float(np.sqrt(s2 * (w @ w + v @ inv @ v))), i

    gap, se, implied = gap_and_se(constant=False)
    gap_c, se_c, _ = gap_and_se(constant=True)
    # Contributions along the implied path, so they add up to the implied return.
    path = np.r_[1.0, np.cumprod(1 + implied / 100)[:-1]]
    parts = {k: float(b[m + 1] * (path @ ft[:, m])) for m, k in enumerate(factors)}
    # The first edition's measure: monthly differences simply added.
    v0 = ft.sum(axis=0)
    gap0 = float((actual - implied).sum())
    se0 = float(np.sqrt(s2 * (n + v0 @ inv[1:, 1:] @ v0)))
    return {
        "z_crediting_constant": gap_c / se_c,
        "months": len(est),
        "r2": float(1 - e @ e / ((y - y.mean()) ** 2).sum()),
        "loadings": dict(zip(factors, b[1:].tolist())),
        "loading_se": dict(zip(factors, np.sqrt(s2 * np.diag(inv))[1:].tolist())),
        "parts": {"RF": float(path @ test["RF"].to_numpy()), **parts},
        "implied": compound(pd.Series(implied / 100)),
        "actual": compound(test["r"] / 100),
        "gap": gap,
        "se": se,
        "z": gap / se,
        "verdict": verdict(gap / se, len(est)),
        "gap_summed": gap0,
        "se_summed": se0,
        "z_summed": gap0 / se0,
        "verdict_summed": verdict(gap0 / se0, len(est)),
        "residuals": pd.Series(e, index=est.index),
    }


def hit_rates(monthly: dict, sets: dict, months: int, window: int = 60) -> dict:
    """The test on 2018 to 2025, using the first `months` months of each year."""
    regions = {**{t: v[2] for t, v in FUNDS.items()}, **CALIBRATION}
    rows = []
    for t, region in regions.items():
        for y in range(2018, YEAR):
            g = grade(monthly[t], sets[region], y, months, window=window)
            if g and g["verdict"]:
                rows.append((t, y, g["gap"], g["z"]))
    c = pd.DataFrame(rows, columns=["fund", "year", "gap", "z"])
    by_year = c.groupby("year")["z"]
    return {
        "months": months,
        "fund_years": len(c),
        "funds": int(c["fund"].nunique()),
        "within_1": float((c["z"].abs() < 1).mean() * 100),
        "within_2": float((c["z"].abs() < 2).mean() * 100),
        "median_abs_gap": float(c["gap"].abs().median()),
        "largest_abs_z": float(c["z"].abs().max()),
        "outside_by_year": {int(y): int((z.abs() > 2).sum()) for y, z in by_year},
        "graded_by_year": {int(y): len(z) for y, z in by_year},
    }


def chance_of(count: int, residuals: dict, within_1: float, months: int) -> dict:
    """How often chance alone puts `count` or more graded funds outside.

    Two error models that keep the funds' tendency to miss together, both widened
    so that a normal error lands within one standard error as often as the
    earlier years did. "normal" draws correlated normal errors. "blocks" draws
    five-month blocks of the funds' own regression residuals, all funds at once.
    """
    rng = np.random.default_rng(2026)
    d = pd.DataFrame(residuals)
    corr = d.corr(min_periods=30).fillna(0).to_numpy()
    val, vec = np.linalg.eigh(corr)
    root = vec @ np.diag(np.sqrt(np.clip(val, 0, None)))
    wide = 1 / NormalDist().inv_cdf(0.5 + within_1 / 200)
    z = rng.standard_normal((200_000, len(corr))) @ root.T * wide
    e = d.dropna().to_numpy()
    n = len(e)
    starts = rng.integers(n, size=(20_000, months // 5))
    rows = (starts[:, :, None] + np.arange(5)).reshape(len(starts), -1) % n
    zb = e[rows].sum(axis=1) / (e.std(axis=0) * np.sqrt(rows.shape[1])) * wide
    return {
        "count": count,
        "normal": float(((np.abs(z) > 2).sum(axis=1) >= count).mean() * 100),
        "normal_widened_by": wide,
        "blocks": float(((np.abs(zb) > 2).sum(axis=1) >= count).mean() * 100),
        "block_months_available": n,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", help="last price date to use, YYYY-MM-DD")
    ap.add_argument("--refresh", action="store_true", help="re-download French data")
    args = ap.parse_args()
    for p in (DATA, CACHE, OUT):
        p.mkdir(exist_ok=True)

    sets, vintages = factor_sets(args.refresh)
    close, div, applied = prices(args.asof)
    need = [*FUNDS, *STACKED, *ASSETS]
    latest = min(close[t].dropna().index[-1] for t in need)
    base = close.index[close.index <= f"{YEAR - 1}-12-31"][-1]
    last_f = min(df.index[-1] for df in sets.values())
    m = last_f.month if last_f.year == YEAR else 12
    daily = {t: daily_returns(close, div, t) for t in close.columns}
    # A fund's first month counts only if it had a close at the end of the month
    # before, as AVIV and AVES did (first close September 30, 2021).
    monthly = {}
    for t, r in daily.items():
        first_close = close[t].dropna().index[0].to_period("M")
        part = int(first_close == r.index[0].to_period("M"))
        by_month = (1 + r).groupby(r.index.to_period("M")).prod() - 1
        monthly[t] = by_month.iloc[part:] * 100

    def ytd(t: str, end: str | pd.Timestamp) -> float:
        r = daily[t]
        return compound(r[(r.index > base) & (r.index <= pd.Timestamp(end))])

    month_ends = {"factors": str(last_f.end_time.date()), "nov": "2026-11-30"}
    res: dict = {
        "meta": {
            "latest_close": f"{latest:%Y-%m-%d}",
            "factor_months": m,
            "factor_through": f"{last_f}",
            "vintages": vintages,
            "hist_start": HIST_START,
            "distributions_added": applied,
        }
    }

    # 1. Factor scorecard ----------------------------------------------------
    res["factors"] = {}
    for region, df in sets.items():
        res["factors"][region] = {}
        for k in FACTORS:

            def same_months(y: int, k: str = k, df: pd.DataFrame = df) -> float | None:
                s = df.loc[f"{y}-01" : f"{y}-{m:02d}", k]
                return compound(s / 100) if len(s) == m and s.notna().all() else None

            now = same_months(YEAR)
            hist = [v for y in range(HIST_START, YEAR) if (v := same_months(y)) is not None]
            s = df.loc[f"{YEAR}-01" : f"{YEAR}-{m:02d}", k]
            res["factors"][region][k] = {
                "ytd": now,
                "pct": 100 * float(np.mean([h < now for h in hist])),
                "years": len(hist),
                "monthly": s.tolist(),
            }
    # 1b. The value premium inside large and small companies (after the fact) --
    res["value_by_size"] = {}
    six = {r: french(n, args.refresh)[0] for r, n in SIX.items()}
    for region, p in six.items():
        lo_s, _, hi_s, lo_b, _, hi_b = p.columns

        def split(y: int, p=p, cols=(hi_b, lo_b, hi_s, lo_s)):  # noqa: B006
            w = p.loc[f"{y}-01" : f"{y}-{m:02d}", list(cols)]
            return [compound(w[c] / 100) for c in cols] if len(w) == m else None

        first = 1964 if region == "us" else HIST_START
        hb, lb, hs, ls = split(YEAR)
        past = [v for y in range(first, YEAR) if (v := split(y))]
        tilt = [(v[0] - v[1]) - (v[2] - v[3]) for v in past]
        res["value_by_size"][region] = {
            "large_value": hb,
            "large_growth": lb,
            "small_value": hs,
            "small_growth": ls,
            "large_gap": hb - lb,
            "small_gap": hs - ls,
            "years": len(past),
            "first_year": first,
            "years_with_wider_tilt_to_large": int(
                sum(t > (hb - lb) - (hs - ls) for t in tilt)
            ),
        }
    us = sets["us"]
    res["mom_july"] = {
        r: {
            "ret": float(d.loc["2026-07", "MOM"]),
            "worse_months_since_1991": int(
                (d.loc[f"{HIST_START}-01":, "MOM"] < d.loc["2026-07", "MOM"]).sum()
            ),
            "months": len(d.loc[f"{HIST_START}-01":]),
        }
        for r, d in sets.items()
    }

    # 2. Persistence and base rates (US, full calendar years) ----------------
    cal = ((1 + us / 100).groupby(us.index.year).prod() - 1) * 100
    k = cal.loc[1964 : YEAR - 1, STYLE]
    rank = k.rank(axis=1, ascending=False)
    best = k.idxmax(axis=1)
    nxt = [rank.loc[y + 1, best[y]] for y in k.index[:-1]]
    rng, w = np.random.default_rng(2026), best.to_numpy()
    shuffled = [(lambda q: int((q[1:] == q[:-1]).sum()))(rng.permutation(w)) for _ in range(20_000)]  # fmt: skip
    res["persistence"] = {
        "pairs": len(nxt),
        "best_repeats": int(sum(r == 1 for r in nxt)),
        "times_best": {k_: int(v) for k_, v in best.value_counts().items()},
        "repeats_if_shuffled": float(np.mean(shuffled)),
        "chance_of_this_few": float(np.mean(np.array(shuffled) <= sum(r == 1 for r in nxt)) * 100),
        "average_1964": {c: float(us.loc["1964-01":f"{YEAR - 1}-12", c].mean() * 12) for c in STYLE},
        "average_2007": {c: float(us.loc["2007-01":f"{YEAR - 1}-12", c].mean() * 12) for c in STYLE},
        "best_next_avg_rank": float(np.mean(nxt)),
        "positive_1964": {c: [int((k[c] > 0).sum()), len(k)] for c in STYLE},
        "positive_2007": {
            c: [int((k.loc[2007:, c] > 0).sum()), len(k.loc[2007:])] for c in STYLE
        },
        "all_five_positive": int(((k > 0).sum(axis=1) == 5).sum()),
    }

    # 3. Report card ---------------------------------------------------------
    res["funds"], residuals = {}, {}
    for t, (family, holds, region) in FUNDS.items():
        g = grade(monthly[t], sets[region], YEAR, m)
        e = g.pop("residuals")
        if g["verdict"]:
            residuals[t] = e
        res["funds"][t] = {
            "family": family,
            "holds": holds,
            "region": region,
            "ytd_factors": ytd(t, month_ends["factors"]),
            "ytd_nov": ytd(t, month_ends["nov"]),
            "ytd_latest": ytd(t, latest),
            "grade": g,
        }

    # 3b. U.S. grades with value split by company size (after the fact) -------
    p = six["us"]
    lo_s, _, hi_s, lo_b, _, hi_b = p.columns
    alt = us.assign(HMLB=p[hi_b] - p[lo_b], HMLS=p[hi_s] - p[lo_s])
    alt_factors = ["Mkt-RF", "SMB", "HMLB", "HMLS", "RMW", "CMA", "MOM"]
    res["split_value_rerun"] = {}
    for t, (_, _, region) in FUNDS.items():
        if region == "us":
            g = grade(monthly[t], alt, YEAR, m, alt_factors)
            res["split_value_rerun"][t] = {
                "hml_large": g["loadings"]["HMLB"],
                "hml_small": g["loadings"]["HMLS"],
                "implied": g["implied"],
                "actual": g["actual"],
                "gap": g["gap"],
                "se": g["se"],
                "z": g["z"],
            }

    # 3c. Two checks on the outliers (after the fact) -------------------------
    w = lambda t, end: daily[t][  # noqa: E731
        (daily[t].index > base) & (daily[t].index <= pd.Timestamp(end))
    ]
    end_f = month_ends["factors"]
    res["micron_check"] = {}
    for t in ("VLUE", "AVLV", "DFUV", "VTI"):
        j = pd.concat([w(t, end_f), w("MU", end_f), w("VTI", end_f)], axis=1).dropna()
        j.columns = ["f", "mu", "mkt"]
        if t == "VTI":
            continue
        x = np.c_[np.ones(len(j)), j["mu"] - j["mkt"]]
        y = (j["f"] - j["mkt"]).to_numpy()
        b, *_ = np.linalg.lstsq(x, y, rcond=None)
        e = y - x @ b
        se = np.sqrt(e @ e / (len(y) - 2) * np.linalg.inv(x.T @ x)[1, 1])
        res["micron_check"][t] = {
            "days": len(j),
            "slope_on_mu_minus_vti": float(b[1]),
            "slope_se": float(se),
            "r2": float(1 - e @ e / ((y - y.mean()) ** 2).sum()),
            "mu_minus_vti_sum": float((j["mu"] - j["mkt"]).sum() * 100),
            "slope_times_sum": float(b[1] * (j["mu"] - j["mkt"]).sum() * 100),
            "fund_minus_vti_sum": float(y.sum() * 100),
        }
    res["micron_check"]["MU_ytd_factors"] = ytd("MU", end_f)
    # Micron's own return beyond its factor exposures, times VLUE's slope on it,
    # against VLUE's gap. Both are monthly sums, so the ratio is what matters.
    mu = grade(monthly["MU"], us, YEAR, m)
    part = res["micron_check"]["VLUE"]["slope_on_mu_minus_vti"] * mu["gap_summed"]
    res["micron_check"]["MU_gap_summed"] = mu["gap_summed"]
    res["micron_check"]["share_of_VLUE_gap"] = 100 * part / res["funds"]["VLUE"]["grade"]["gap_summed"]
    vea_s, ewy_s = ytd("VEA", "2026-09-30") / 100, ytd("EWY", "2026-09-30") / 100
    w0 = VEA_KOREA_SEP30 * (1 + vea_s) / (1 + ewy_s)
    res["korea_check"] = {
        "vea_korea_sep30": VEA_KOREA_SEP30,
        "vea_korea_start_estimate": w0,
        "ewy_ytd_factors": ytd("EWY", end_f),
        "contribution_estimate": w0 * ytd("EWY", end_f) / 100,
        "vea_ytd_factors": ytd("VEA", end_f),
        "vea_without_korea_estimate": (
            ytd("VEA", end_f) - w0 * ytd("EWY", end_f) / 100
        )
        / (1 - w0 / 100),
    }

    # Emerging markets: South Korea and its two largest chip makers.
    kr = korean_stocks()
    k_ret = lambda t, end: float(  # noqa: E731
        kr.loc[:end, t].iloc[-1] / kr.loc[:"2025-12-31", t].iloc[-1] - 1
    )
    res["em_check"] = {
        "stocks_usd": {n: 100 * k_ret(t, end_f) for t, n in KOREAN.items()},
        "funds": {},
    }
    for t, held in EM_SEP30.items():
        grown = 1 + ytd(t, "2026-09-30") / 100
        w0 = held["korea"] * grown / (1 + ewy_s)
        row = {
            "korea_sep30": held["korea"],
            "avg_cap_bn": held["avg_cap_bn"],
        }
        if t == "AVEM":  # The value funds' Korean stocks did not move like EWY's.
            row["korea_start_estimate"] = w0
            row["without_korea_estimate"] = (ytd(t, end_f) - w0 * ytd("EWY", end_f) / 100) / (1 - w0 / 100)
        chips = [x for x in KOREAN if x in held]
        if chips:
            row["two_chip_makers_points"] = sum(
                held[x] * grown / (1 + k_ret(x, "2026-09-30")) * k_ret(x, end_f) for x in chips
            )
        res["em_check"]["funds"][t] = row

    # 3d. Other windows and benchmarks (after the fact) -----------------------
    res["windows"] = {}
    for win in (36, 48, 60):
        g = {t: grade(monthly[t], sets[v[2]], YEAR, m, window=win) for t, v in FUNDS.items()}
        res["windows"][win] = {t: v["z"] for t, v in g.items() if v["verdict"]}
    res["relative"] = {}
    for bench, region in (("VTI", "us"), ("VEA", "devx"), ("IDEV", "devx")):
        for t, v in FUNDS.items():
            if v[2] == region and t != bench:
                d = (monthly[t] - monthly[bench]).dropna()
                rf = sets[region]["RF"].reindex(d.index)
                g = grade(d + rf, sets[region], YEAR, m)
                res["relative"][f"{t} vs {bench}"] = {"gap": g["gap"], "z": g["z"]}
    # Compounded, whole calendar years only.
    d = pd.concat([monthly["VTI"], us["Mkt-RF"] + us["RF"]], axis=1).dropna() / 100
    res["vti_minus_french_market"] = {
        int(y): compound(v.iloc[:, 0]) - compound(v.iloc[:, 1])
        for y, v in d.groupby(d.index.year)
        if len(v) == 12
    }

    # 4. Did the bands hold in earlier years? --------------------------------
    res["calibration"] = hit_rates(monthly, sets, m)
    res["calibration_full_years"] = hit_rates(monthly, sets, 12)
    outside = sum(f["grade"]["verdict"] == "outside" for f in res["funds"].values())
    res["chance"] = chance_of(outside, residuals, res["calibration"]["within_1"], m)

    # 5. Stacked funds -------------------------------------------------------
    res["stacked"] = {}
    ref = {"RSST": "DBMF", "RSSB": "IEF"}
    for t, (core, core_name, layer) in STACKED.items():
        diff = (monthly[t] - monthly[core]).dropna()[:"2026-11"]
        row = {
            "core": core,
            "core_name": core_name,
            "layer": layer,
            "ytd_nov": ytd(t, month_ends["nov"]),
            "core_ytd_nov": ytd(core, month_ends["nov"]),
            "ytd_latest": ytd(t, latest),
            "core_ytd_latest": ytd(core, latest),
            "issuer_nav_ytd_nov": ISSUER_YTD_NOV[t],
            "first_full_month": str(diff.index[0]),
            "by_year": {
                int(y): {
                    "fund": compound(monthly[t].loc[d.index] / 100),
                    "core": compound(monthly[core].loc[d.index] / 100),
                    "months": len(d),
                }
                for y, d in diff.groupby(diff.index.year)
            },
        }
        if t in ref:
            o = (monthly[ref[t]] - monthly["BIL"]).reindex(diff.index)
            row["layer_ref"] = ref[t]
            row["layer_corr"] = float(np.corrcoef(diff, o)[0, 1])
            row["layer_months"] = len(diff)
        res["stacked"][t] = row

    def between(t: str, a: str, b: str) -> float:
        r = daily[t]
        return compound(r[(r.index > a) & (r.index <= b)])

    def mix(plus: list[str], minus: list[str], a: str, b: str) -> float:
        d = pd.concat([daily[t] for t in plus + minus], axis=1).dropna().to_numpy()
        i = pd.concat([daily[t] for t in plus + minus], axis=1).dropna().index
        d = d[(i > a) & (i <= b)]
        return compound(pd.Series(d[:, : len(plus)].sum(1) - d[:, len(plus) :].sum(1)))

    spans = {
        2024: ("2023-12-31", "2024-12-31"),
        2025: ("2024-12-31", "2025-12-31"),
        2026: ("2025-12-31", "2026-11-30"),
    }
    for t, pairs in HOMEMADE.items():
        res["stacked"][t]["homemade"] = {
            f"{core}+{other}": {y: mix([core, other], ["BIL"], *ab) for y, ab in spans.items()}
            for core, other in pairs
        }
    # The second layer after costs: fund minus core plus bills.
    for t, (sister, bonds) in SISTERS.items():
        both = [u for u in (t, sister)]
        res["stacked"][t]["layer_return_2026"] = {
            u: mix([u, "BIL"], [bonds if u == sister else STACKED[t][0]], *spans[2026]) for u in both
        }

    first = daily["RSST"].index[0]
    res["rsst_since_launch"] = {
        end: {
            t: compound(daily[t][(daily[t].index >= first) & (daily[t].index <= end)])
            for t in ("RSST", "SPY")
        }
        for end in ("2023-12-31", "2026-09-30", "2026-11-30")
    }

    # 6. Assets, drawdown and December ---------------------------------------
    res["assets"] = {
        t: {
            "name": n,
            "ytd_nov": ytd(t, month_ends["nov"]),
            "ytd_latest": ytd(t, latest),
        }
        for t, n in ASSETS.items()
    }
    spx = close["^GSPC"].dropna().loc[base:latest]
    dd = spx / spx.cummax() - 1
    trough = dd.idxmin()
    spring = dd.loc[:"2026-06-30"]
    res["sp500"] = {
        "level": float(spx.iloc[-1]),
        "ytd_price": float((spx.iloc[-1] / spx.iloc[0] - 1) * 100),
        "ytd_total": ytd("^SP500TR", latest),
        "ytd_total_nov": ytd("^SP500TR", "2026-11-30"),
        "max_drawdown": float(dd.min() * 100),
        "peak": f"{spx[:trough].idxmax():%Y-%m-%d}",
        "trough": f"{trough:%Y-%m-%d}",
        "spring_drawdown": float(spring.min() * 100),
        "spring_trough": f"{spring.idxmin():%Y-%m-%d}",
        "below_peak_now": float(dd.iloc[-1] * 100),
    }
    a, b = res["sp500"]["peak"], res["sp500"]["trough"]
    for t, (core, _, _) in STACKED.items():
        res["stacked"][t]["autumn_drop"] = {"fund": between(t, a, b), "core": between(core, a, b)}
        for pair in HOMEMADE.get(t, []):
            res["stacked"][t]["homemade"]["+".join(pair)]["autumn"] = mix([*pair], ["BIL"], a, b)
    dec = lambda t: compound(  # noqa: E731
        daily[t][(daily[t].index > "2026-11-30") & (daily[t].index <= latest)]
    )
    res["december"] = {
        t: dec(t) for t in ["AVUV", "DFSVX", "VBR", "IWN", "IWO", "KRE", "VTI", "AVLV", "AVGV", "VT"]
    }  # fmt: skip
    res["issuer_check"] = {
        t: {"yahoo": ytd(t, "2026-11-30"), "issuer_nav": v}
        for t, v in ISSUER_YTD_NOV.items()
    }

    clean = json.loads(json.dumps(res), parse_float=lambda s: round(float(s), 4))
    (OUT / "results.json").write_text(json.dumps(clean, indent=1) + "\n")
    (OUT / "site.json").write_text(json.dumps(site(clean), indent=1) + "\n")
    report(clean)


def site(r: dict) -> dict:
    """The subset the guide displays. Grades keep four decimals, so that the page
    rounds each figure once."""

    def r1(v: float | None) -> float | None:
        return None if v is None else round(v, 1)

    funds = []
    for t, f in r["funds"].items():
        g = f["grade"]
        funds.append(
            {
                "ticker": t,
                "family": f["family"],
                "holds": f["holds"],
                "region": f["region"],
                "months": g["months"],
                **{k: round(g[k], 4) for k in ("implied", "actual", "gap", "se", "z")},
                "verdict": g["verdict"],
                "zCreditingConstant": round(g["z_crediting_constant"], 4),
                "parts": {k: round(v, 4) for k, v in g["parts"].items()},
                "loadings": {k: round(v, 2) for k, v in g["loadings"].items()},
                "ytdNov": round(f["ytd_nov"], 2),
                "ytdLatest": round(f["ytd_latest"], 2),
            }
        )
    return {
        "meta": {
            "latestClose": r["meta"]["latest_close"],
            "factorThrough": r["meta"]["factor_through"],
            "histStart": r["meta"]["hist_start"],
        },
        "factors": {
            reg: {
                k: {"ytd": r1(v["ytd"]), "pct": round(v["pct"]), "years": v["years"]}
                for k, v in d.items()
            }
            for reg, d in r["factors"].items()
        },
        "valueBySize": {
            reg: {k: r1(v[k]) for k in ("large_value", "large_growth", "small_value", "small_growth", "large_gap", "small_gap")}
            for reg, v in r["value_by_size"].items()
        },
        "funds": funds,
        "calibration": {
            "fundYears": r["calibration"]["fund_years"],
            "funds": r["calibration"]["funds"],
            "within1": r1(r["calibration"]["within_1"]),
            "within2": r1(r["calibration"]["within_2"]),
            "medianAbsGap": r1(r["calibration"]["median_abs_gap"]),
            "months": r["calibration"]["months"],
            "largestAbsZ": r1(r["calibration"]["largest_abs_z"]),
            "outsideByYear": r["calibration"]["outside_by_year"],
            "gradedByYear": r["calibration"]["graded_by_year"],
        },
        "chance": {k: r1(r["chance"][k]) for k in ("count", "normal", "blocks")},
        "windows": {
            w: {t: round(z, 4) for t, z in v.items()} for w, v in r["windows"].items()
        },
        "relative": {k: round(v["z"], 4) for k, v in r["relative"].items()},
        "vtiMinusFrench": {y: r1(v) for y, v in r["vti_minus_french_market"].items()},
        "splitValue": {
            t: {"gap": r1(v["gap"]), "z": round(v["z"], 2)} for t, v in r["split_value_rerun"].items()
        },
        "stacked": {
            t: {
                "core": v["core"],
                "layer": v["layer"],
                "navYtdNov": v["issuer_nav_ytd_nov"],
                "ytdNov": r1(v["ytd_nov"]),
                "coreYtdNov": r1(v["core_ytd_nov"]),
                "ytdLatest": r1(v["ytd_latest"]),
                "byYear": {
                    y: {"fund": r1(b["fund"]), "core": r1(b["core"]), "months": b["months"]}
                    for y, b in v["by_year"].items()
                },
                "autumnDrop": {k: r1(x) for k, x in v["autumn_drop"].items()},
                "homemade": {
                    k: {y: r1(x) for y, x in h.items()} for k, h in v.get("homemade", {}).items()
                },
                "layerReturn": {k: r1(x) for k, x in v.get("layer_return_2026", {}).items()},
            }
            for t, v in r["stacked"].items()
        },
        "assets": [
            {"ticker": t, "name": v["name"], "ytdNov": r1(v["ytd_nov"]), "ytdLatest": r1(v["ytd_latest"])}
            for t, v in r["assets"].items()
        ],
        "december": {k: r1(v) for k, v in r["december"].items()},
        "rsstSinceLaunch": {
            d: {t: r1(x) for t, x in v.items()} for d, v in r["rsst_since_launch"].items()
        },
        "persistence": {
            **{
                k: r["persistence"][k]
                for k in ("pairs", "best_repeats", "positive_1964", "positive_2007", "all_five_positive")
            },
            "repeatsIfShuffled": round(r["persistence"]["repeats_if_shuffled"]),
            **{
                k: {c: r1(v) for c, v in r["persistence"][k].items()}
                for k in ("average_1964", "average_2007")
            },
        },
        "momJuly": {k: r1(v["ret"]) for k, v in r["mom_july"].items()},
        "sp500": {
            "maxDrawdown": r1(r["sp500"]["max_drawdown"]),
            "peak": r["sp500"]["peak"],
            "trough": r["sp500"]["trough"],
            "belowPeak": r1(r["sp500"]["below_peak_now"]),
        },
        "micron": {
            "vlueSlope": round(r["micron_check"]["VLUE"]["slope_on_mu_minus_vti"], 2),
            "shareOfVlueGap": round(r["micron_check"]["share_of_VLUE_gap"]),
            "avlvSlope": round(r["micron_check"]["AVLV"]["slope_on_mu_minus_vti"], 2),
            "muReturn": round(r["micron_check"]["MU_ytd_factors"]),
        },
        "korea": {
            "startWeight": r1(r["korea_check"]["vea_korea_start_estimate"]),
            "ewy": r1(r["korea_check"]["ewy_ytd_factors"]),
            "veaWithout": r1(r["korea_check"]["vea_without_korea_estimate"]),
            "stocks": {k: round(v) for k, v in r["em_check"]["stocks_usd"].items()},
            "emerging": {
                t: {
                    "korea": r1(v["korea_sep30"]),
                    "avgCapBn": round(v["avg_cap_bn"]),
                    "without": r1(v.get("without_korea_estimate")),
                    "chipPoints": r1(v.get("two_chip_makers_points")),
                }
                for t, v in r["em_check"]["funds"].items()
            },
        },
    }  # fmt: skip


def report(r: dict) -> None:
    lines = [json.dumps(r["meta"], indent=1), "", "FACTORS (compounded %, percentile)"]
    for reg, d in r["factors"].items():
        lines.append(
            f"  {reg:5s}" + "".join(f"{k:>7s} {v['ytd']:6.2f} ({v['pct']:3.0f}, n={v['years']})" for k, v in d.items())
        )  # fmt: skip
    lines += ["", "VALUE BY SIZE"] + [f"  {k} {json.dumps(v)}" for k, v in r["value_by_size"].items()]
    lines += ["", "momentum July " + json.dumps(r["mom_july"]), json.dumps(r["persistence"]), ""]
    lines.append("REPORT CARD  fund, months, R2 | implied, actual | gap, se, z, verdict | YTD Nov, latest")
    for t, f in r["funds"].items():
        g = f["grade"]
        if g:
            lines.append(
                f"  {t:6s}{f['region']:5s}{g['months']:3d} {g['r2']:.3f} | {g['implied']:6.1f} {g['actual']:6.1f} |"
                f" {g['gap']:+6.1f} {g['se']:5.1f} {g['z']:+5.2f} {g['verdict'] or 'not graded':12s} |"
                f" {f['ytd_nov']:6.2f} {f['ytd_latest']:6.2f} | "
                + " ".join(f"{k}={v:.2f}({g['loading_se'][k]:.2f})" for k, v in g["loadings"].items())
            )
    lines += ["", "FIRST EDITION'S MEASURE (monthly differences summed)"]
    for t, f in r["funds"].items():
        g = f["grade"]
        moved = "" if g["verdict"] == g["verdict_summed"] else "  <- verdict differs"
        lines.append(f"  {t:6s}{g['gap_summed']:+6.1f} {g['se_summed']:5.1f} {g['z_summed']:+5.2f} {g['verdict_summed'] or 'not graded'}{moved}")
    lines += ["", "OTHER WINDOWS, standard errors"]
    lines += [f"  {w} months: " + " ".join(f"{t}={z:+.2f}" for t, z in v.items()) for w, v in r["windows"].items()]
    lines += ["", "AGAINST A MARKET FUND " + json.dumps(r["relative"]), "VTI MINUS FRENCH'S MARKET " + json.dumps(r["vti_minus_french_market"])]
    lines += ["", "RERUN WITH VALUE SPLIT BY SIZE (after the fact)"]
    lines += [f"  {t:6s}" + " ".join(f"{k}={x:.2f}" for k, x in v.items()) for t, v in r["split_value_rerun"].items()]
    lines += ["", "OUTLIER CHECKS (after the fact)"]
    lines += [f"  {k} {json.dumps(r[k])}" for k in ("micron_check", "korea_check", "em_check")]
    lines += ["", "CALIBRATION, SAME MONTHS " + json.dumps(r["calibration"]), "FULL YEARS " + json.dumps(r["calibration_full_years"])]
    lines += ["CHANCE " + json.dumps(r["chance"]), "", "STACKED"]
    lines += [f"  {t} {json.dumps(v)}" for t, v in r["stacked"].items()]
    lines += ["", "ASSETS"] + [f"  {t:5s}{v['name']:26s}{v['ytd_nov']:8.2f}{v['ytd_latest']:8.2f}" for t, v in r["assets"].items()]
    lines += ["", json.dumps(r["sp500"]), "DECEMBER " + json.dumps(r["december"]), "", "ISSUER CHECK (Yahoo market price vs. issuer NAV, YTD Nov 30)"]
    lines += [f"  {t:5s}{v['yahoo']:8.2f}{v['issuer_nav']:8.2f}  {v['yahoo'] - v['issuer_nav']:+.2f}" for t, v in r["issuer_check"].items()]
    text = "\n".join(lines)
    (OUT / "output.txt").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
