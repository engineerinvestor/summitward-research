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

Grading rules (fixed on Dec 22, 2026, before the full table was run; do not
change them when later months arrive)
  1. Loadings: ordinary least squares of monthly fund return minus the T-bill
     return on the five Fama-French factors plus momentum, using the 60 months
     ending December 2025, or the fund's whole life if shorter. A fund with
     fewer than 36 months is shown without a grade.
  2. Factors: U.S. factors for U.S. funds, developed ex-U.S. for developed
     ex-U.S. funds, emerging for emerging, developed for global funds (a rough
     match, since those funds also hold emerging markets).
  3. Implied return: T-bill return plus loadings times the 2026 factor returns.
     The estimated intercept is not credited to the fund.
  4. Gap: actual minus implied, summed over months. Its standard error combines
     the fund's month-to-month residual with the uncertainty in the loadings.
  5. Verdict on |gap / standard error|: under 1 "in line", 1 to 2 "normal
     error", over 2 "outside".
  6. The same rules are applied to every earlier year with enough history, so
     the reader can see how often the bands held.

Added after the first full run, and labeled that way in the guide: the split of
the value premium into large and small companies (section 1b) and a rerun of the
U.S. grades with that split (section 3b). They explain gaps already seen, so
they are not evidence that the original bands were right or wrong.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import urllib.request
import zipfile
from pathlib import Path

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
OTHER = ["DFSV", "SPY", "DBMF", "IEF", "BIL", "KRE", "IWO", "MU", "^GSPC", "^SP500TR"]
# South Korea's share of VEA on Sep 30, 2026, percent of common stock, from
# Vanguard fact sheet F0936. French's developed markets leave South Korea out.
VEA_KOREA_SEP30 = 9.2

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
    "RSSB": 3.03, "RSSY": 28.53, "RSSX": -18.88, "DBMF": 14.77,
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
    if f.exists():
        raw = pd.read_pickle(f)
    else:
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


def daily_returns(close: pd.DataFrame, div: pd.DataFrame, t: str) -> pd.Series:
    c = close[t].dropna()
    return ((c + div[t].reindex(c.index)) / c.shift(1) - 1).iloc[1:]


def compound(r: pd.Series) -> float:
    return float(((1 + r).prod() - 1) * 100)


