"""What a 20% momentum sleeve would change in the Engineer Investor portfolio.

Supports https://summitward.com/learn/engineer-investor-factor-model.
Design fixed in PREREGISTRATION.md ("Momentum sleeve test").

Requires numpy, pandas and yfinance.

The current portfolio is 36% VTI, 24% VXUS, 40% AVGV. The proposal moves 12
points from VTI to MTUM and 8 from VXUS to IMTM, leaving AVGV at 40%. The
change in the portfolio's monthly return is therefore

    S = 0.12 (MTUM - VTI) + 0.08 (IMTM - VXUS),

which does not involve AVGV, so it can be measured from February 2015
(IMTM's first full month) instead of from AVGV's launch in 2023.

Sources: Ken French Developed, Developed ex US and US factor files (committed
in ./data/); Yahoo Finance adjusted closes via yfinance (cached in ./.cache/,
not committed). Expense ratios as of December 2026 from the fund issuers'
prospectuses: VTI 0.03%, VXUS 0.05%, MTUM 0.15%, IMTM 0.30%.

Methods: OLS with Newey-West (Bartlett, 6 lags) standard errors; 95%
intervals are coefficient +/- 1.96 standard errors. Implied changes in
expected return are the loading changes times the Developed factor means for
1990-11 to 2026-10, scaled to 100%, 50% and 0%. These describe past windows
and stated assumptions; they are not forecasts.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
CACHE = HERE / ".cache"
OUT = HERE / "output"

# Reuse the loaders and OLS from analyze.py without running its analysis.
_src = (HERE / "analyze.py").read_text()
_head = _src.split(
    "# ---------------------------------------------------------------- 0. load"
)[0]
_ns: dict = {"__file__": str(HERE / "analyze.py")}
exec(compile(_head, "analyze.py", "exec"), _ns)  # noqa: S102
french_main, ols, ym = _ns["french_main"], _ns["ols"], _ns["ym"]

END = "2026-10"
SWAP_START = "2015-02"
W = {"MTUM": 0.12, "VTI": -0.12, "IMTM": 0.08, "VXUS": -0.08}
FEES = {"VTI": 0.0003, "VXUS": 0.0005, "MTUM": 0.0015, "IMTM": 0.0030, "AVGV": 0.0026}
CURRENT = {"VTI": 0.36, "VXUS": 0.24, "AVGV": 0.40}
TICKERS = [
    "VTI",
    "VXUS",
    "MTUM",
    "IMTM",
    "AVGV",
    "AVLV",
    "AVUV",
    "AVIV",
    "AVES",
    "AVDV",
    "AVMV",
]
SIX = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "WML"]
RESULTS: dict = {"sources": {}, "failures": []}


def factor_set(five: str, mom: str) -> pd.DataFrame:
    f = french_main(five)
    m = french_main(mom).iloc[:, 0].rename("WML")
    return f.join(m, how="inner")


dev = factor_set("Developed_5_Factors", "Developed_Mom_Factor")
exus = factor_set("Developed_ex_US_5_Factors", "Developed_ex_US_Mom_Factor")
us = french_main("F-F_Research_Data_5_Factors_2x3").join(
    french_main("F-F_Momentum_Factor").iloc[:, 0].rename("WML"), how="inner"
)
for nm, f in [("developed", dev), ("developed_ex_us", exus), ("us", us)]:
    RESULTS["sources"][f"french_{nm}"] = [ym(f.index[0]), ym(f.index[-1])]

px_cache = CACHE / "yahoo_daily.csv"
if px_cache.exists():
    px = pd.read_csv(px_cache, index_col=0, parse_dates=True)
else:
    import yfinance as yf

    frames = {}
    for t in TICKERS:
        for attempt in range(5):
            try:
                d = yf.download(t, start="2013-01-01", auto_adjust=True, progress=False)
                if len(d):
                    frames[t] = d["Close"].squeeze().rename(t)
                    break
            except Exception as exc:  # noqa: BLE001
                print("   retry", t, exc)
            time.sleep(3 * (attempt + 1))
        else:
            RESULTS["failures"].append(f"Yahoo {t}")
    px = pd.DataFrame(frames)
    px.to_csv(px_cache)
RESULTS["sources"]["yahoo_last_day"] = str(px.index.max().date())
rets = px.resample("ME").last().pct_change(fill_method=None).loc[:END]
for t in TICKERS:
    s = rets[t].dropna()
    big = s[s.abs() > 0.25]
    print(
        f"  {t:5s} {ym(s.index[0])}..{ym(s.index[-1])} n={len(s)}",
        "|r|>25%:" if len(big) else "",
        list(big.round(3).items()) if len(big) else "",
    )


def summarize(r: dict, cols: list[str]) -> dict:
    se = {
        c: r["coef"][c] / r["t_nw"][c] if r["t_nw"][c] else float("nan") for c in cols
    }
    return {
        "start": r["start"],
        "end": r["end"],
        "n": r["n"],
        "r2": r["r2"],
        "alpha_ann": r["alpha_ann"],
        "alpha_t_nw": r["t_nw"]["alpha"],
        "loadings": {c: r["coef"][c] for c in cols},
        "ci95": {
            c: [r["coef"][c] - 1.96 * se[c], r["coef"][c] + 1.96 * se[c]] for c in cols
        },
        "t_nw": {c: r["t_nw"][c] for c in cols},
    }


def nw_cov(y: pd.Series, X: pd.DataFrame, lags: int = 6) -> np.ndarray:
    """Newey-West covariance of the slope coefficients (same estimator as ols)."""
    d = pd.concat([y.rename("y"), X], axis=1).dropna()
    yv = d["y"].to_numpy()
    Xv = np.column_stack([np.ones(len(d)), d[X.columns].to_numpy()])
    n, k = Xv.shape
    XtXi = np.linalg.inv(Xv.T @ Xv)
    e = yv - Xv @ (XtXi @ Xv.T @ yv)
    u = Xv * e[:, None]
    S = u.T @ u
    for L in range(1, lags + 1):
        G = u[L:].T @ u[:-L]
        S += (1 - L / (lags + 1)) * (G + G.T)
    return (XtXi @ S @ XtXi * n / (n - k))[1:, 1:]


# ---------------------------------------------------------------- the swap
print("\n1. The swap S = 0.12 (MTUM - VTI) + 0.08 (IMTM - VXUS)")
S = sum(w * rets[t] for t, w in W.items()).loc[SWAP_START:END].dropna().rename("S")
X = dev[SIX].loc[S.index.min() : S.index.max()]
r = ols(S, X)
swap = summarize(r, SIX)
cov = nw_cov(S, X)
lam = 12 * dev[SIX].loc["1990-11":END].mean()
RESULTS["developed_premiums_ann_1990_11_to_2026_10"] = lam.to_dict()
added_fee = sum(w * FEES[t] for t, w in W.items())
swap["added_fee"] = added_fee
swap["realized"] = {
    "mean_ann": float(12 * S.mean()),
    "tracking_error_ann": float(np.sqrt(12) * S.std()),
}
swap["implied"] = {}
b = np.array([swap["loadings"][c] for c in SIX])
for scale in (1.0, 0.5, 0.0):
    lv = lam.to_numpy() * scale
    val = float(b @ lv)
    se = float(np.sqrt(lv @ cov @ lv))
    swap["implied"][f"{int(scale * 100)}pct"] = {
        "gross": val,
        "se": se,
        "net_of_fee": val - added_fee,
        "market_part": float(b[0] * lv[0]),
        "style_part": float(b[1:] @ lv[1:]),
    }
wml_lo = swap["ci95"]["WML"][0]
half = swap["implied"]["50pct"]["gross"]
swap["rule"] = {
    "wml_lower_bound_above_zero": bool(wml_lo > 0),
    "implied_at_50pct_exceeds_fee": bool(half > added_fee),
}
swap["rule"]["recommend_sleeve"] = all(swap["rule"].values())
RESULTS["swap"] = swap
print(f"  {swap['start']}..{swap['end']} n={swap['n']} R2 {swap['r2']:.2f}")
for c in SIX:
    lo, hi = swap["ci95"][c]
    print(
        f"   d{c:6s} {swap['loadings'][c]:+.3f}  [{lo:+.3f}, {hi:+.3f}]  t {swap['t_nw'][c]:+.2f}"
    )
print(f"  alpha {swap['alpha_ann'] * 100:+.2f}%/yr (t {swap['alpha_t_nw']:+.2f})")
print(
    f"  realized mean {swap['realized']['mean_ann'] * 100:+.2f}%/yr, tracking error {swap['realized']['tracking_error_ann'] * 100:.2f}%"
)
print(f"  added fee {added_fee * 100:.3f}%/yr")
for k, v in swap["implied"].items():
    print(
        f"  implied at {k:6s}: {v['gross'] * 100:+.3f}%/yr (se {v['se'] * 100:.3f}; market part "
        f"{v['market_part'] * 100:+.3f}, style part {v['style_part'] * 100:+.3f}); net of fee {v['net_of_fee'] * 100:+.3f}"
    )
print("  rule:", swap["rule"])

# ---------------------------------------------------------------- robustness: legs on own region
print("\n2. Legs on their own region's factors")
legs = {}
for name, (a, bname, fac, start) in {
    "MTUM_minus_VTI_us": ("MTUM", "VTI", us, "2013-05"),
    "IMTM_minus_VXUS_dev_ex_us": ("IMTM", "VXUS", exus, "2015-02"),
}.items():
    y = (rets[a] - rets[bname]).loc[start:END].dropna()
    rr = ols(y, fac[SIX].loc[y.index.min() : y.index.max()])
    legs[name] = summarize(rr, SIX)
    print(
        f"  {name:26s} {rr['start']}..{rr['end']} n={rr['n']}: "
        + " ".join(f"{c} {rr['coef'][c]:+.2f}" for c in SIX)
        + f" | alpha {rr['alpha_ann'] * 100:+.2f}% (t {rr['t_nw']['alpha']:+.2f})"
    )
RESULTS["legs"] = legs

# ---------------------------------------------------------------- context: funds and portfolios
print("\n3. Context: fund loadings over own histories (excess of the factor file's RF)")
OWN = {
    "VTI": us,
    "MTUM": us,
    "AVLV": us,
    "AVUV": us,
    "AVMV": us,
    "VXUS": exus,
    "IMTM": exus,
    "AVIV": exus,
    "AVDV": exus,
    "AVGV": dev,
}
funds = {}
for t, fac in OWN.items():
    y = (rets[t] - fac["RF"]).loc[:END].dropna()
    rr = ols(y, fac[SIX].loc[y.index.min() : y.index.max()])
    funds[t] = summarize(rr, SIX)
    print(
        f"  {t:5s} {rr['start']}..{rr['end']} n={rr['n']:3d}: "
        + " ".join(f"{c} {rr['coef'][c]:+.2f}" for c in SIX)
    )
RESULTS["funds"] = funds

port = {}
p0 = sum(w * rets[t] for t, w in CURRENT.items()).loc["2023-07":END].dropna()
for name, series in {"current": p0, "with_sleeve": p0 + S.reindex(p0.index)}.items():
    y = (series - dev["RF"]).dropna()
    rr = ols(y, dev[SIX].loc[y.index.min() : y.index.max()])
    port[name] = summarize(rr, SIX)
    print(
        f"  {name:12s} {rr['start']}..{rr['end']} n={rr['n']}: "
        + " ".join(f"{c} {rr['coef'][c]:+.2f}" for c in SIX)
    )
RESULTS["portfolio_context"] = port
RESULTS["fees"] = FEES

(OUT / "momentum_sleeve.json").write_text(json.dumps(RESULTS, indent=1))
print("\nSaved output/momentum_sleeve.json")
