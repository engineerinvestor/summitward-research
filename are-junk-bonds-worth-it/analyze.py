"""Junk bonds in a stock-and-Treasury portfolio, from investable fund returns.

Supports https://summitward.com/learn/are-junk-bonds-worth-it.

Reads data/monthly_prices.csv and data/ff_rf_monthly.csv (see fetch_data.py)
and prints, for January 1997 to September 2026 (VGTSX's first full calendar
year to the last month of French's T-bill series):

A. Each sleeve: annualized return, volatility, worst month, maximum drawdown,
   and calendar 2008, February-March 2020 and 2022.
   Global stocks = 60% VTSMX + 40% VGTSX, rebalanced monthly (close to VT's
   market weights). High yield = VWEHX (Vanguard High-Yield Corporate,
   actively managed, after its expenses). Treasuries = VFITX.
B. High yield regressed on stocks and Treasuries (monthly excess returns over
   T-bills; OLS, Newey-West standard errors, lags = floor(4(n/100)^(2/9))).
   Same for investment-grade corporates (VFICX) and GNMA (VFIIX).
C. Portfolios rebalanced each January:
   60/40   = 60% stocks, 40% Treasuries
   T-fund  = 60% stocks, 20% Treasuries, 20% high yield (high yield replaces Treasuries)
   S-fund  = 40% stocks, 40% Treasuries, 20% high yield (high yield replaces stocks)
   60/40TB = 60% stocks, 40% total bond (VBMFX)
   and the stock/Treasury mix with the same volatility as S-fund, found by
   bisection on the stock weight.
D. Robustness: U.S.-only stocks (VTSMX) from January 1994; ETFs (HYG, IEF,
   VTI+VXUS) from May 2007.
Needs numpy and pandas.
"""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "output"
START, END = "1997-01", "2026-09"


def load():
    px = pd.read_csv(DATA / "monthly_prices.csv", index_col=0)
    rets = px.pct_change(fill_method=None)
    rf = pd.read_csv(DATA / "ff_rf_monthly.csv", index_col=0)["RF"] / 100.0
    return rets, rf


def ann_return(r):
    return (1 + r).prod() ** (12 / len(r)) - 1


def ann_vol(r):
    return r.std(ddof=1) * math.sqrt(12)


def max_dd(r):
    w = (1 + r).cumprod()
    return (w / w.cummax() - 1).min()


def period(r, a, b):
    s = r.loc[a:b]
    return (1 + s).prod() - 1


def stats(r, rf):
    ex = (r - rf.reindex(r.index)).dropna()
    return {
        "ann_return": ann_return(r),
        "ann_vol": ann_vol(r),
        "sharpe": ex.mean() * 12 / (ex.std(ddof=1) * math.sqrt(12)),
        "worst_month": r.min(),
        "max_drawdown": max_dd(r),
        "y2008": period(r, "2008-01", "2008-12"),
        "feb_mar_2020": period(r, "2020-02", "2020-03"),
        "y2022": period(r, "2022-01", "2022-12"),
    }


def newey_west_ols(y, X):
    X = np.column_stack([np.ones(len(X)), X])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    u = y - X @ beta
    n, k = X.shape
    lags = int(math.floor(4 * (n / 100) ** (2 / 9)))
    xu = X * u[:, None]
    S = xu.T @ xu
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        G = xu[L:].T @ xu[:-L]
        S += w * (G + G.T)
    XtX_inv = np.linalg.inv(X.T @ X)
    cov = XtX_inv @ S @ XtX_inv
    se = np.sqrt(np.diag(cov))
    r2 = 1 - (u @ u) / ((y - y.mean()) @ (y - y.mean()))
    return beta, se, r2, lags


def portfolio(rets, weights):
    """Annual (January) rebalancing; weights drift within the year."""
    cols = list(weights)
    r = rets[cols]
    out = []
    w = None
    for ym, row in r.iterrows():
        if w is None or ym.endswith("-01"):
            w = np.array([weights[c] for c in cols], dtype=float)
        growth = w * (1 + row.values)
        total = growth.sum()
        out.append(total - 1)
        w = growth / total
    return pd.Series(out, index=r.index)


def vol_matched_weight(rets, target_vol, eq, bond):
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        v = ann_vol(portfolio(rets, {eq: mid, bond: 1 - mid}))
        lo, hi = (mid, hi) if v < target_vol else (lo, mid)
    return (lo + hi) / 2


