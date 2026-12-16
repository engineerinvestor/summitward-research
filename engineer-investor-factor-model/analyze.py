"""Engineer Investor Factor Model v0: ten candidate factors against FF6 and q5.

Supports https://summitward.com/learn/engineer-investor-factor-model.
The rules applied here were committed first, in PREREGISTRATION.md.

Requires numpy, pandas and pyarrow (parquet).

Sources (Ken French CSVs committed in ./data/; everything else downloads on
first run into ./.cache/, which is not committed or redistributed):
  * Ken French data library: US five factors (2x3), three factors, momentum,
    Portfolios Formed on Net Share Issues. Percent, converted to decimals.
  * global-q.org q5_factors_monthly_2025.csv (Hou, Mo, Xue, Zhang).
  * Open Source Asset Pricing (Chen and Zimmermann), October 2026 release,
    CC BY 4.0: PredictorAltPorts_DecilesVW.parquet, PredictorLSretWide.parquet
    and SignalDoc.csv.
  * Eisfeldt, Kim and Papanikolaou, github.com/edwardtkim/intangiblevalue,
    output/int_factors.csv (no license file; not redistributed).
  * Lubos Pastor, liq_data_1962_2025.txt (traded liquidity factor LIQ_V).
  * Jensen, Kelly and Pedersen Global Factor Data (jkpfactors.com), CC BY-NC
    4.0: monthly vw_cap factor returns for world_ex_us, developed, emerging
    and usa.

Sections:
  0. Load data, sanity checks.
  1. US tests per candidate: raw premium and alphas under CAPM, FF3, FF5,
     FF6 and q5 (q4 for expected growth) over the full window, the
     post-sample window and the post-publication window; robustness rows;
     long- and short-leg FF6 alphas.
  2. Out-of-region tests on JKP data.
  3. Verdicts, applied exactly as PREREGISTRATION.md states.

Methods: OLS by numpy with Newey-West (Bartlett) standard errors, 6 lags
unless stated. Alpha is 12 x the monthly intercept. Every figure describes a
named past window; nothing here is a forecast.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
CACHE = HERE / ".cache"
OUT = HERE / "output"
for p in (DATA, CACHE, OUT):
    p.mkdir(exist_ok=True)

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0 Safari/537.36"
)
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{}_CSV.zip"
Q5_URL = "https://global-q.org/uploads/1/2/2/6/122679606/q5_factors_monthly_2025.csv"
OSAP = "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/Data-Release-2026.10/"
OSAP_VW = OSAP + "Portfolios/Full%20Sets%20Alt/PredictorAltPorts_DecilesVW.parquet"
OSAP_OP = OSAP + "Portfolios/Full%20Sets%20OP/PredictorLSretWide.parquet"
OSAP_DOC = (
    "https://raw.githubusercontent.com/OpenSourceAP/CrossSection/master/SignalDoc.csv"
)
EKP_URL = "https://raw.githubusercontent.com/edwardtkim/intangiblevalue/main/output/int_factors.csv"
PASTOR_URL = "https://faculty.chicagobooth.edu/-/media/faculty/lubos-pastor/data/liq_data_1962_2025.txt"
JKP = "https://data.jkpfactors.com/public/{}"

NW_LAGS = 6
START = "1967-01"  # first month of q5, so FF6 and q5 use the same months
MIN_STOCKS = 10  # per leg, per PREREGISTRATION.md
JKP_REGIONS = ["world_ex_us", "developed", "emerging", "usa"]
JKP_CONTROLS = ["mkt", "market_equity", "be_me", "ope_be", "at_gr1", "ret_12_1"]

MODELS = {
    "CAPM": ["Mkt-RF"],
    "FF3": ["Mkt-RF3", "SMB3", "HML3"],
    "FF5": ["Mkt-RF", "SMB", "HML", "RMW", "CMA"],
    "FF6": ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"],
    "q5": ["R_MKT", "R_ME", "R_IA", "R_ROE", "R_EG"],
    "q4": ["R_MKT", "R_ME", "R_IA", "R_ROE"],
}

# Mechanisms and pillars are the hypotheses as proposed, stated before testing.
CANDIDATES = [
    {
        "key": "innovative_efficiency",
        "label": "Innovative efficiency",
        "pillar": "Productivity",
        "paper": "Hirshleifer, Hsu and Li (2013), Journal of Financial Economics",
        "mechanism": "Mispricing: investors underreact to how efficiently R&D turns into patents and citations.",
        "source": "osap_op",
        "osap": "CitationsRD",
        "series": "OSAP CitationsRD, original-paper long-short (no decile sort exists)",
    },
    {
        "key": "intangible_value",
        "label": "Intangible value",
        "pillar": "Valuation",
        "paper": "Eisfeldt, Kim and Papanikolaou (2022), Critical Finance Review",
        "mechanism": "Measurement: book equity that omits capitalized R&D and SG&A misclassifies value and growth.",
        "source": "ekp",
        "sample_end": None,
        "pub_year": 2022,
        "post_pub_start": "2020-12",  # working paper release, NBER w28056
        "series": "HML-INT (hml_int_t100), Eisfeldt-Kim-Papanikolaou data repository",
    },
    {
        "key": "expected_growth",
        "label": "Expected growth",
        "pillar": "Capital allocation",
        "paper": "Hou, Mo, Xue and Zhang (2021), Review of Finance",
        "mechanism": "Risk (investment CAPM): firms with high expected investment growth have high discount rates.",
        "source": "q5",
        "sample_end": 2018,
        "pub_year": 2021,
        "series": "global-q R_EG",
    },
    {
        "key": "customer_momentum",
        "label": "Customer momentum",
        "pillar": "Information diffusion",
        "paper": "Cohen and Frazzini (2008), Journal of Finance",
        "mechanism": "Limited attention: news about a major customer reaches the supplier's price with a lag.",
        "source": "osap_vw",
        "osap": "CustomerMomentum",
        "series": "OSAP CustomerMomentum, value-weighted deciles 10 minus 1",
    },
    {
        "key": "residual_momentum",
        "label": "Residual momentum",
        "pillar": "Information diffusion",
        "paper": "Blitz, Huij and Martens (2011), Journal of Empirical Finance",
        "mechanism": "Underreaction to firm-specific news, measured after removing factor exposure.",
        "source": "osap_vw",
        "osap": "ResidualMomentum",
        "jkp": "resff3_12_1",
        "series": "OSAP ResidualMomentum, value-weighted deciles 10 minus 1",
    },
    {
        "key": "net_share_issuance",
        "label": "Net share issuance",
        "pillar": "Capital allocation",
        "paper": "Pontiff and Woodgate (2008), Journal of Finance",
        "mechanism": "Managers issue shares when they are overpriced and buy back when underpriced.",
        "source": "osap_vw",
        "osap": "ShareIss1Y",
        "jkp": "chcsho_12m",
        "series": "OSAP ShareIss1Y, value-weighted deciles 10 minus 1",
    },
    {
        "key": "equity_duration",
        "label": "Equity duration",
        "pillar": "Valuation",
        "paper": "Dechow, Sloan and Soliman (2004), Review of Accounting Studies",
        "mechanism": "Risk or mispricing: stocks whose value sits in distant cash flows earn less.",
        "source": "osap_vw",
        "osap": "EquityDuration",
        "jkp": "eq_dur",
        "series": "OSAP EquityDuration, value-weighted deciles 10 minus 1",
    },
    {
        "key": "debt_refinancing",
        "label": "Debt refinancing",
        "pillar": "Resilience",
        "paper": "Friewald, Nagler and Wagner (2022), Journal of Finance",
        "mechanism": "Risk: equity of firms that must roll over short-term debt bears more systematic risk.",
        "source": None,
        "series": "No free return series found",
    },
    {
        "key": "max",
        "label": "MAX (lottery stocks)",
        "pillar": "Resilience",
        "paper": "Bali, Cakici and Whitelaw (2011), Journal of Financial Economics",
        "mechanism": "Preference for lottery-like payoffs bids up stocks with extreme recent daily gains.",
        "source": "osap_vw",
        "osap": "MaxRet",
        "jkp": "rmax1_21d",
        "series": "OSAP MaxRet, value-weighted deciles 10 minus 1",
    },
    {
        "key": "liquidity_beta",
        "label": "Liquidity risk",
        "pillar": "Resilience",
        "paper": "Pastor and Stambaugh (2003), Journal of Political Economy",
        "mechanism": "Risk: stocks that fall when market liquidity dries up should pay a premium.",
        "source": "pastor",
        "sample_end": 1999,
        "pub_year": 2003,
        "series": "Pastor traded liquidity factor LIQ_V (value-weighted 10-1 on historical liquidity betas)",
    },
]

RESULTS: dict = {"sources": {}, "failures": [], "validation": {}, "candidates": []}


# ---------------------------------------------------------------- utilities
def fetch(url: str, dest: Path) -> Path:
    if not dest.exists():
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r:
            dest.write_bytes(r.read())
    return dest


def ym(idx) -> str:
    return pd.Timestamp(idx).strftime("%Y-%m")


def month_end(dates) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(pd.to_datetime(dates)) + pd.offsets.MonthEnd(0)


def french_main(name: str) -> pd.DataFrame:
    """The first monthly (YYYYMM-indexed) block of a French CSV, in decimals."""
    local = DATA / f"{name}.csv"
    if local.exists():
        text = local.read_text(encoding="latin-1")
    else:
        z = zipfile.ZipFile(fetch(FRENCH.format(name), CACHE / f"{name}.zip"))
        text = z.read(z.namelist()[0]).decode("latin-1")
        local.write_text(text, encoding="latin-1")
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith(","):
            cols = [c.strip() for c in ln.split(",")[1:]]
            rows = []
            for row in lines[i + 1 :]:
                parts = [p.strip() for p in row.split(",")]
                if len(parts[0]) != 6 or not parts[0].isdigit():
                    break
                rows.append(parts)
            idx = pd.to_datetime([r[0] for r in rows], format="%Y%m")
            frame = pd.DataFrame(
                [[float(x) for x in r[1:]] for r in rows],
                index=idx + pd.offsets.MonthEnd(0),
                columns=cols,
            )
            frame = frame.where(frame > -99.0)
            return frame / 100.0
    raise ValueError(f"no monthly block in {name}")


def q5_factors() -> pd.DataFrame:
    q = pd.read_csv(fetch(Q5_URL, CACHE / "q5_factors_monthly_2025.csv"))
    q.index = month_end(
        q["year"].astype(str) + "-" + q["month"].astype(str).str.zfill(2) + "-01"
    )
    # R_MKT is already an excess return (1967-01: 8.19% vs French Mkt-RF 8.15%).
    return q[["R_F", "R_MKT", "R_ME", "R_IA", "R_ROE", "R_EG"]] / 100.0


def osap_vw() -> pd.DataFrame:
    d = pd.read_parquet(fetch(OSAP_VW, CACHE / "PredictorAltPorts_DecilesVW.parquet"))
    d["date"] = month_end(d["date"])
    d["ret"] = d["ret"] / 100.0
    return d


def osap_op() -> pd.DataFrame:
    w = pd.read_parquet(fetch(OSAP_OP, CACHE / "PredictorLSretWide.parquet"))
    w.index = month_end(w["date"])
    return w.drop(columns=["date"]) / 100.0


def osap_doc() -> pd.DataFrame:
    return pd.read_csv(fetch(OSAP_DOC, CACHE / "SignalDoc.csv")).set_index("Acronym")


def ekp() -> pd.Series:
    e = pd.read_csv(fetch(EKP_URL, CACHE / "int_factors.csv"))
    e.index = month_end(e["Date"])
    return (e["hml_int_t100"] / 100.0).rename("intangible_value")


def pastor() -> pd.Series:
    rows = []
    for ln in (
        fetch(PASTOR_URL, CACHE / "liq_data_1962_2025.txt").read_text().splitlines()
    ):
        parts = ln.split()
        if len(parts) >= 4 and parts[0].isdigit() and len(parts[0]) == 6:
            v = float(parts[3])
            if v > -99:
                rows.append((parts[0], v))
    idx = pd.to_datetime([r[0] for r in rows], format="%Y%m") + pd.offsets.MonthEnd(0)
    return pd.Series([r[1] for r in rows], index=idx, name="liquidity_beta")


def jkp(region: str, what: str) -> pd.DataFrame:
    """JKP returns in long form (name, date, ret), decimals, USD."""
    fname = f"[{region}]_[{what}]_[monthly]_[vw_cap].parquet"
    url = JKP.format(urllib.parse.quote(fname))
    d = pd.read_parquet(fetch(url, CACHE / fname))
    d["date"] = month_end(d["date"])
    return d


def jkp_wide(region: str) -> pd.DataFrame:
    f = jkp(region, "all_factors").pivot(index="date", columns="name", values="ret")
    m = jkp(region, "mkt").set_index("date")["ret"].rename("mkt")
    return f.join(m, how="outer")


def ols(y: pd.Series, X: pd.DataFrame, lags: int = NW_LAGS) -> dict:
    d = pd.concat([y.rename("y"), X], axis=1).dropna()
    yv = d["y"].to_numpy()
    Xv = np.column_stack([np.ones(len(d)), d[X.columns].to_numpy()])
    n, k = Xv.shape
    XtXi = np.linalg.inv(Xv.T @ Xv)
    b = XtXi @ Xv.T @ yv
    e = yv - Xv @ b
    s2 = e @ e / (n - k)
    se = np.sqrt(np.diag(s2 * XtXi))
    u = Xv * e[:, None]
    S = u.T @ u
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        G = u[L:].T @ u[:-L]
        S += w * (G + G.T)
    V = XtXi @ S @ XtXi * n / (n - k)
    se_nw = np.sqrt(np.diag(V))
    sst = np.sum((yv - yv.mean()) ** 2)
    r2 = 1 - (e @ e) / sst
    names = ["alpha"] + list(X.columns)
    return {
        "start": ym(d.index[0]),
        "end": ym(d.index[-1]),
        "n": int(n),
        "r2": float(r2),
        "alpha_ann": float(12 * b[0]),
        "alpha_se_ann": float(12 * se_nw[0]),
        "coef": {nm: float(v) for nm, v in zip(names, b, strict=True)},
        "t": {nm: float(v) for nm, v in zip(names, b / se, strict=True)},
        "t_nw": {nm: float(v) for nm, v in zip(names, b / se_nw, strict=True)},
    }


def mean_t(y: pd.Series, lags: int = NW_LAGS) -> dict:
    """Mean with a Newey-West t-statistic (regression on a constant)."""
    y = y.dropna()
    r = ols(y, pd.DataFrame(index=y.index), lags)
    return {
        "start": r["start"],
        "end": r["end"],
        "n": r["n"],
        "mean_ann": r["alpha_ann"],
        "se_ann": r["alpha_se_ann"],
        "t_nw": r["t_nw"]["alpha"],
    }


def brief(r: dict, cols: list[str] | None = None) -> dict:
    """The parts of an ols() result the write-up needs."""
    out = {
        "start": r["start"],
        "end": r["end"],
        "n": r["n"],
        "r2": round(r["r2"], 4),
        "alpha_ann": r["alpha_ann"],
        "alpha_se_ann": r["alpha_se_ann"],
        "t_nw": r["t_nw"]["alpha"],
    }
    if cols:
        out["loadings"] = {c: r["coef"][c] for c in cols}
        out["loadings_t_nw"] = {c: r["t_nw"][c] for c in cols}
    return out


# ---------------------------------------------------------------- 0. load
print("0. Loading data")
ff3 = french_main("F-F_Research_Data_Factors").rename(
    columns={"Mkt-RF": "Mkt-RF3", "SMB": "SMB3", "HML": "HML3"}
)
ff5 = french_main("F-F_Research_Data_5_Factors_2x3")
mom = french_main("F-F_Momentum_Factor").iloc[:, 0].rename("Mom")
ni = french_main("Portfolios_Formed_on_NI")  # first block: value-weighted, monthly
q = q5_factors()
fac = ff5.join(ff3[["Mkt-RF3", "SMB3", "HML3"]], how="inner").join(mom, how="inner")
fac = fac.join(q, how="left")
vw = osap_vw()
op = osap_op()
doc = osap_doc()
jkpd = {}
for reg in JKP_REGIONS:
    try:
        jkpd[reg] = jkp_wide(reg)
    except Exception as exc:  # noqa: BLE001
        RESULTS["failures"].append(f"JKP {reg}: {exc}")

for name, frame in [
    ("french_ff5", ff5),
    ("french_mom", mom.to_frame()),
    ("french_ni", ni),
    ("global_q5", q),
    ("osap_vw", vw.set_index("date")),
    ("osap_op", op),
] + [(f"jkp_{k}", v) for k, v in jkpd.items()]:
    RESULTS["sources"][name] = [ym(frame.index.min()), ym(frame.index.max())]
    print(f"  {name}: {ym(frame.index.min())}..{ym(frame.index.max())}")

chk = fac.loc[START:"2025-12", ["Mkt-RF", "R_MKT"]].dropna()
RESULTS["validation"]["french_vs_q_market_corr"] = round(
    float(chk.corr().iloc[0, 1]), 4
)
print(
    "  French Mkt-RF vs q R_MKT correlation:",
    RESULTS["validation"]["french_vs_q_market_corr"],
)
# RMW spanned by q5, the check reported in beyond-fama-french on the 202608 cut
# (alpha +0.20%/yr, NW t 0.21, n 708). French revises history each update, so
# this is expected to be close, not identical.
rmw = ols(fac.loc[START:"2025-12", "RMW"], fac.loc[START:"2025-12", MODELS["q5"]])
RESULTS["validation"]["rmw_on_q5"] = brief(rmw)
print(
    f"  RMW on q5 {rmw['start']}..{rmw['end']} n={rmw['n']}: alpha "
    f"{rmw['alpha_ann'] * 100:+.2f}%/yr NW t {rmw['t_nw']['alpha']:+.2f}"
)


# ---------------------------------------------------------------- series
def osap_vw_series(sig: str) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Value-weighted decile 10 minus 1, and the two legs, with the stock floor."""
    x = vw[vw.signalname == sig]
    ret = x.pivot(index="date", columns="port", values="ret")
    n_long = x[x.port == "10"].set_index("date")["Nlong"]
    n_short = x[x.port == "01"].set_index("date")["Nlong"]
    ok = (n_long >= MIN_STOCKS) & (n_short >= MIN_STOCKS)
    ok = ok.reindex(ret.index, fill_value=False).astype(bool)
    dropped = int((~ok).sum())
    if dropped:
        print(
            f"    {sig}: dropped {dropped} months with a leg under {MIN_STOCKS} stocks"
        )
    ls = ret["LS"].where(ok)
    return ls.rename(sig), ret["10"].where(ok), ret["01"].where(ok)


