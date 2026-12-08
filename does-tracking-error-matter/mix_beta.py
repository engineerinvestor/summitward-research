"""Beta of a 70% VTI / 30% AVUV mix against VTI, Oct 2019 to Sep 2026.

Supplies MIX_BETA in analyze.py (the calculator's VTI/AVUV preset). Monthly
total returns from Yahoo adjusted closes (auto_adjust=True, month-end), the
same source and window as quant-investing-factor-risk-models; excess returns
over the Ken French one-month T-bill rate in data/. Requires pandas and
yfinance; prices are cached in ./.cache/ (not committed).

    python3 mix_beta.py
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

from analyze import read_block

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"


def yahoo_monthly(ticker: str) -> pd.Series:
    CACHE.mkdir(exist_ok=True)
    local = CACHE / f"{ticker}.csv"
    if not local.exists():
        import yfinance as yf

        for attempt in range(3):
            px = yf.download(ticker, start="2019-01-01", end="2026-10-01", auto_adjust=True, progress=False)
            if len(px):
                break
            time.sleep(3 * (attempt + 1))
        close = px["Close"]
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        close.to_csv(local)
    close = pd.read_csv(local, index_col=0, parse_dates=True).iloc[:, 0]
    r = close.resample("ME").last().pct_change().dropna()
    r.index = r.index.to_period("M")
    return r


ff = read_block(HERE / "data" / "F-F_Research_Data_Factors.csv", "Mkt-RF")
rf = pd.Series({pd.Period(f"{k[:4]}-{k[4:]}", "M"): v[3] / 100 for k, v in ff.items()}, name="rf")
df = pd.DataFrame({"vti": yahoo_monthly("VTI"), "avuv": yahoo_monthly("AVUV")}).join(rf, how="inner")
df = df.loc["2019-10":"2026-09"]
mix = 0.7 * df.vti + 0.3 * df.avuv
x, y = df.vti - df.rf, mix - df.rf
beta = y.cov(x) / x.var()
te = (mix - df.vti).std() * 12**0.5
print(f"{df.index[0]} to {df.index[-1]}, {len(df)} months")
print(f"70/30 VTI/AVUV vs VTI: beta {beta:.3f}, tracking error {te:.2%}")
