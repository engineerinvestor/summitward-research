#!/usr/bin/env python3
"""Download the public data behind the economic-schools-of-thought guide.

Writes CSV files to data/. Standard library only.

Sources
- World Bank World Development Indicators (CC BY 4.0): broad money growth
  (FM.LBL.BMNY.ZG), CPI inflation (FP.CPI.TOTL.ZG) and the country list, used
  to drop regional and income-group aggregates.
- BLS public API v2 (public domain): LNS14000000, the seasonally adjusted
  monthly unemployment rate, and CUUR0000SA0, CPI-U for all items (annual
  averages).
- Federal Reserve H.6 M2, seasonally adjusted, monthly ($ billions), and BEA
  NIPA Table 1.1.5 line 1, nominal GDP at a seasonally adjusted annual rate
  ($ millions), and the BEA PCE price index (NIPA Table 2.3.4 line 1), all
  read through the DBnomics mirror.

The unregistered BLS API allows 25 requests a day and ten years per request,
so the BLS file is only downloaded when it is missing or --refresh is passed.
"""

import argparse
import csv
import json
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
HEADERS = {"User-Agent": "summitward-research/1.0"}
FIRST_YEAR, LAST_YEAR = 1995, 2023  # WDI window
BLS_START, BLS_END = 1959, 2025  # 1959 is needed for 1960 inflation


def get_json(url, payload=None):
    body = None
    headers = dict(HEADERS)
    if payload is not None:
        body = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)


def write_csv(name, header, rows):
    path = DATA / name
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"wrote data/{name} ({len(rows)} rows)")


def fetch_wdi():
    countries = get_json("https://api.worldbank.org/v2/country?format=json&per_page=400")[1]
    write_csv(
        "wdi_countries.csv",
        ["iso3", "name", "region", "income_level"],
        [
            (c["id"], c["name"], c["region"]["value"], c["incomeLevel"]["value"])
            for c in countries
        ],
    )
    for indicator, name in (
        ("FM.LBL.BMNY.ZG", "wdi_broad_money_growth.csv"),
        ("FP.CPI.TOTL.ZG", "wdi_cpi_inflation.csv"),
    ):
        url = (
            f"https://api.worldbank.org/v2/country/all/indicator/{indicator}"
            f"?format=json&date={FIRST_YEAR}:{LAST_YEAR}&per_page=20000"
        )
        meta, rows = get_json(url)
        assert meta["pages"] == 1, meta
        out = [
            (r["countryiso3code"], int(r["date"]), r["value"])
            for r in rows
            if r["countryiso3code"] and r["value"] is not None
        ]
        out.sort()
        write_csv(name, ["iso3", "year", "value"], out)
        print(f"  {indicator} last updated {meta.get('lastupdated')}")


def fetch_bls():
    rows = []
    for start in range(BLS_START, BLS_END + 1, 10):
        end = min(start + 9, BLS_END)
        payload = {
            "seriesid": ["LNS14000000", "CUUR0000SA0"],
            "startyear": str(start),
            "endyear": str(end),
            "annualaverage": True,
        }
        reply = get_json("https://api.bls.gov/publicAPI/v2/timeseries/data/", payload)
        assert reply["status"] == "REQUEST_SUCCEEDED", reply.get("message")
        for series in reply["Results"]["series"]:
            for obs in series["data"]:
                rows.append((series["seriesID"], int(obs["year"]), obs["period"], obs["value"]))
    rows.sort()
    write_csv("bls_unemployment_cpi.csv", ["series", "year", "period", "value"], rows)


def fetch_dbnomics(series_id, name):
    url = f"https://api.db.nomics.world/v22/series/{series_id}?observations=1&format=json"
    doc = get_json(url)["series"]["docs"][0]
    rows = [(p, v) for p, v in zip(doc["period"], doc["value"]) if v != "NA"]
    write_csv(name, ["period", "value"], rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="re-download the BLS file")
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True)
    fetch_wdi()
    if args.refresh or not (DATA / "bls_unemployment_cpi.csv").exists():
        fetch_bls()
    else:
        print("data/bls_unemployment_cpi.csv exists; pass --refresh to re-download")
    fetch_dbnomics("FED/H6_H6_M2/M2.M", "fed_h6_m2_sa_monthly.csv")
    fetch_dbnomics("BEA/NIPA-T10105/A191RC-Q", "bea_nominal_gdp_quarterly.csv")
    fetch_dbnomics("BEA/NIPA-T20304/DPCERG-Q", "bea_pce_price_index_quarterly.csv")


if __name__ == "__main__":
    main()
