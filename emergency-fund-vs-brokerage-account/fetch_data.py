"""Download the inputs analyze.py reads. Only needed to refresh the data.

- BLS public API: CPI-U (CUUR0000SA0), people unemployed less than five weeks
  (LNS13008396), job losers and people who completed temporary jobs
  (LNS13023621), and the civilian labor force (LNS11000000).
- Kenneth French Data Library: monthly factors for Developed, Developed ex US,
  Europe and Japan, and the 12 US industry portfolios.

The US factor file in data/ is the French library's F-F_Research_Data_Factors.
The BLS API allows 25 unregistered calls a day and 10 years per call; this uses 11.

Usage: python3 fetch_data.py
"""

from __future__ import annotations

import csv
import io
import json
import urllib.request
import zipfile
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
BLS = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
SERIES = ["CUUR0000SA0", "LNS13008396", "LNS13023621", "LNS11000000"]
FRENCH_FILES = [
    "Developed_3_Factors",
    "Developed_ex_US_3_Factors",
    "Europe_3_Factors",
    "Japan_3_Factors",
    "12_Industry_Portfolios",
]
LAST_YEAR = 2026


def fetch_bls() -> None:
    rows: dict[str, dict[str, str]] = {}
    for start in range(1926, LAST_YEAR + 1, 10):
        body = json.dumps(
            {
                "seriesid": SERIES,
                "startyear": str(start),
                "endyear": str(min(start + 9, LAST_YEAR)),
            }
        ).encode()
        req = urllib.request.Request(
            BLS, data=body, headers={"Content-Type": "application/json"}
        )
        reply = json.load(urllib.request.urlopen(req, timeout=60))
        if reply["status"] != "REQUEST_SUCCEEDED":
            raise SystemExit(f"BLS: {reply}")
        for s in reply["Results"]["series"]:
            for obs in s["data"]:
                month = obs["period"][1:]
                if month == "13" or obs["value"] in ("-", ""):
                    continue
                rows.setdefault(f"{obs['year']}{month}", {})[s["seriesID"]] = obs[
                    "value"
                ]
    with open(DATA / "bls.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["month", *SERIES])
        for month in sorted(rows):
            w.writerow([month, *(rows[month].get(s, "") for s in SERIES)])
    print(f"bls.csv: {len(rows)} months")


def fetch_french() -> None:
    for name in FRENCH_FILES:
        url = f"{FRENCH}{name}_CSV.zip"
        req = urllib.request.Request(url, headers={"User-Agent": "research-script"})
        blob = urllib.request.urlopen(req, timeout=60).read()
        z = zipfile.ZipFile(io.BytesIO(blob))
        (DATA / f"{name}.csv").write_bytes(z.read(z.namelist()[0]))
        print(f"{name}.csv")


if __name__ == "__main__":
    fetch_bls()
    fetch_french()
