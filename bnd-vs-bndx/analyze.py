"""BND and BNDX together, from monthly market-price total returns.

Supports https://summitward.com/compare/bnd-vs-bndx.

Downloads daily dividend-adjusted closes for BND, BNDX and VT from Yahoo
Finance (yfinance), takes month-end values, and prints for July 2013 (the first month
with a full prior month-end after BNDX's May 31, 2013 launch) to September
2026: the correlation of monthly
returns between BND and BNDX and with global stocks (VT), and the annualized
return, volatility and maximum drawdown of BND, BNDX, a 70/30 mix and a
50/50 mix rebalanced monthly, and a whole portfolio of 80% VT and 20% bonds
with and without a third of the bonds in BNDX. Needs numpy, pandas and yfinance.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

HERE = Path(__file__).resolve().parent
START, END = "2013-07", "2026-09"


def main():
    px = yf.download(["BND", "BNDX", "VT"], start="2013-05-01", end="2026-10-01",
                     auto_adjust=True, progress=False)["Close"]
    m = px.resample("ME").last().pct_change().dropna()
    m.index = m.index.strftime("%Y-%m")
    m = m.loc[START:END]
    lines = [f"Monthly returns {m.index[0]} to {m.index[-1]} ({len(m)} months), market prices"]
    lines.append(f"Correlation BND vs BNDX: {m['BND'].corr(m['BNDX']):.2f}")
    lines.append(f"Correlation with VT: BND {m['BND'].corr(m['VT']):.2f}, BNDX {m['BNDX'].corr(m['VT']):.2f}")
    for name, r in [("BND", m["BND"]), ("BNDX", m["BNDX"]),
                    ("70% BND / 30% BNDX", 0.7 * m["BND"] + 0.3 * m["BNDX"]),
                    ("50% BND / 50% BNDX", 0.5 * m["BND"] + 0.5 * m["BNDX"])]:
        w = (1 + r).cumprod()
        ann = (w.iloc[-1] ** (12 / len(r)) - 1) * 100
        vol = r.std(ddof=1) * np.sqrt(12) * 100
        dd = (w / w.cummax() - 1).min() * 100
        lines.append(f"{name:<20} return {ann:.2f}%/yr  volatility {vol:.2f}%  max drawdown {dd:.1f}%")
    lines.append("Whole portfolio, 80% VT and 20% bonds, rebalanced monthly:")
    for name, r in [("80% VT / 20% BND", 0.8 * m["VT"] + 0.2 * m["BND"]),
                    ("80% VT / 13.3% BND / 6.7% BNDX", 0.8 * m["VT"] + (0.2 * 2 / 3) * m["BND"] + (0.2 / 3) * m["BNDX"])]:
        w = (1 + r).cumprod()
        ann = (w.iloc[-1] ** (12 / len(r)) - 1) * 100
        vol = r.std(ddof=1) * np.sqrt(12) * 100
        dd = (w / w.cummax() - 1).min() * 100
        lines.append(f"  {name:<32} return {ann:.2f}%/yr  volatility {vol:.2f}%  max drawdown {dd:.1f}%")
    text = "\n".join(lines) + "\n"
    (HERE / "output").mkdir(exist_ok=True)
    (HERE / "output" / "output.txt").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
