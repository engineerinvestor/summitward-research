"""Download the two public inputs and write the small CSVs analyze.py reads.

Needs pandas and xlrd. Running it is optional: the CSVs are committed.

    python3 fetch_data.py

data/shiller_monthly.csv   Robert Shiller's ie_data.xls (shillerdata.com)
data/french_monthly.csv    Fama-French five factors, monthly (percent)
"""

from __future__ import annotations

import csv
import io
import re
import subprocess
import zipfile
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
LANDING = "https://shillerdata.com/"
FRENCH = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
    "F-F_Research_Data_5_Factors_2x3_CSV.zip"
)


def get(url: str) -> bytes:
    # shillerdata.com fails over HTTP/2, so force 1.1.
    cmd = ["curl", "-fsSL", "--http1.1", "-A", "Mozilla/5.0", url]
    return subprocess.run(cmd, check=True, capture_output=True).stdout


def shiller() -> None:
    html = get(LANDING).decode("utf-8", "replace")
    m = re.search(r'(//img1\.wsimg\.com[^"\s]+ie_data\.xls[^"\s]*)', html)
    if not m:
        raise RuntimeError("ie_data.xls link not found on shillerdata.com")
    url = "https:" + m.group(1)
    df = pd.read_excel(io.BytesIO(get(url)), sheet_name="Data", header=7)
    df = df[pd.to_numeric(df["Date"], errors="coerce").notna()]
    # The sheet repeats column titles, so pandas adds suffixes: "Price.1" is the
    # real total-return price and "Yield" is Shiller's excess CAPE yield.
    cols = {
        "P": "price",
        "E": "eps",
        "CPI": "cpi",
        "Price": "real_price",
        "Price.1": "real_total_return",
        "Earnings": "real_eps",
        "CAPE": "cape",
        "Yield": "excess_cape_yield",
        "TR CAPE": "cape_total_return",
    }
    with open(DATA / "shiller_monthly.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["month", *cols.values()])
        for _, r in df.iterrows():
            d = float(r["Date"])
            month = f"{int(d)}-{round((d - int(d)) * 100):02d}"
            vals = [pd.to_numeric(r[c], errors="coerce") for c in cols]
            w.writerow([month, *["" if pd.isna(v) else f"{v:.6g}" for v in vals]])
    print("Shiller:", url)


def french() -> None:
    z = zipfile.ZipFile(io.BytesIO(get(FRENCH)))
    text = z.read(z.namelist()[0]).decode("latin1")
    with open(DATA / "french_monthly.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["month", "mkt_rf", "smb", "hml", "rmw", "cma", "rf"])
        for line in text.splitlines():
            cells = [c.strip() for c in line.split(",")]
            if re.fullmatch(r"\d{6}", cells[0]):
                w.writerow([f"{cells[0][:4]}-{cells[0][4:]}", *cells[1:7]])
    print("French:", FRENCH)


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    shiller()
    french()