def candidate_series(
    c: dict,
) -> tuple[pd.Series | None, pd.Series | None, pd.Series | None]:
    src = c["source"]
    if src is None:
        return None, None, None
    if src == "osap_vw":
        return osap_vw_series(c["osap"])
    if src == "osap_op":
        return op[c["osap"]].dropna().rename(c["key"]), None, None
    if src == "ekp":
        return ekp(), None, None
    if src == "q5":
        return q["R_EG"].rename(c["key"]), None, None
    if src == "pastor":
        return pastor(), None, None
    raise ValueError(src)


def splits(c: dict) -> dict:
    if "osap" in c:
        row = doc.loc[c["osap"]]
        sample_end, pub_year = int(row["SampleEndYear"]), int(row["Year"])
        c["sample_years"] = [int(row["SampleStartYear"]), sample_end]
        c["portfolio_period_months"] = (
            None if pd.isna(row["Portfolio Period"]) else int(row["Portfolio Period"])
        )
    else:
        sample_end, pub_year = c.get("sample_end"), c.get("pub_year")
    c["publication_year"] = pub_year
    out = {}
    if sample_end:
        out["post_sample"] = f"{sample_end + 1}-01"
    out["post_pub"] = c.get("post_pub_start") or f"{pub_year + 1}-01"
    return out


