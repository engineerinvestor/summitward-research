"""How far apart RSSB, RSST and VT have returned, and how much of RSSB's gap
its Treasury overlay explains. Supports
https://summitward.com/learn/leverage-in-401k

Reads auto-adjusted (dividends reinvested) daily closes from Yahoo Finance via
yfinance, the same source as ../portable-alpha-and-return-stacking, and writes
returns.json next to this script. Market-price returns, not NAV returns.

The replicas are costless and rebalanced daily: VT plus a bond ETF minus BIL
(1-3 month T-bills). BIL's 0.14% expense ratio lowers the cash leg slightly,
which flatters the replicas by about that much a year.

    pip install numpy pandas yfinance
    python3 returns.py [--start 2023-12-29] [--end 2026-11-30]
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

HERE = Path(__file__).resolve().parent
TICKERS = ["VT", "RSSB", "RSST", "SPY", "IEF", "BND", "BIL"]


def pct(x: float, nd: int = 2) -> float:
    return round(100 * float(x), nd)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2023-12-29", help="base close (day before window)")
    ap.add_argument("--end", default="2026-11-30", help="last close to include")
    args = ap.parse_args()

    close = yf.download(
        TICKERS, start="2023-12-01", end=None, auto_adjust=True, progress=False
    )["Close"][TICKERS]
    close = close[(close.index >= args.start) & (close.index <= args.end)].dropna()
    rets = close.pct_change().dropna()
    series = {t: rets[t] for t in ["VT", "RSSB", "RSST", "SPY", "BND", "IEF"]}
    series["VT+IEF-BIL"] = rets.VT + rets.IEF - rets.BIL
    series["VT+BND-BIL"] = rets.VT + rets.BND - rets.BIL
    series["IEF-BIL"] = rets.IEF - rets.BIL

    years = (close.index[-1] - close.index[0]).days / 365.25
    out: dict = {
        "window": [str(close.index[0].date()), str(close.index[-1].date())],
        "years": round(years, 3),
        "trading_days": len(rets),
    }

    growth = {k: float((1 + s).prod()) for k, s in series.items()}
    cagr = {k: g ** (1 / years) - 1 for k, g in growth.items()}
    out["cumulative_pct"] = {k: pct(g - 1, 1) for k, g in growth.items()}
    out["cagr_pct"] = {k: pct(v) for k, v in cagr.items()}

    by_year: dict = {}
    for y in sorted(set(rets.index.year)):
        m = rets.index.year == y
        by_year[str(y)] = {k: pct((1 + s[m]).prod() - 1, 1) for k, s in series.items()}
    out["calendar_year_pct"] = by_year

    def gap_stats(a: str, b: str) -> dict:
        diff = series[a] - series[b]
        te = float(diff.std() * np.sqrt(252))
        monthly = (1 + series[a]).resample("ME").prod() - (1 + series[b]).resample("ME").prod()
        te_m = float(monthly.std() * np.sqrt(12))
        return {
            "cagr_gap_pts": pct(cagr[a] - cagr[b]),
            "tracking_error_daily_pct": pct(te),
            "tracking_error_monthly_pct": pct(te_m),
            # Standard error of the average yearly gap over the window.
            "std_error_pts": pct(te_m / np.sqrt(years)),
        }

    out["gaps"] = {
        "RSSB vs VT": gap_stats("RSSB", "VT"),
        "VT+IEF-BIL vs VT (overlay result)": gap_stats("VT+IEF-BIL", "VT"),
        "RSSB vs VT+IEF-BIL (fund vs replica)": gap_stats("RSSB", "VT+IEF-BIL"),
        "VT+BND-BIL vs VT": gap_stats("VT+BND-BIL", "VT"),
        "RSSB vs VT+BND-BIL": gap_stats("RSSB", "VT+BND-BIL"),
        "RSST vs VT": gap_stats("RSST", "VT"),
        "RSST vs SPY": gap_stats("RSST", "SPY"),
    }
    out["ann_vol_pct"] = {k: pct(s.std() * np.sqrt(252), 1) for k, s in series.items()}

    path = HERE / "returns.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))
    print(f"Saved {path.name}")


if __name__ == "__main__":
    main()