def fmt_row(name, s):
    return (f"   {name:<28}{s['ann_return']*100:7.2f}%{s['ann_vol']*100:7.2f}%"
            f"{s['sharpe']:7.2f}{s['worst_month']*100:8.1f}%{s['max_drawdown']*100:8.1f}%"
            f"{s['y2008']*100:8.1f}%{s['feb_mar_2020']*100:8.1f}%{s['y2022']*100:8.1f}%")


HEADER = ("   " + " " * 28 + "  return    vol Sharpe  worst mo   max DD     2008  F-M2020     2022")


# F. Expected carry on November 25, 2026. Inputs, each from a primary source:
#   HYG and USHY 30-day SEC yield and effective duration: iShares product
#   pages, as of 2026-11-25. Credit quality (Moody's, % of investments):
#   iShares Trust semiannual reports (N-CSRS), HYG at 2026-08-31 and USHY at
#   2026-04-30; Caa and Ca combined, not rated left out. Treasury 3-year
#   par yield 2026-11-25: home.treasury.gov daily yield curve. One-year
#   default rates by rating, 1970-2008, issuer-weighted (Exhibit 39), and the
#   average senior unsecured bond recovery, 1982-2008, issuer-weighted
#   post-default trading price (Exhibit 5): Moody's, "Corporate Default and
#   Recovery Rates, 1920-2008" (February 2009).
CARRY = {
    "treasury_3y": 4.64,
    "funds": {"HYG": {"sec_yield": 7.48, "duration": 3.15, "er": 0.49,
                      "mix": {"Baa": 2.0, "Ba": 46.3, "B": 40.3, "Caa-C": 8.6}},
              "USHY": {"sec_yield": 8.01, "duration": 3.13, "er": 0.08,
                       "mix": {"Baa": 2.0, "Ba": 45.2, "B": 39.7, "Caa-C": 10.9}}},
    "moodys_1yr_default": {"Baa": 0.164, "Ba": 1.113, "B": 4.333, "Caa-C": 16.015, "Spec-Grade": 4.113},
    "recovery": 36.4,
    "recovery_2001": 21.45,  # Exhibit 26, senior unsecured bonds, 2001
    "peak_spec_default_2001": 10.124,
}


def carry_section(P, results):
    c = CARRY
    lgd = 1 - c["recovery"] / 100
    P("F. Expected carry, 2026-11-25 (percent per year)")
    P(f"   Spec-grade average 1970-2008: {c['moodys_1yr_default']['Spec-Grade']:.2f}%; recovery {c['recovery']}% (LGD {lgd*100:.1f}%)")
    out = {}
    for t, f in c["funds"].items():
        mix = f["mix"]
        rated = sum(mix.values())
        pd_mix = sum(mix[k] * c["moodys_1yr_default"][k] for k in mix) / rated
        P(f"   {t} rating mix {mix} (rated {rated:.1f}%): implied default rate {pd_mix:.2f}%")
        el = pd_mix * lgd
        exp = f["sec_yield"] - el
        adv = exp - c["treasury_3y"]
        be = (f["sec_yield"] - c["treasury_3y"]) / lgd
        el_stress = c["peak_spec_default_2001"] * (1 - c["recovery_2001"] / 100)
        out[t] = {"pd_mix": pd_mix, "expected_loss": el, "expected_yield": exp, "advantage": adv, "break_even_default": be,
                  "stress_loss": el_stress, "stress_advantage": f["sec_yield"] - el_stress - c["treasury_3y"]}
        P(f"   {t}: SEC yield {f['sec_yield']:.2f} (duration {f['duration']}), minus expected loss {el:.2f}"
          f" = {exp:.2f}; vs 3-yr Treasury {c['treasury_3y']:.2f}: {adv:+.2f}; break-even default rate {be:.2f}%")
        P(f"         with 2001's {c['peak_spec_default_2001']:.1f}% default rate and {c['recovery_2001']}% recovery: "
          f"loss {el_stress:.2f}, advantage {out[t]['stress_advantage']:+.2f}")
    results["carry"] = out
    P()