# ---------------------------------------------------------------- 1. US tests
print("\n1. US tests")
for c in CANDIDATES:
    rec = {k: v for k, v in c.items() if k not in ("source",)}
    print(f"\n  {c['label']} ({c['series']})")
    ls, long_leg, short_leg = candidate_series(c)
    if ls is None:
        rec["status"] = "untested"
        RESULTS["candidates"].append(rec)
        print("    untested: no free series")
        continue
    rec["status"] = "tested"
    rec.update({k: v for k, v in c.items() if k in ("sample_years",)})
    sp = splits(c)
    rec["portfolio_period_months"] = c.get("portfolio_period_months")
    rec["publication_year"] = c.get("publication_year")
    rec["sample_years"] = c.get("sample_years")
    rec["series_span"] = [ym(ls.dropna().index[0]), ym(ls.dropna().index[-1])]
    cross = "q4" if c["key"] == "expected_growth" else "q5"
    rec["cross_model"] = cross
    end = ym(ls.dropna().index[-1])
    windows = {"full": (START, end)}
    for nm, st in sp.items():
        windows[nm] = (st, end)
    rec["split_starts"] = sp
    rec["windows"] = {}
    for wname, (st, en) in windows.items():
        y = ls.loc[st:en].dropna()
        if len(y) < 12:
            rec["windows"][wname] = {
                "start": st,
                "end": en,
                "n": len(y),
                "note": "too short",
            }
            continue
        w = {"raw": mean_t(y), "models": {}}
        for m in ["CAPM", "FF3", "FF5", "FF6", cross]:
            cols = MODELS[m]
            if m == "q5" and c["key"] == "expected_growth":
                continue
            r = ols(y, fac.loc[y.index.min() : y.index.max(), cols])
            w["models"][m] = brief(r, cols if m in ("FF6", cross) else None)
        rec["windows"][wname] = w
        f6 = w["models"]["FF6"]
        cm = w["models"][cross]
        print(
            f"    {wname:11s} {w['raw']['start']}..{w['raw']['end']} n={w['raw']['n']:3d} "
            f"raw {w['raw']['mean_ann'] * 100:+6.2f}% (t {w['raw']['t_nw']:+.2f}) | "
            f"FF6 a {f6['alpha_ann'] * 100:+6.2f}% (t {f6['t_nw']:+.2f}) | "
            f"{cross} a {cm['alpha_ann'] * 100:+6.2f}% (t {cm['t_nw']:+.2f})"
        )

    # Largest FF6 loading by |t| over the full window (used by the "redundant" verdict).
    full_ff6 = rec["windows"]["full"]["models"]["FF6"]
    top = max(full_ff6["loadings_t_nw"].items(), key=lambda kv: abs(kv[1]))
    rec["top_ff6_factor"] = {
        "factor": top[0],
        "coef": full_ff6["loadings"][top[0]],
        "t_nw": top[1],
    }

    # Robustness rows (never used for the verdict).
    y = ls.loc[START:end].dropna()
    rob = {
        "ff6_nw12": brief(
            ols(y, fac.loc[y.index.min() : y.index.max(), MODELS["FF6"]], 12)
        )
    }
    if c["source"] == "osap_vw" and c["osap"] in op:
        yo = op[c["osap"]].loc[START:end].dropna()
        rob["original_paper_construction"] = {
            "raw": mean_t(yo),
            "FF6": brief(
                ols(yo, fac.loc[yo.index.min() : yo.index.max(), MODELS["FF6"]])
            ),
        }
    if c["key"] == "net_share_issuance":
        for alt in ["CompEquIss"]:
            ya, _, _ = osap_vw_series(alt)
            ya = ya.loc[START:end].dropna()
            rob[f"osap_{alt}_vw"] = {
                "raw": mean_t(ya),
                "FF6": brief(
                    ols(ya, fac.loc[ya.index.min() : ya.index.max(), MODELS["FF6"]])
                ),
            }
        yn = (ni["Lo 10"] - ni["Hi 10"]).loc[START:"2026-10"].dropna()
        rob["french_ni_lo10_minus_hi10_vw"] = {
            "raw": mean_t(yn),
            "FF6": brief(
                ols(yn, fac.loc[yn.index.min() : yn.index.max(), MODELS["FF6"]])
            ),
        }
    if c["key"] == "liquidity_beta":
        yb, _, _ = osap_vw_series("BetaLiquidityPS")
        yb = yb.loc[START:end].dropna()
        rob["osap_BetaLiquidityPS_vw"] = {
            "raw": mean_t(yb),
            "FF6": brief(
                ols(yb, fac.loc[yb.index.min() : yb.index.max(), MODELS["FF6"]])
            ),
        }
    rec["robustness"] = rob

    # Legs (value-weighted deciles only).
    if long_leg is not None:
        lw = long_leg.loc[START:end].dropna()
        sw = short_leg.loc[START:end].dropna()
        rf = fac["RF"]
        yl = (lw - rf.reindex(lw.index)).dropna()
        ys = (rf.reindex(sw.index) - sw).dropna()
        rec["legs"] = {
            "long_minus_rf_FF6": brief(
                ols(yl, fac.loc[yl.index.min() : yl.index.max(), MODELS["FF6"]])
            ),
            "rf_minus_short_FF6": brief(
                ols(ys, fac.loc[ys.index.min() : ys.index.max(), MODELS["FF6"]])
            ),
        }
        print(
            "    legs: long FF6 a "
            f"{rec['legs']['long_minus_rf_FF6']['alpha_ann'] * 100:+.2f}% "
            f"(t {rec['legs']['long_minus_rf_FF6']['t_nw']:+.2f}), short side a "
            f"{rec['legs']['rf_minus_short_FF6']['alpha_ann'] * 100:+.2f}% "
            f"(t {rec['legs']['rf_minus_short_FF6']['t_nw']:+.2f})"
        )

    # US cross-check: JKP USA version of the same characteristic.
    if c.get("jkp") and "usa" in jkpd:
        ju = jkpd["usa"][c["jkp"]].dropna()
        both = pd.concat([ls, ju], axis=1).loc[START:].dropna()
        rec["jkp_usa_corr"] = round(float(both.corr().iloc[0, 1]), 3)
        print(
            f"    corr with JKP USA {c['jkp']}: {rec['jkp_usa_corr']} (n={len(both)})"
        )

    RESULTS["candidates"].append(rec)


