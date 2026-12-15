"""Download the public inputs and write the small CSVs analyze.py reads.

Needs numpy, pandas and xlrd. Running it is optional: the CSVs are committed.

    python3 fetch_data.py

data/monthly.csv        Fed H.15 yields (via DBnomics), Freddie Mac 30-year
                        mortgage rate (monthly mean of the weekly survey), excess
                        bond premium, CPI-U and unemployment (BLS), CAPE and the
                        real total-return index (Shiller)
data/gdp.csv            real GDP, quarterly (BEA, via DBnomics)
data/treasury_2026.csv  Treasury par yields, nominal and real, daily for 2026
data/fci_g.csv          Federal Reserve staff FCI-G index and its components
data/acm_10y.csv        New York Fed ACM 10-year term premium, daily since 2023
data/h15_5y_7y.csv      Fed H.15 5- and 7-year yields (via DBnomics), for the
                        robustness checks; `python3 fetch_data.py --maturities`
                        refreshes only this file
"""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
H15 = {
    "y10": "RIFLGFCY10_N.M",  # 10-year Treasury, constant maturity
    "bill_discount": "RIFSGFSM03_N.M",  # 3-month bill, secondary market, discount basis
    "funds": "RIFSPFF_N.M",  # effective federal funds rate
    "tips10": "RIFLGFCY10_XII_N.M",  # 10-year TIPS, constant maturity
}
TSY = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rates.csv/2026/all?type={}&field_tdr_date_value=2026&page&_format=csv"
)


def get(url: str, *extra: str) -> bytes:
    cmd = ["curl", "-fsSL", "--http1.1", "--max-time", "180", "-A", "Mozilla/5.0", *extra, url]
    return subprocess.run(cmd, check=True, capture_output=True).stdout


def dbnomics(series: str) -> pd.Series:
    raw = json.loads(get(f"https://api.db.nomics.world/v22/series/{series}?observations=1&format=json"))
    doc = raw["series"]["docs"][0]
    values = pd.to_numeric(pd.Series(doc["value"]), errors="coerce").to_numpy()
    return pd.Series(values, index=doc["period"])


def bls() -> pd.DataFrame:
    """CPI-U, not seasonally adjusted, and the unemployment rate, 10 years a request."""
    ids = {"CUUR0000SA0": "cpi", "LNS14000000": "unemployment"}
    out: dict[str, dict[str, float]] = {name: {} for name in ids.values()}
    for start in range(1947, 2027, 10):
        body = json.dumps(
            {"seriesid": list(ids), "startyear": str(start), "endyear": str(min(start + 9, 2026))}
        )
        raw = json.loads(
            get(
                "https://api.bls.gov/publicAPI/v1/timeseries/data/",
                "-H",
                "Content-Type: application/json",
                "-d",
                body,
            )
        )
        if raw["status"] != "REQUEST_SUCCEEDED":
            raise RuntimeError(raw["message"])
        for s in raw["Results"]["series"]:
            for o in s["data"]:
                if re.fullmatch(r"M(0[1-9]|1[0-2])", o["period"]):
                    v = pd.to_numeric(o["value"], errors="coerce")
                    if pd.notna(v):
                        out[ids[s["seriesID"]]][f"{o['year']}-{o['period'][1:]}"] = float(v)
    return pd.DataFrame(out).sort_index()


def shiller() -> pd.DataFrame:
    html = get("https://shillerdata.com/").decode("utf-8", "replace")
    url = "https:" + re.search(r'(//img1\.wsimg\.com[^"\s]+ie_data\.xls[^"\s]*)', html).group(1)
    df = pd.read_excel(io.BytesIO(get(url)), sheet_name="Data", header=7)
    df = df[pd.to_numeric(df["Date"], errors="coerce").notna()]
    d = df["Date"].astype(float)
    df.index = [f"{int(v)}-{round((v - int(v)) * 100):02d}" for v in d]
    out = df[["CAPE", "Price.1"]].apply(pd.to_numeric, errors="coerce")
    out.columns = ["cape", "real_total_return"]
    return out


def extra_maturities() -> None:
    """The 5- and 7-year yields, kept apart so the main files stay as they were."""
    cols = {}
    for name, series in {"y5": "RIFLGFCY05_N.M", "y7": "RIFLGFCY07_N.M"}.items():
        s = dbnomics(f"FED/H15/{series}")
        s.index = [p[:7] for p in s.index]
        cols[name] = s
    out = pd.DataFrame(cols).loc["1952-01":"2026-11"]
    out.index.name = "month"
    out.round(4).to_csv(DATA / "h15_5y_7y.csv")


def main() -> None:
    if "--maturities" in sys.argv:
        extra_maturities()
        return
    cols = {}
    for name, series in H15.items():
        s = dbnomics(f"FED/H15/{series}")
        s.index = [p[:7] for p in s.index]
        cols[name] = s
    pmms = pd.read_csv(io.BytesIO(get("https://www.freddiemac.com/pmms/docs/PMMS_history.csv")))
    when = pd.to_datetime(pmms["date"])
    cols["mortgage"] = pmms["pmms30"].astype(float).groupby(when.dt.strftime("%Y-%m")).mean()
    ebp = pd.read_csv(io.BytesIO(get("https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv")))
    cols["ebp"] = ebp.set_index(ebp["date"].str[:7])["ebp"]
    monthly = pd.DataFrame(cols).join(bls(), how="outer").join(shiller(), how="outer")
    monthly = monthly.loc["1952-01":"2026-11"]
    monthly.index.name = "month"
    monthly.round(4).to_csv(DATA / "monthly.csv")

    gdp = dbnomics("BEA/NIPA-T10106/A191RX-Q").rename("real_gdp")
    gdp.index.name = "quarter"
    gdp.to_csv(DATA / "gdp.csv")

    nominal = pd.read_csv(io.BytesIO(get(TSY.format("daily_treasury_yield_curve"))))
    real = pd.read_csv(io.BytesIO(get(TSY.format("daily_treasury_real_yield_curve"))))
    day = nominal[["Date", "3 Mo", "2 Yr", "5 Yr", "10 Yr"]].merge(
        real[["Date", "10 YR", "20 YR", "30 YR"]], on="Date"
    )
    day.columns = ["date", "m3", "y2", "y5", "y10", "tips10", "tips20", "tips30"]
    day["date"] = pd.to_datetime(day["date"]).dt.strftime("%Y-%m-%d")
    day.sort_values("date").to_csv(DATA / "treasury_2026.csv", index=False)

    fci = pd.read_csv(
        io.BytesIO(
            get("https://www.federalreserve.gov/econres/notes/feds-notes/fci_g_public_monthly_3yr.csv")
        )
    )
    fci.round(5).to_csv(DATA / "fci_g.csv", index=False)

    acm = pd.read_excel(
        io.BytesIO(
            get("https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremium.xls")
        ),
        sheet_name="ACM Daily",
    )
    acm["DATE"] = pd.to_datetime(acm["DATE"])
    acm = acm.loc[acm["DATE"] >= "2023-01-01", ["DATE", "ACMY10", "ACMTP10", "ACMRNY10"]]
    acm.columns = ["date", "fitted_yield", "term_premium", "expected_short_rate"]
    acm.round(4).to_csv(DATA / "acm_10y.csv", index=False)
    extra_maturities()


if __name__ == "__main__":
    main()
