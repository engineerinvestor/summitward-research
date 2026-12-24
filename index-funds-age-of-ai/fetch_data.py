"""Download the inputs for analyze.py.

    python3 fetch_data.py

Ken French's files go to data/. Hendrik Bessembinder's company-level spreadsheets are
built from CRSP data, so they go to .cache/ (gitignored) and are not redistributed here.
"""

from __future__ import annotations

import io
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
CACHE = HERE / ".cache"

FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FRENCH_FILES = [
    "10_Industry_Portfolios_CSV.zip",
    "49_Industry_Portfolios_CSV.zip",
    "F-F_Research_Data_Factors_CSV.zip",
]

ASU = "https://wpcarey.asu.edu"
ASU_FILES = {
    "wc2016.xlsx": "/sites/default/files/2021-10/wealthcreation16_0.xlsx",
    "wc2019.xlsx": "/sites/default/files/2021-10/wealthcreation19.xlsx",
    "wc2022.xlsx": "/sites/default/files/2023-05/WealthCreation.2022.xlsx",
    "wc2024.xlsx": "/sites/g/files/litvpz246/files/2025-04/WealthCreation.2024.labeled.xlsx",
    "wc2025.xlsx": "/sites/g/files/litvpz246/files/2026-03/WCandRets.100years_0.xlsx",
}


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def main() -> None:
    DATA.mkdir(exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    for name in FRENCH_FILES:
        with zipfile.ZipFile(io.BytesIO(get(FRENCH + name))) as z:
            member = z.namelist()[0]
            (DATA / member).write_bytes(z.read(member))
            print("data/" + member)
    for name, path in ASU_FILES.items():
        (CACHE / name).write_bytes(get(ASU + path))
        print(".cache/" + name)


if __name__ == "__main__":
    main()