# ---------------------------------------------------------------- 2. ex-US
print("\n2. Out-of-region tests (JKP, CC BY-NC 4.0)")
for rec in RESULTS["candidates"]:
    if rec["status"] != "tested" or not rec.get("jkp"):
        continue
    rec["ex_us"] = {}
    names = [rec["jkp"]] + (["netis_at"] if rec["key"] == "net_share_issuance" else [])
    for reg in ["world_ex_us", "developed", "emerging"]:
        if reg not in jkpd:
            continue
        J = jkpd[reg]
        for nm in names:
            y = J[nm].dropna().loc[:"2025-12"]
            X = J[JKP_CONTROLS].loc[y.index.min() : y.index.max()]
            r = ols(y, X)
            key = reg if nm == rec["jkp"] else f"{reg}_{nm}"
            rec["ex_us"][key] = {"raw": mean_t(y), "jkp6": brief(r, JKP_CONTROLS)}
            print(
                f"  {rec['label']:22s} {key:24s} {r['start']}..{r['end']} n={r['n']:3d} "
                f"raw {mean_t(y)['mean_ann'] * 100:+6.2f}% | "
                f"alpha {r['alpha_ann'] * 100:+6.2f}% (t {r['t_nw']['alpha']:+.2f})"
            )


# ---------------------------------------------------------------- 3. verdicts
print("\n3. Verdicts (rules from PREREGISTRATION.md)")


