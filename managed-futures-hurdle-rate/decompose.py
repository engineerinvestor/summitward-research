"""How much of a trend strategy's record comes from the trend signal and how
much from volatility scaling? A simplified reconstruction in the spirit of
Kim, Tse and Wald (2016), using free data. Not an investable fund.

Part A (main): 21 liquid ETFs as proxies for futures markets, monthly
rebalancing, all returns in excess of BIL. Yahoo Finance data downloaded at
run time into .cache/ and not redistributed. Cash is the 13-week Treasury
bill yield (^IRX, accrued daily), because BIL starts only in mid-2007.

  equity indices  SPY EFA EWJ EEM IWM
  government bonds SHY IEF TLT BWX
  commodities     GLD SLV USO UNG DBA DBB
  currencies      FXE FXY FXB FXA FXC FXF

Part B (robustness): AQR "Century of Factor Premia" asset-class Market series
(equity indices, fixed income, commodities), monthly excess returns, gross of
costs, 1926 onward. Downloaded into .cache/, not redistributed.

Variants (weights set at month-end t, held over month t+1):
  1 passive long, equal notional          w = 1/N
  2 passive long, volatility-scaled        w = (1/N) / vol
  3 trend sign, equal notional             w = sign(12m return) / N
  4 trend sign, volatility-scaled          w = sign(12m return) / N / vol
  5 multi-horizon, volatility-scaled       w = mean(sign 1m, 3m, 12m) / N / vol

vol is an exponentially weighted estimate from daily returns (centre of mass
60 days, as in Moskowitz-Ooi-Pedersen) in Part A, and the trailing 12-month
standard deviation of monthly returns in Part B. Every variant is rescaled to
10% full-sample volatility for display; Sharpe ratios do not depend on that.
Gross of costs; turnover is reported, and a cost of 5 bp per unit of turnover
(at the 10% scale) gives the cost-adjusted Sharpe.

Run: pip install numpy pandas openpyxl yfinance; python3 decompose.py --end 2026-12-01
"""

from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
UNIVERSE = {
    "equity": ["SPY", "EFA", "EWJ", "EEM", "IWM"],
    "bonds": ["SHY", "IEF", "TLT", "BWX"],
    "commodities": ["GLD", "SLV", "USO", "UNG", "DBA", "DBB"],
    "currencies": ["FXE", "FXY", "FXB", "FXA", "FXC", "FXF"],
}
TICKERS = [t for v in UNIVERSE.values() for t in v]
CENTURY_URL = (
    "https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/"
    "Century-of-Factor-Premia-Monthly.xlsx"
)
UA = "Mozilla/5.0 (summitward-research script)"
COST_PER_TURNOVER = 0.0005


def daily_prices(end: str) -> pd.DataFrame:
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"etf_tr_{end}.csv"
    if f.exists():
        return pd.read_csv(f, index_col=0, parse_dates=True)
    import yfinance as yf

    raw = yf.download(
        TICKERS + ["^IRX", "VT", "BND"],
        start="2004-01-01",
        end=end,
        auto_adjust=False,
        actions=True,
        progress=False,
    )
    close, div = raw["Close"], raw["Dividends"].fillna(0.0)
    # Total-return index from closes plus dividends (as in live_funds.py);
    # ^IRX is a yield and is kept as its raw close.
    gross = (close + div) / close.shift(1)
    px = gross.where(close.notna()).fillna(1.0).cumprod().where(close.notna())
    px["^IRX"] = close["^IRX"]
    px.to_csv(f)
    return px