def main():
    rets, rf = load()
    rets["GLOBAL"] = 0.6 * rets["VTSMX"] + 0.4 * rets["VGTSX"]
    rets["USETF"] = 0.6 * rets["VTI"] + 0.4 * rets["VXUS"]
    results = {"window": [START, END]}
    lines = []
    P = lambda s="": lines.append(s)

    w = rets.loc[START:END]
    P(f"Window {START} to {END}: {len(w)} months")
    P()
    P("A. Sleeves (monthly total returns, after fund expenses)")
    P(HEADER)
    sleeves = {
        "Global stocks (60 VTSMX/40 VGTSX)": "GLOBAL",
        "Interm. Treasury (VFITX)": "VFITX",
        "High yield (VWEHX)": "VWEHX",
        "Interm. IG corporate (VFICX)": "VFICX",
        "GNMA (VFIIX)": "VFIIX",
        "Total bond (VBMFX)": "VBMFX",
    }
    results["sleeves"] = {}
    for name, col in sleeves.items():
        s = stats(w[col], rf)
        results["sleeves"][col] = s
        P(fmt_row(name, s))
    hy_minus_t = w["VWEHX"] - w["VFITX"]
    P(f"   High yield minus Treasury, mean monthly difference annualized: "
      f"{hy_minus_t.mean()*12*100:.2f} pts; months HY ahead: {(hy_minus_t>0).mean()*100:.0f}%")
    results["hy_minus_t_annualized"] = hy_minus_t.mean() * 12
    P()

    P("B. Excess return regressions on stocks and Treasuries (Newey-West SEs)")
    ex = w.sub(rf.reindex(w.index), axis=0)
    X = ex[["GLOBAL", "VFITX"]].values
    results["regressions"] = {}
    for col in ("VWEHX", "VFICX", "VFIIX"):
        beta, se, r2, lags = newey_west_ols(ex[col].values, X)
        a, bs, bt = beta
        results["regressions"][col] = {
            "alpha_ann": a * 12, "alpha_t": a / se[0], "beta_stock": bs,
            "beta_stock_t": bs / se[1], "beta_treasury": bt, "beta_treasury_t": bt / se[2],
            "r2": r2, "lags": lags,
        }
        P(f"   {col}: alpha {a*12*100:+.2f}%/yr (t {a/se[0]:.2f}), stock beta {bs:.2f} "
          f"(t {bs/se[1]:.1f}), Treasury beta {bt:.2f} (t {bt/se[2]:.1f}), R2 {r2:.2f}, lags {lags}")
    P()

    P("C. Portfolios, rebalanced each January")
    P(HEADER)
    ports = {
        "60/40 stocks/Treasuries": {"GLOBAL": 0.6, "VFITX": 0.4},
        "60/20/20 (HY for Treas.)": {"GLOBAL": 0.6, "VFITX": 0.2, "VWEHX": 0.2},
        "40/40/20 (HY for stocks)": {"GLOBAL": 0.4, "VFITX": 0.4, "VWEHX": 0.2},
        "60/40 stocks/total bond": {"GLOBAL": 0.6, "VBMFX": 0.4},
    }
    results["portfolios"] = {}
    series = {}
    for name, wts in ports.items():
        s_ret = portfolio(w, wts)
        series[name] = s_ret
        s = stats(s_ret, rf)
        results["portfolios"][name] = {"weights": wts, **s}
        P(fmt_row(name, s))
    target = ann_vol(series["40/40/20 (HY for stocks)"])
    wm = vol_matched_weight(w, target, "GLOBAL", "VFITX")
    mix = portfolio(w, {"GLOBAL": wm, "VFITX": 1 - wm})
    s = stats(mix, rf)
    results["vol_matched_mix"] = {"stock_weight": wm, **s}
    P(fmt_row(f"Stocks/Treas. {wm*100:.1f}/{(1-wm)*100:.1f} (vol-match)", s))
    tf = series["60/20/20 (HY for Treas.)"]
    base = series["60/40 stocks/Treasuries"]
    wm2 = vol_matched_weight(w, ann_vol(tf), "GLOBAL", "VFITX")
    mix2 = portfolio(w, {"GLOBAL": wm2, "VFITX": 1 - wm2})
    s2 = stats(mix2, rf)
    results["vol_matched_mix_tfund"] = {"stock_weight": wm2, **s2}
    P(fmt_row(f"Stocks/Treas. {wm2*100:.1f}/{(1-wm2)*100:.1f} (vol-match 60/20/20)", s2))
    P(f"   60/20/20 minus 60/40: {(ann_return(tf)-ann_return(base))*100:+.2f} pts/yr return, "
      f"{(ann_vol(tf)-ann_vol(base))*100:+.2f} pts vol")
    sf = series["40/40/20 (HY for stocks)"]
    P(f"   40/40/20 minus vol-matched stock/Treasury mix: {(ann_return(sf)-ann_return(mix))*100:+.2f} pts/yr")
    # rolling 10-year windows: 60/20/20 vs 60/40
    roll = []
    idx = list(w.index)
    for i in range(0, len(idx) - 120 + 1):
        a, b = idx[i], idx[i + 119]
        roll.append(period(tf, a, b) > period(base, a, b))
    P(f"   Rolling 10-year windows where 60/20/20 beat 60/40: {sum(roll)} of {len(roll)}")
    results["rolling10_tfund_beats_6040"] = [sum(roll), len(roll)]
    P()

    P("E. Calendar years in which global stocks lost money")
    P("   year   stocks  Treasury  high yield  IG corp")
    results["down_years"] = {}
    for y in range(1997, 2026):
        a, b = f"{y}-01", f"{y}-12"
        st = period(w["GLOBAL"], a, b)
        if st < 0:
            row = {k: period(w[c], a, b) for k, c in
                   (("stocks", "GLOBAL"), ("treasury", "VFITX"), ("high_yield", "VWEHX"), ("ig_corp", "VFICX"))}
            results["down_years"][y] = row
            P(f"   {y}  {row['stocks']*100:7.1f}%  {row['treasury']*100:7.1f}%  {row['high_yield']*100:9.1f}%  {row['ig_corp']*100:6.1f}%")
    P()

    carry_section(P, results)
    P("D1. Robustness: U.S. stocks only (VTSMX), 1994-01 to 2026-09")
    u = rets.loc["1994-01":END]
    P(HEADER)
    results["robust_us"] = {}
    for name, wts in {
        "60/40 stocks/Treasuries": {"VTSMX": 0.6, "VFITX": 0.4},
        "60/20/20 (HY for Treas.)": {"VTSMX": 0.6, "VFITX": 0.2, "VWEHX": 0.2},
        "40/40/20 (HY for stocks)": {"VTSMX": 0.4, "VFITX": 0.4, "VWEHX": 0.2},
    }.items():
        s = stats(portfolio(u, wts), rf)
        results["robust_us"][name] = s
        P(fmt_row(name, s))
    exu = u.sub(rf.reindex(u.index), axis=0)
    beta, se, r2, lags = newey_west_ols(exu["VWEHX"].values, exu[["VTSMX", "VFITX"]].values)
    P(f"   VWEHX on VTSMX and VFITX: alpha {beta[0]*12*100:+.2f}%/yr (t {beta[0]/se[0]:.2f}), "
      f"stock beta {beta[1]:.2f}, Treasury beta {beta[2]:.2f}, R2 {r2:.2f}")
    P()

    P("D2. Robustness: ETFs (HYG, IEF, 60 VTI/40 VXUS before VXUS's 2011 start uses VGTSX), 2007-05 to 2026-09")
    e = rets.loc["2007-05":END].copy()
    e["EQ"] = 0.6 * e["VTI"] + 0.4 * e["VXUS"].fillna(e["VGTSX"])
    P(HEADER)
    results["robust_etf"] = {}
    for name, col in {"Stocks (VTI/VXUS)": "EQ", "Treasury (IEF)": "IEF", "High yield (HYG)": "HYG"}.items():
        s = stats(e[col], rf)
        results["robust_etf"][col] = s
        P(fmt_row(name, s))
    for name, wts in {
        "60/40 stocks/IEF": {"EQ": 0.6, "IEF": 0.4},
        "60/20/20 (HYG for IEF)": {"EQ": 0.6, "IEF": 0.2, "HYG": 0.2},
        "40/40/20 (HYG for stocks)": {"EQ": 0.4, "IEF": 0.4, "HYG": 0.2},
    }.items():
        s = stats(portfolio(e, wts), rf)
        results["robust_etf"][name] = s
        P(fmt_row(name, s))
    etf_sf = portfolio(e, {"EQ": 0.4, "IEF": 0.4, "HYG": 0.2})
    we = vol_matched_weight(e, ann_vol(etf_sf), "EQ", "IEF")
    se_ = stats(portfolio(e, {"EQ": we, "IEF": 1 - we}), rf)
    results["robust_etf"]["vol_matched_to_40_40_20"] = {"stock_weight": we, **se_}
    P(fmt_row(f"Stocks/IEF {we*100:.1f}/{(1-we)*100:.1f} (vol-match 40/40/20)", se_))
    exe = e.sub(rf.reindex(e.index), axis=0)
    beta, se, r2, lags = newey_west_ols(exe["HYG"].values, exe[["EQ", "IEF"]].values)
    P(f"   HYG on stocks and IEF: alpha {beta[0]*12*100:+.2f}%/yr (t {beta[0]/se[0]:.2f}), "
      f"stock beta {beta[1]:.2f}, Treasury beta {beta[2]:.2f}, R2 {r2:.2f}")

    OUT.mkdir(exist_ok=True)
    text = "\n".join(lines) + "\n"
    (OUT / "output.txt").write_text(text)
    (OUT / "results.json").write_text(json.dumps(results, indent=2, default=float))
    print(text)


if __name__ == "__main__":
    main()