def verdict(rec: dict) -> tuple[str, str]:
    if rec["status"] != "tested":
        return "untested", "No free return series."
    full = rec["windows"]["full"]
    A = full["models"]["FF6"]["t_nw"]
    Q = full["models"][rec["cross_model"]]["t_nw"]
    R = full["raw"]["t_nw"]
    pp = rec["windows"].get("post_pub", {})
    P = pp.get("models", {}).get("FF6", {}).get("alpha_ann")
    G = rec.get("ex_us", {}).get("world_ex_us", {}).get("jkp6", {}).get("t_nw")
    cross = rec["cross_model"]
    facts = f"FF6 t {A:+.2f}, {cross} t {Q:+.2f}, raw t {R:+.2f}, " + (
        f"post-publication FF6 alpha {P * 100:+.2f}%/yr"
        if P is not None
        else "no post-publication window"
    )
    if G is not None:
        facts += f", ex-US t {G:+.2f}"
    p_pos = P is not None and P > 0
    if A >= 3.0 and Q >= 3.0 and p_pos:
        if G is None:
            return "watch list (US only)", facts
        if G >= 2.0:
            return "adds", facts
    if (A >= 2.0 or Q >= 2.0) and p_pos:
        return "watch list", facts
    if (A >= 2.0 or Q >= 2.0) and not p_pos:
        return "decayed", facts
    if R >= 2.0:
        top = rec["top_ff6_factor"]
        return (
            "redundant",
            facts + f"; largest FF6 loading {top['factor']} (t {top['t_nw']:+.2f})",
        )
    return "fails", facts