def build_weights(rets_m: pd.DataFrame, vol: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Weights at month-end t from information through t."""

    def cum(h: int) -> pd.DataFrame:
        return (1 + rets_m).rolling(h).apply(np.prod, raw=True) - 1

    s12 = np.sign(cum(12))
    s3 = np.sign(cum(3))
    s1 = np.sign(rets_m)
    avail = s12.notna() & vol.notna()
    n = avail.sum(axis=1).replace(0, np.nan)
    one = avail.astype(float)
    inv = (1 / vol).where(avail)
    w = {
        "1_passive": one.div(n, axis=0),
        "2_passive_volscaled": inv.div(n, axis=0),
        "3_trend_sign": s12.where(avail).div(n, axis=0),
        "4_trend_volscaled": (s12 * inv).div(n, axis=0),
        "5_multi_horizon": (((s1 + s3 + s12) / 3) * inv).div(n, axis=0),
    }
    return {k: v.fillna(0.0) for k, v in w.items()}


def evaluate(
    w: dict[str, pd.DataFrame],
    rets_m: pd.DataFrame,
    start: str,
    bench: pd.Series | None,
) -> dict:
    out = {}
    for name, wt in w.items():
        held = wt.shift(1).fillna(0.0) != 0
        gaps = int((held & rets_m.isna()).loc[start:].to_numpy().sum())
        if gaps:
            raise ValueError(f"{name}: {gaps} held position-months have no return")
        port = (wt.shift(1) * rets_m.fillna(0)).sum(axis=1).loc[start:]
        port = port[
            port.index > port.index[0]
        ]  # skip first month with no prior weights
        # Full-sample scaling to 10% volatility uses the whole sample, so it sets
        # return levels and drawdowns with hindsight; the Sharpe ratio is
        # unaffected. The trailing version below scales each month by the
        # previous 36 months' realized volatility instead.
        scale = 0.10 / (port.std() * np.sqrt(12))
        r = port * scale
        trail_vol = port.rolling(36, min_periods=24).std().shift(1) * np.sqrt(12)
        rt = (port * 0.10 / trail_vol).dropna()
        trailing = {
            "start": f"{rt.index[0]:%Y-%m}",
            "sharpe": float(rt.mean() / rt.std() * np.sqrt(12)),
            "vol": float(rt.std() * np.sqrt(12)),
            "max_dd": float(
                ((1 + rt).cumprod() / (1 + rt).cumprod().cummax() - 1).min()
            ),
        }
        turn = (wt * scale).diff().abs().sum(axis=1).loc[r.index].mean() * 12
        yrs = len(r) / 12
        mu, vol = r.mean() * 12, r.std() * np.sqrt(12)
        sr = mu / vol
        rc = r - (wt * scale).diff().abs().sum(axis=1).loc[r.index] * COST_PER_TURNOVER
        yr = (1 + r).groupby(r.index.year).prod() - 1
        rec = {
            "start": f"{r.index[0]:%Y-%m}",
            "end": f"{r.index[-1]:%Y-%m}",
            "years": round(yrs, 1),
            "mean": mu,
            "sharpe": sr,
            # Lo (2002) IID standard error for a Sharpe ratio annualized from monthly
            # returns: sqrt((1 + S^2/24) / years), not the annual-data 1 + S^2/2.
            "se": float(np.sqrt((1 + sr**2 / 24) / yrs)),
            "sharpe_after_cost": rc.mean() * 12 / (rc.std() * np.sqrt(12)),
            "turnover": turn,
            "max_dd": float(((1 + r).cumprod() / (1 + r).cumprod().cummax() - 1).min()),
            "years_ret": {int(k): float(v) for k, v in yr.items()},
            "trailing_scaled": trailing,
        }
        if bench is not None:
            j = pd.concat([r, bench], axis=1).dropna()
            rec["corr_6040"] = float(np.corrcoef(j.iloc[:, 0], j.iloc[:, 1])[0, 1])
            rec["corr_window"] = f"{j.index[0]:%Y-%m}..{j.index[-1]:%Y-%m}"
        out[name] = rec
        out[name]["_series"] = r
    return out


def diff_test(a: pd.Series, b: pd.Series) -> dict:
    d = (a - b).dropna()
    t = d.mean() / (d.std() / np.sqrt(len(d)))
    return {"mean_diff": d.mean() * 12, "t": float(t)}


def report(title: str, res: dict, years: list[int]) -> None:
    print(f"\n{title}")
    for k, v in res.items():
        yrs = " ".join(
            f"{y}:{v['years_ret'].get(y, float('nan')) * 100:+5.1f}" for y in years
        )
        extra = f" corr60/40 {v['corr_6040']:+.2f}" if "corr_6040" in v else ""
        print(
            f"  {k:22s} {v['start']}..{v['end']} SR {v['sharpe']:5.2f} (SE {v['se']:.2f}) "
            f"after-cost {v['sharpe_after_cost']:5.2f} turnover {v['turnover']:.1f}x "
            f"maxDD {v['max_dd'] * 100:5.1f}%{extra} | {yrs}"
        )
        t = v["trailing_scaled"]
        print(
            f"  {'':22s} trailing-36m scaled from {t['start']}: SR {t['sharpe']:5.2f} "
            f"vol {t['vol'] * 100:4.1f}% maxDD {t['max_dd'] * 100:5.1f}%"
        )


def part_a(end: str) -> dict:
    px = daily_prices(end)
    d = px[TICKERS + ["VT", "BND"]].pct_change()
    cash_d = (px["^IRX"].ffill() / 100 / 252).shift(1).reindex(d.index).fillna(0)
    ex_d = d[TICKERS].sub(cash_d, axis=0)
    vol_d = np.sqrt((ex_d**2).ewm(com=60, min_periods=120).mean() * 261)
    vol_m = vol_d.resample("ME").last()
    pm = px[TICKERS + ["VT", "BND"]].resample("ME").last()
    rm = pm.pct_change()
    cash_m = (1 + cash_d).resample("ME").prod() - 1
    ex_m = rm[TICKERS].sub(cash_m, axis=0)
    # first full month for each ticker
    for t in TICKERS:
        first = px[t].first_valid_index()
        ex_m.loc[ex_m.index <= first + pd.offsets.MonthEnd(0), t] = np.nan
    bench = (0.6 * rm["VT"] + 0.4 * rm["BND"]) - cash_m
    w = build_weights(ex_m, vol_m)
    start = "2008-01-31"
    res = evaluate(w, ex_m, start, bench)
    n_avail = (w["1_passive"] > 0).sum(axis=1)
    print(
        f"Part A: markets with a signal at {start[:7]}: {int(n_avail.loc[:start].iloc[-1])}; at end: {int(n_avail.iloc[-1])}"
    )
    report(
        "Part A: 21 ETF proxies, returns over T-bills, after ETF expenses, before strategy costs",
        res,
        [2008, 2014, 2020, 2022, 2023],
    )
    tests = {
        "trend_sign_vs_passive": diff_test(
            res["3_trend_sign"]["_series"], res["1_passive"]["_series"]
        ),
        "trend_vol_vs_passive_vol": diff_test(
            res["4_trend_volscaled"]["_series"], res["2_passive_volscaled"]["_series"]
        ),
        "volscaled_vs_sign_trend": diff_test(
            res["4_trend_volscaled"]["_series"], res["3_trend_sign"]["_series"]
        ),
    }
    for k, v in tests.items():
        print(f"  {k}: {v['mean_diff'] * 100:+.2f}%/yr at 10% vol, t {v['t']:.2f}")
    # by asset class, vol-scaled trend vs vol-scaled passive
    by_class = {}
    for cls, tick in UNIVERSE.items():
        sub = {k: v[tick] for k, v in w.items()}
        r = evaluate(sub, ex_m[tick], start, None)
        by_class[cls] = {
            k: {"sharpe": v["sharpe"], "se": v["se"]} for k, v in r.items()
        }
        print(
            f"  {cls:12s} "
            + " ".join(f"{k.split('_', 1)[1]} {v['sharpe']:+.2f}" for k, v in r.items())
        )
    for v in res.values():
        v.pop("_series")
    return {"variants": res, "tests": tests, "by_class": by_class}


def part_b() -> dict:
    f = CACHE / "century.xlsx"
    if not f.exists():
        req = urllib.request.Request(CENTURY_URL, headers={"User-Agent": UA})
        f.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    raw = pd.read_excel(f, "Century of Factor Premia", header=None)
    hdr = raw.index[raw[0].astype(str).str.strip().eq("Date")][0]
    df = raw.iloc[hdr + 1 :].copy()
    df.columns = [str(c).strip() for c in raw.iloc[hdr]]
    df = df[pd.to_datetime(df["Date"], errors="coerce").notna()]
    df["Date"] = pd.to_datetime(df["Date"])
    cols = ["Equity indices Market", "Fixed income Market", "Commodities Market"]
    m = df.set_index("Date")[cols].astype(float)
    m.index = m.index + pd.offsets.MonthEnd(0)
    vol = m.rolling(12).std() * np.sqrt(12)
    w = build_weights(m, vol)
    res = evaluate(w, m, "1927-12-31", None)
    report(
        f"Part B: AQR Century asset-class Market series {m.index[0]:%Y-%m}..{m.index[-1]:%Y-%m} (gross)",
        res,
        [1929, 1974, 2008, 2022],
    )
    tests = {
        "trend_sign_vs_passive": diff_test(
            res["3_trend_sign"]["_series"], res["1_passive"]["_series"]
        ),
        "trend_vol_vs_passive_vol": diff_test(
            res["4_trend_volscaled"]["_series"], res["2_passive_volscaled"]["_series"]
        ),
    }
    for k, v in tests.items():
        print(f"  {k}: {v['mean_diff'] * 100:+.2f}%/yr at 10% vol, t {v['t']:.2f}")
    # AQR's terms bar redistributing its data: keep summary statistics and the
    # few years the guide quotes, not the full yearly series.
    for v in res.values():
        v.pop("_series")
        v["years_ret"] = {y: v["years_ret"][y] for y in (1929, 1974, 2008, 2022)}
    return {
        "variants": res,
        "tests": tests,
        "range": [f"{m.index[0]:%Y-%m}", f"{m.index[-1]:%Y-%m}"],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default="2026-12-01")
    a = ap.parse_args()
    out = {
        "part_a": part_a(a.end),
        "part_b": part_b(),
        "cost_per_turnover": COST_PER_TURNOVER,
    }
    (HERE / "decompose.json").write_text(json.dumps(out, indent=2, default=float))
    print("\nWrote decompose.json")


if __name__ == "__main__":
    main()
