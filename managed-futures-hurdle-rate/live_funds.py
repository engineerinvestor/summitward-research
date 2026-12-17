"""Live, after-fee record of retail managed-futures funds, and a realized
stack vs. carve-out comparison against a global 60/40.

Data: Yahoo Finance closes and dividends (market prices for ETFs, NAV for
mutual funds), downloaded at run time into .cache/ and not redistributed.
Total returns are built here as (close + dividend) / previous close and
compounded to month-ends; Yahoo's adjusted close is not used. Calendar years
are checked against sponsor-published returns (SPONSOR below).

Two Yahoo gaps found in the Dec 2026 check, and how they are handled:
- ASFYX went ex-dividend on 2026-12-15 (about 15% of NAV) with no dividend
  on Yahoo. The default --end of 2026-12-01 stops at the last full month.
- KMLM fell $3.54 on its 2022-12-28 ex-date, but Yahoo records a $2.481
  distribution, and its 2022 total return (24.5%) is well short of the 30.52%
  in KMLM's prospectus. KMLM is printed as a diagnostic only.

Benchmark: 60% VT + 40% BND, rebalanced monthly. VBINX (Vanguard Balanced
Index, U.S. 60/40) is a robustness check. Cash: BIL.

Stack:     R_B + x (R_A - R_cash) - x * extra_cost/12
Carve-out: (1 - x) R_B + x R_A
x = 20%. The fund return is already net of the fund's own fee. The costless
stack charges nothing for the stacking wrapper; the costed stack charges
`--stack-cost` (default 0.25%/yr per sleeve dollar: RSST's 0.99% fee minus a
0.85% standalone fund and a 0.03% index fund, plus a financing spread on the
equity futures). Run:

    pip install numpy pandas yfinance
    python3 live_funds.py --end 2026-12-01
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
FUNDS = ["AQMIX", "ASFYX", "DBMF", "CTA", "RSST"]
DIAGNOSTIC = ["KMLM"]
OTHER = ["VT", "BND", "VBINX", "BIL", "SPY"]

# Sponsor-published calendar-year total returns (%), for the cross-check.
# AQMIX (Class I, NAV): AQR fact sheet 9/30/2026 and annual reports.
# ASFYX (Class I, NAV): Virtus fact sheet 9/30/2026 and Natixis annual reports.
# DBMF (NAV): iMGP annual reports; Yahoo uses market price, so expect gaps.
# KMLM: prospectus bar chart, 7/31/2026.
SPONSOR = {
    "AQMIX": dict(
        zip(
            range(2011, 2026),
            [
                -6.37,
                2.99,
                9.40,
                9.69,
                2.00,
                -8.43,
                -0.97,
                -8.88,
                1.93,
                -0.41,
                -1.06,
                35.38,
                1.80,
                8.41,
                14.63,
            ],
        )
    ),
    "ASFYX": dict(
        zip(
            range(2011, 2026),
            [
                0.57,
                -10.90,
                12.75,
                22.21,
                -1.22,
                -5.47,
                6.48,
                -12.35,
                8.35,
                13.56,
                3.53,
                35.65,
                -10.32,
                -3.22,
                -9.67,
            ],
        )
    ),
    "DBMF": dict(zip(range(2021, 2026), [9.80, 23.07, -8.72, 7.18, 13.85])),
    "KMLM": dict(zip(range(2021, 2026), [7.34, 30.52, -5.98, -1.07, -3.21])),
}


def load(end: str) -> pd.DataFrame:
    """Daily total-return index per ticker from closes plus dividends."""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"tr_{end}.csv"
    if f.exists():
        return pd.read_csv(f, index_col=0, parse_dates=True)
    import yfinance as yf

    raw = yf.download(
        FUNDS + DIAGNOSTIC + OTHER,
        start="2009-12-01",
        end=end,
        auto_adjust=False,
        actions=True,
        progress=False,
    )
    close, div = raw["Close"], raw["Dividends"].fillna(0.0)
    gross = (close + div) / close.shift(1)
    tr = gross.where(close.notna()).fillna(1.0).cumprod().where(close.notna())
    tr.to_csv(f)
    return tr


def ann_stats(r: pd.Series, cash: pd.Series, bench: pd.Series | None = None) -> dict:
    n = len(r)
    yrs = n / 12
    ex = r - cash
    mu = ex.mean() * 12
    vol = ex.std() * np.sqrt(12)
    sr = mu / vol
    w = (1 + r).cumprod()
    out = {
        "start": f"{r.index[0]:%Y-%m}",
        "end": f"{r.index[-1]:%Y-%m}",
        "months": n,
        "cagr": (w.iloc[-1] ** (1 / yrs) - 1),
        "excess": mu,
        "vol": vol,
        "sharpe": sr,
        "sharpe_se": float(np.sqrt((1 + sr**2 / 2) / yrs)),
        "max_dd": float((w / w.cummax() - 1).min()),
    }
    if bench is not None:
        out["corr"] = float(np.corrcoef(r, bench)[0, 1])
        out["te"] = float((r - bench).std() * np.sqrt(12))
    return out


def fmt(d: dict) -> str:
    s = (
        f"{d['start']}..{d['end']} ({d['months'] / 12:.1f}y) CAGR {d['cagr'] * 100:5.2f}% "
        f"ex {d['excess'] * 100:5.2f}% vol {d['vol'] * 100:4.1f}% SR {d['sharpe']:5.2f} "
        f"(SE {d['sharpe_se']:.2f}) maxDD {d['max_dd'] * 100:5.1f}%"
    )
    if "corr" in d:
        s += f" corr {d['corr']:+.2f} TE {d['te'] * 100:.2f}%"
    return s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default="2026-12-01")
    ap.add_argument("--x", type=float, default=0.20)
    ap.add_argument("--stack-cost", type=float, default=0.0025)
    a = ap.parse_args()

    px = load(a.end)
    m = px.resample("ME").last().pct_change().iloc[1:]
    m["G6040"] = 0.6 * m["VT"] + 0.4 * m["BND"]
    last = px.dropna(how="all").index[-1]
    partial = last < last + pd.offsets.MonthEnd(0) - pd.offsets.BDay(1)
    print(
        f"Last close in data: {last:%Y-%m-%d}"
        + (" (final month is partial)" if partial else "")
    )
    out: dict = {"last_close": f"{last:%Y-%m-%d}", "funds": {}, "calendar": {}}

    for f in FUNDS:
        rec: dict = {}
        for bname in ("G6040", "VBINX"):
            d = m[[f, bname, "BIL"]].dropna()
            # drop a partial first month: require a prior month-end close
            first_close = px[f].first_valid_index()
            d = d[d.index > first_close + pd.offsets.MonthEnd(0)]
            A, B, c = d[f], d[bname], d["BIL"]
            x = a.x
            stack0 = B + x * (A - c)
            stackc = stack0 - x * a.stack_cost / 12
            carve = (1 - x) * B + x * A
            block = {
                "fund": ann_stats(A, c, B),
                "bench": ann_stats(B, c, B),
                "stack_costless": ann_stats(stack0, c, B),
                "stack_costed": ann_stats(stackc, c, B),
                "carve": ann_stats(carve, c, B),
                "subperiods": {},
            }
            # t-statistics of the monthly return differences against the 60/40
            for k, ser in (("stack_costed", stackc), ("carve", carve)):
                diff = ser - B
                block[f"t_{k}_minus_bench"] = float(
                    diff.mean() / diff.std() * np.sqrt(len(diff))
                )
            for lab, (s, e) in {
                "before_2022": (None, "2021-12-31"),
                "2022_on": ("2022-01-01", None),
            }.items():
                dd = d.loc[s:e]
                if len(dd) >= 24:
                    block["subperiods"][lab] = {
                        "fund": ann_stats(dd[f], dd["BIL"], dd[bname]),
                        "bench": ann_stats(dd[bname], dd["BIL"], dd[bname]),
                        "stack_costless": ann_stats(
                            dd[bname] + x * (dd[f] - dd["BIL"]), dd["BIL"], dd[bname]
                        ),
                        "carve": ann_stats(
                            (1 - x) * dd[bname] + x * dd[f], dd["BIL"], dd[bname]
                        ),
                    }
            rec[bname] = block
        out["funds"][f] = rec
        g = rec["G6040"]
        print(f"\n{f} vs global 60/40")
        for k in ("fund", "bench", "stack_costless", "stack_costed", "carve"):
            print(f"  {k:15s} {fmt(g[k])}")
        print(
            f"  t-stat vs 60/40: stack (costed) {g['t_stack_costed_minus_bench']:+.2f}, "
            f"carve {g['t_carve_minus_bench']:+.2f}"
        )
        for lab, sp in g["subperiods"].items():
            print(f"  [{lab}]")
            for k in ("fund", "bench", "stack_costless", "carve"):
                print(f"    {k:13s} {fmt(sp[k])}")
        v = rec["VBINX"]
        print(
            f"  VBINX check: fund SR {v['fund']['sharpe']:.2f} corr {v['fund']['corr']:+.2f}; "
            f"stack CAGR {v['stack_costless']['cagr'] * 100:.2f}% carve {v['carve']['cagr'] * 100:.2f}% "
            f"60/40 {v['bench']['cagr'] * 100:.2f}%"
        )

    # The issuer's forward Sharpe ratio of 0.30 applies to stocks and bonds
    # separately; a 60/40 of two 0.30 assets has a higher Sharpe ratio. Use VT
    # and BND volatilities and correlation over the AQMIX window.
    d = m[["VT", "BND", "BIL"]].dropna().loc["2010-02":]
    ex = d[["VT", "BND"]].sub(d["BIL"], axis=0)
    vs, vb = ex.std() * np.sqrt(12)
    rho_sb = float(ex.corr().iloc[0, 1])
    mu = 0.6 * 0.30 * vs + 0.4 * 0.30 * vb
    vol = float(np.sqrt(0.36 * vs**2 + 0.16 * vb**2 + 0.48 * rho_sb * vs * vb))
    out["issuer_6040"] = {
        "asset_sharpe": 0.30,
        "vol_vt": float(vs),
        "vol_bnd": float(vb),
        "corr": rho_sb,
        "vol_6040": vol,
        "sharpe_6040": mu / vol,
    }
    print(
        f"\n60/40 Sharpe if stocks and bonds each have Sharpe 0.30 (VT vol {vs * 100:.1f}%, "
        f"BND {vb * 100:.1f}%, corr {rho_sb:+.2f}): {mu / vol:.2f}"
    )

    # RSST's implied trend sleeve: RSST minus SPY (U.S. large-cap leg)
    d = m[["RSST", "SPY", "BIL"]].dropna()
    d = d[d.index > px["RSST"].first_valid_index() + pd.offsets.MonthEnd(0)]
    sleeve = d["RSST"] - d["SPY"]
    st = {
        "start": f"{d.index[0]:%Y-%m}",
        "end": f"{d.index[-1]:%Y-%m}",
        "months": len(d),
        "excess": sleeve.mean() * 12,
        "vol": sleeve.std() * np.sqrt(12),
    }
    st["sharpe"] = st["excess"] / st["vol"]
    st["corr_spy"] = float(np.corrcoef(sleeve, d["SPY"])[0, 1])
    out["rsst_sleeve"] = st
    print(
        f"\nRSST minus SPY {st['start']}..{st['end']}: {st['excess'] * 100:.2f}%/yr, vol "
        f"{st['vol'] * 100:.1f}%, SR {st['sharpe']:.2f}, corr SPY {st['corr_spy']:+.2f}"
    )

    y = px.resample("YE").last().pct_change()
    cal = (y[FUNDS + DIAGNOSTIC + ["VBINX", "BIL"]] * 100).round(2)
    gy = ((1 + m[["G6040"]]).groupby(m.index.year).prod() - 1) * 100
    print("\nCalendar-year returns (%), year-end closes; first year partial:")
    cal.index = cal.index.year
    cal["G6040"] = gy["G6040"].round(1)
    print(cal.loc[2010:].to_string())
    out["calendar"] = json.loads(cal.loc[2010:].to_json())

    print(
        "\nCross-check against sponsor calendar-year returns (Yahoo minus sponsor, pp):"
    )
    out["sponsor_check"] = {}
    for t, ref in SPONSOR.items():
        diffs = {yr: round(float(cal.loc[yr, t]) - v, 2) for yr, v in ref.items()}
        worst = max(diffs.values(), key=abs)
        out["sponsor_check"][t] = {"diffs": diffs, "max_abs": abs(worst)}
        print(f"  {t:6s} max |diff| {abs(worst):.2f}  {diffs}")

    (HERE / "live_funds.json").write_text(json.dumps(out, indent=2, default=float))
    print("\nWrote live_funds.json")


if __name__ == "__main__":
    main()