for rec in RESULTS["candidates"]:
    v, why = verdict(rec)
    rec["verdict"], rec["verdict_facts"] = v, why
    print(f"  {rec['label']:24s} {v:22s} {why}")

# ---------------------------------------------------------------- 4. post hoc
# Added after the verdicts above were printed, so it is labeled post hoc and
# changes no verdict. MAX loaded -0.57 on the market and +1.13 on RMW, the
# profile of a low-risk bet, and FF6 has no low-risk factor. Every tested
# candidate gets the same one extra control, AQR's US betting-against-beta
# factor (Frazzini and Pedersen 2014), so no candidate is singled out.
print("\n4. Post hoc: FF6 plus AQR BAB (added after the verdicts; changes no verdict)")
AQR_BAB = (
    "https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/"
    "Betting-Against-Beta-Equity-Factors-Monthly.xlsx"
)


def aqr_sheet(url: str, dest: str, sheet: str, col: str = "USA") -> pd.Series:
    raw = pd.read_excel(fetch(url, CACHE / dest), sheet, header=None)
    hdr = raw.index[raw.iloc[:, 0].astype(str).str.strip() == "DATE"][0]
    body = raw.iloc[hdr + 1 :].copy()
    body.columns = [str(c).strip() for c in raw.iloc[hdr]]
    dates = pd.to_datetime(body["DATE"], format="%m/%d/%Y", errors="coerce")
    body = body[dates.notna()]
    body.index = dates[dates.notna()] + pd.offsets.MonthEnd(0)
    return pd.to_numeric(body[col], errors="coerce").dropna()


