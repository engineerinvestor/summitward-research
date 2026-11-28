"""Fetch the monthly data for the junk-bond guide.

Supports https://summitward.com/learn/are-junk-bonds-worth-it.

Writes:
- data/monthly_prices.csv: month-end dividend-adjusted closes from Yahoo
  Finance via yfinance (mutual fund NAVs with distributions reinvested; ETF
  market prices with distributions reinvested).
- data/ff_rf_monthly.csv: the one-month T-bill rate (RF, percent per month)
  from Ken French's data library, F-F_Research_Data_Factors.

Needs yfinance and pandas. Data are frozen at END_MONTH; rerunning later
pulls newer prices and shifts every number. analyze.py reads only data/.
"""

import io
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
END_MONTH = "2026-10"

# Vanguard mutual funds with long histories (investor share classes), plus ETFs.
TICKERS = [
    "VTSMX",  # Total Stock Market Index, Investor (1992)
    "VGTSX",  # Total International Stock Index, Investor (1996)
    "VWEHX",  # High-Yield Corporate, Investor (1978), actively managed
    "VFITX",  # Intermediate-Term Treasury, Investor (1991)
    "VFICX",  # Intermediate-Term Investment-Grade, Investor (1993)
    "VBMFX",  # Total Bond Market Index, Investor (1986)
    "VFIIX",  # GNMA, Investor (1980)
    "VUSTX",  # Long-Term Treasury, Investor (1986)
    "HYG", "JNK", "IEF", "LQD", "VTI", "VXUS", "VT",
]

FRENCH_URL = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
    "F-F_Research_Data_Factors_CSV.zip"
)


def prices():
    import yfinance as yf

    raw = yf.download(
        TICKERS, start="1990-01-01", end="2026-11-01", auto_adjust=True,
        progress=False, threads=True,
    )["Close"]
    monthly = raw.resample("ME").last()
    monthly.index = monthly.index.strftime("%Y-%m")
    monthly = monthly.loc[:END_MONTH]
    DATA.mkdir(exist_ok=True)
    monthly.to_csv(DATA / "monthly_prices.csv", float_format="%.6f")
    first = monthly.apply(lambda s: s.first_valid_index())
    print("first month by ticker:")
    print(first.to_string())


def french_rf():
    req = urllib.request.Request(FRENCH_URL, headers={"User-Agent": "Mozilla/5.0"})
    blob = urllib.request.urlopen(req, timeout=60).read()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        text = z.read(z.namelist()[0]).decode("latin-1")
    rows = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 5 and len(parts[0]) == 6 and parts[0].isdigit():
            ym = f"{parts[0][:4]}-{parts[0][4:]}"
            rows.append((ym, float(parts[4])))
        elif rows and line.strip() == "":
            break  # monthly block ends before the annual block
    df = pd.DataFrame(rows, columns=["month", "RF"]).set_index("month")
    df.to_csv(DATA / "ff_rf_monthly.csv")
    print(f"French RF: {df.index[0]} to {df.index[-1]}")


if __name__ == "__main__":
    prices()
    french_rf()