# ------------------------------------------------------------------- grading
def grade(
    r: pd.Series,
    f: pd.DataFrame,
    year: int,
    last: int = 12,
    factors: list[str] = FACTORS,
) -> dict | None:
    """Rules 1 to 5 for one fund and one year. r is a monthly return in percent."""
    j = pd.concat([r.rename("r"), f], axis=1).dropna()
    est = j[: f"{year - 1}-12"].iloc[-60:]
    test = j[f"{year}-01" : f"{year}-{last:02d}"]
    if len(test) < last or len(est) < 24:
        return None
    x = np.c_[np.ones(len(est)), est[factors]]
    y = (est["r"] - est["RF"]).to_numpy()
    b, *_ = np.linalg.lstsq(x, y, rcond=None)
    e = y - x @ b
    s2 = e @ e / (len(y) - x.shape[1])
    inv = np.linalg.inv(x.T @ x)
    parts = {k: float(b[i + 1] * test[k].sum()) for i, k in enumerate(factors)}
    implied = test["RF"] + test[factors].to_numpy() @ b[1:]
    gap = float((test["r"] - implied).sum())
    v = test[factors].sum().to_numpy()
    se = float(np.sqrt(s2 * (len(test) + v @ inv[1:, 1:] @ v)))
    z = abs(gap / se)
    # Sensitivity only: the same gap if the regression constant were credited.
    n = len(test)
    vc = np.r_[n, v]
    se_c = float(np.sqrt(s2 * (n + vc @ inv @ vc)))
    return {
        "z_crediting_constant": float((gap - n * b[0]) / se_c),
        "months": len(est),
        "r2": float(1 - e @ e / ((y - y.mean()) ** 2).sum()),
        "loadings": dict(zip(factors, b[1:].tolist())),
        "loading_se": dict(zip(factors, np.sqrt(s2 * np.diag(inv))[1:].tolist())),
        "parts": {"RF": float(test["RF"].sum()), **parts},
        "implied_sum": float(implied.sum()),
        "actual_sum": float(test["r"].sum()),
        "implied": compound(implied / 100),
        "actual": compound(test["r"] / 100),
        "gap": gap,
        "se": se,
        "z": gap / se,
        "verdict": None
        if len(est) < 36
        else "in line"
        if z < 1
        else "normal error"
        if z < 2
        else "outside",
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
    monthly = {
        t: ((1 + r).groupby(r.index.to_period("M")).prod() - 1).iloc[1:] * 100
        for t, r in daily.items()
    }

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
    res["persistence"] = {
        "pairs": len(nxt),
        "best_repeats": int(sum(r == 1 for r in nxt)),
        "best_next_avg_rank": float(np.mean(nxt)),
        "positive_1964": {c: [int((k[c] > 0).sum()), len(k)] for c in STYLE},
        "positive_2007": {
            c: [int((k.loc[2007:, c] > 0).sum()), len(k.loc[2007:])] for c in STYLE
        },
        "all_five_positive": int(((k > 0).sum(axis=1) == 5).sum()),
    }

    # 3. Report card ---------------------------------------------------------
    res["funds"] = {}
    for t, (family, holds, region) in FUNDS.items():
        g = grade(monthly[t], sets[region], YEAR, m)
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

    # 4. Did the bands hold in earlier years? --------------------------------
    rows = []
    for t, region in {**{t: v[2] for t, v in FUNDS.items()}, **CALIBRATION}.items():
        for y in range(2018, YEAR):
            g = grade(monthly[t], sets[region], y)
            if g and g["verdict"]:
                rows.append((t, y, g["gap"], g["z"]))
    c = pd.DataFrame(rows, columns=["fund", "year", "gap", "z"])
    miss = c[c["z"].abs() > 2]
    res["calibration"] = {
        "misses_by_year": {int(y): len(d) for y, d in miss.groupby("year")},
        "fund_years_2020": int((c["year"] == 2020).sum()),
        "fund_years": len(c),
        "funds": int(c["fund"].nunique()),
        "within_1": float((c["z"].abs() < 1).mean() * 100),
        "within_2": float((c["z"].abs() < 2).mean() * 100),
        "median_abs_gap": float(c["gap"].abs().median()),
        "by_year_within_2": {
            int(y): float((d["z"].abs() < 2).mean() * 100) for y, d in c.groupby("year")
        },
    }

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
    """The subset the guide displays, rounded to what it prints."""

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
                "implied": r1(g["implied"]),
                "actual": r1(g["actual"]),
                "gap": r1(g["gap"]),
                "se": r1(g["se"]),
                "z": round(g["z"], 2),
                "verdict": g["verdict"],
                "zCreditingConstant": round(g["z_crediting_constant"], 2),
                "parts": {k: r1(v) for k, v in g["parts"].items()},
                "impliedSum": r1(g["implied_sum"]),
                "actualSum": r1(g["actual_sum"]),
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
            "missesByYear": r["calibration"]["misses_by_year"],
            "fundYears2020": r["calibration"]["fund_years_2020"],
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
            k: r["persistence"][k]
            for k in ("pairs", "best_repeats", "positive_1964", "positive_2007", "all_five_positive")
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
            "vluePoints": r1(r["micron_check"]["VLUE"]["slope_times_sum"]),
            "vlueLead": r1(r["micron_check"]["VLUE"]["fund_minus_vti_sum"]),
            "avlvSlope": round(r["micron_check"]["AVLV"]["slope_on_mu_minus_vti"], 2),
            "muReturn": round(r["micron_check"]["MU_ytd_factors"]),
        },
        "korea": {
            "startWeight": r1(r["korea_check"]["vea_korea_start_estimate"]),
            "ewy": r1(r["korea_check"]["ewy_ytd_factors"]),
            "veaWithout": r1(r["korea_check"]["vea_without_korea_estimate"]),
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
    lines += ["", "RERUN WITH VALUE SPLIT BY SIZE (after the fact)"]
    lines += [f"  {t:6s}" + " ".join(f"{k}={x:.2f}" for k, x in v.items()) for t, v in r["split_value_rerun"].items()]
    lines += ["", "OUTLIER CHECKS (after the fact)"]
    lines += [f"  {k} {json.dumps(r[k])}" for k in ("micron_check", "korea_check")]
    lines += ["", "CALIBRATION " + json.dumps(r["calibration"]), "", "STACKED"]
    lines += [f"  {t} {json.dumps(v)}" for t, v in r["stacked"].items()]
    lines += ["", "ASSETS"] + [f"  {t:5s}{v['name']:26s}{v['ytd_nov']:8.2f}{v['ytd_latest']:8.2f}" for t, v in r["assets"].items()]
    lines += ["", json.dumps(r["sp500"]), "DECEMBER " + json.dumps(r["december"]), "", "ISSUER CHECK (Yahoo market price vs. issuer NAV, YTD Nov 30)"]
    lines += [f"  {t:5s}{v['yahoo']:8.2f}{v['issuer_nav']:8.2f}  {v['yahoo'] - v['issuer_nav']:+.2f}" for t, v in r["issuer_check"].items()]
    text = "\n".join(lines)
    (OUT / "output.txt").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