try:
    bab = aqr_sheet(AQR_BAB, "bab.xlsx", "BAB Factors").rename("BAB")
    RESULTS["sources"]["aqr_bab_usa"] = [ym(bab.index[0]), ym(bab.index[-1])]
    facb = fac.join(bab, how="left")
    cols = MODELS["FF6"] + ["BAB"]
    for rec in RESULTS["candidates"]:
        if rec["status"] != "tested":
            continue
        ls, _, _ = candidate_series(
            next(c for c in CANDIDATES if c["key"] == rec["key"])
        )
        out = {}
        for wname in ("full", "post_pub"):
            w = rec["windows"].get(wname, {})
            if "raw" not in w:
                continue
            y = ls.loc[w["raw"]["start"] : w["raw"]["end"]].dropna()
            r = ols(y, facb.loc[y.index.min() : y.index.max(), cols])
            out[wname] = brief(r, ["BAB"])
        rec["post_hoc_ff6_bab"] = out
        f = out["full"]
        print(
            f"  {rec['label']:24s} full FF6+BAB alpha {f['alpha_ann'] * 100:+6.2f}% "
            f"(t {f['t_nw']:+.2f}), BAB loading {f['loadings']['BAB']:+.2f} "
            f"(t {f['loadings_t_nw']['BAB']:+.2f})"
        )
except Exception as exc:  # noqa: BLE001
    RESULTS["failures"].append(f"AQR BAB: {exc}")
    print("  AQR BAB unavailable:", exc)

RESULTS["eifm_v0"] = {
    "baseline": "FF6 (Mkt-RF, SMB, HML, RMW, CMA, Mom)",
    "added": [r["key"] for r in RESULTS["candidates"] if r["verdict"] == "adds"],
    "watch_list": [
        r["key"] for r in RESULTS["candidates"] if r["verdict"].startswith("watch")
    ],
}
print("\nEIFM v0:", RESULTS["eifm_v0"])

(OUT / "results.json").write_text(json.dumps(RESULTS, indent=1))
print("\nSaved output/results.json")
