#!/usr/bin/env python3
"""Numbers and chart data for the economic-schools-of-thought guide.

Reads data/ (see fetch_data.py) and prints:
  1. US unemployment and CPI-U inflation by year and by era (Phillips curve chart)
  2. CPI-U inflation 2011-2019 (the years after the November 2010 letter on QE)
  3. Average broad money growth against average CPI inflation by economy,
     1995-2023 (money and inflation chart)
  4. The velocity of M2 (nominal GDP / M2)
  5. PCE inflation in 2021, fourth quarter over fourth quarter, against the
     FOMC's March 2021 median projection of 2.4%

Writes output/phillips.json, output/money_inflation.json and
output/velocity.json. Standard library only.
"""

import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "output"

ERAS = [
    (1960, 1969, "1960-69"),
    (1970, 1982, "1970-82"),
    (1983, 2007, "1983-2007"),
    (2008, 2019, "2008-19"),
    (2020, 2025, "2020-25"),
]
WDI_FIRST, WDI_LAST, MIN_YEARS = 1995, 2023, 25
LOW_INFLATION = 10.0  # percent a year, average


def read_csv(name):
    with (DATA / name).open() as f:
        return list(csv.DictReader(f))


def pearson(xs, ys):
    return statistics.correlation(xs, ys)


def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            out[order[k]] = avg
        i = j + 1
    return out


def spearman(xs, ys):
    return pearson(ranks(xs), ranks(ys))


def ols_slope(xs, ys):
    return statistics.linear_regression(xs, ys).slope


def era_of(year):
    for lo, hi, label in ERAS:
        if lo <= year <= hi:
            return label
    return None


def phillips():
    unemp = defaultdict(list)
    cpi = {}
    for r in read_csv("bls_unemployment_cpi.csv"):
        if r["value"] in ("-", ""):
            continue
        year = int(r["year"])
        if r["series"] == "LNS14000000" and r["period"] != "M13":
            unemp[year].append(float(r["value"]))
        elif r["series"] == "CUUR0000SA0" and r["period"] == "M13":
            cpi[year] = float(r["value"])
    rows = []
    for year in range(1960, 2026):
        u = sum(unemp[year]) / len(unemp[year])
        infl = (cpi[year] / cpi[year - 1] - 1) * 100
        rows.append(
            {
                "year": year,
                "unemployment": round(u, 1),
                "inflation": round(infl, 1),
                "era": era_of(year),
                "months": len(unemp[year]),
            }
        )
    print("1. US unemployment rate (annual average of monthly SA) and CPI-U inflation")
    print("   (change in annual-average CPI-U), by era")
    print(f"   {'era':<10} {'years':>5} {'avg unemp':>9} {'avg infl':>8} {'min infl':>8} {'max infl':>8} {'slope':>6}")
    for lo, hi, label in ERAS:
        sub = [r for r in rows if r["era"] == label]
        us = [r["unemployment"] for r in sub]
        pis = [r["inflation"] for r in sub]
        slope = ols_slope(us, pis)
        print(
            f"   {label:<10} {len(sub):>5} {statistics.mean(us):>9.1f} {statistics.mean(pis):>8.1f}"
            f" {min(pis):>8.1f} {max(pis):>8.1f} {slope:>6.2f}"
        )
    print("   slope = OLS inflation on unemployment within the era (pp per pp), descriptive only")
    short = [r["year"] for r in rows if r["months"] < 12]
    print(f"   years with fewer than 12 monthly unemployment readings: {short} (Oct 2025 not collected)")
    for year in (1969, 1975, 1980, 2009, 2019, 2021, 2022, 2023, 2024, 2025):
        r = next(x for x in rows if x["year"] == year)
        print(f"   {year}: unemployment {r['unemployment']:.1f}%, inflation {r['inflation']:.1f}%")
    out = [{k: r[k] for k in ("year", "unemployment", "inflation", "era")} for r in rows]
    (OUT / "phillips.json").write_text(json.dumps(out, indent=1) + "\n")
    return cpi


def cpi_after_letter(cpi):
    print("\n2. CPI-U inflation (annual averages), 2011-2019")
    rates = []
    for year in range(2011, 2020):
        rate = (cpi[year] / cpi[year - 1] - 1) * 100
        rates.append(rate)
        print(f"   {year}: {rate:.1f}%")
    compound = ((cpi[2019] / cpi[2010]) ** (1 / 9) - 1) * 100
    print(f"   arithmetic mean {statistics.mean(rates):.2f}%, compound {compound:.2f}% a year")
    print(f"   highest {max(rates):.1f}%, lowest {min(rates):.1f}%")


def geo_mean_pct(values):
    return (math.exp(statistics.mean(math.log1p(v / 100) for v in values)) - 1) * 100


def money_inflation():
    meta = {r["iso3"]: r for r in read_csv("wdi_countries.csv")}
    series = {}
    for name, key in (("wdi_broad_money_growth.csv", "money"), ("wdi_cpi_inflation.csv", "cpi")):
        for r in read_csv(name):
            series.setdefault(r["iso3"], {}).setdefault(key, {})[int(r["year"])] = float(r["value"])
    rows = []
    economies_with_data = 0
    for iso3, s in series.items():
        m = meta.get(iso3)
        if m is None or m["region"].strip() == "Aggregates":
            continue
        money, cpi = s.get("money", {}), s.get("cpi", {})
        years = [y for y in range(WDI_FIRST, WDI_LAST + 1) if y in money and y in cpi]
        if money and cpi:
            economies_with_data += 1
        if len(years) < MIN_YEARS:
            continue
        rows.append(
            {
                "iso3": iso3,
                "name": m["name"],
                "money": round(geo_mean_pct([money[y] for y in years]), 2),
                "inflation": round(geo_mean_pct([cpi[y] for y in years]), 2),
                "years": len(years),
            }
        )
    rows.sort(key=lambda r: r["inflation"])
    xs = [r["money"] for r in rows]
    ys = [r["inflation"] for r in rows]
    low = [r for r in rows if r["inflation"] < LOW_INFLATION]
    high = [r for r in rows if r["inflation"] >= LOW_INFLATION]
    gaps = [r["money"] - r["inflation"] for r in rows]
    print(f"\n3. Broad money growth vs CPI inflation, geometric averages {WDI_FIRST}-{WDI_LAST}")
    print(f"   economies with both series in at least {MIN_YEARS} of {WDI_LAST - WDI_FIRST + 1} years: {len(rows)}")
    print(f"   (economies with any data on both: {economies_with_data})")
    print(f"   all:  Pearson {pearson(xs, ys):.2f}, Spearman {spearman(xs, ys):.2f}, OLS slope {ols_slope(xs, ys):.2f}")
    for label, sub in ((f"inflation < {LOW_INFLATION:.0f}%", low), (f"inflation >= {LOW_INFLATION:.0f}%", high)):
        sx = [r["money"] for r in sub]
        sy = [r["inflation"] for r in sub]
        print(
            f"   {label}: n={len(sub)}, Pearson {pearson(sx, sy):.2f}, Spearman {spearman(sx, sy):.2f},"
            f" OLS slope {ols_slope(sx, sy):.2f}"
        )
    print(f"   money growth minus inflation: median {statistics.median(gaps):.1f} pp")
    print("   highest-inflation economies:")
    for r in rows[-8:]:
        print(f"     {r['name']}: money {r['money']:.1f}%, inflation {r['inflation']:.1f}% ({r['years']} yrs)")
    print("   selected economies:")
    for iso3 in ("USA", "JPN", "CHE", "DEU", "GBR", "CHN", "IND", "BRA", "TUR", "RUS", "ZAF", "MEX"):
        r = next((x for x in rows if x["iso3"] == iso3), None)
        if r:
            print(f"     {r['name']}: money {r['money']:.1f}%, inflation {r['inflation']:.1f}% ({r['years']} yrs)")
        else:
            print(f"     {iso3}: not in sample")
    (OUT / "money_inflation.json").write_text(json.dumps(rows, indent=1) + "\n")


def velocity():
    m2 = defaultdict(list)
    for r in read_csv("fed_h6_m2_sa_monthly.csv"):
        year, month = int(r["period"][:4]), int(r["period"][5:7])
        m2[f"{year}-Q{(month - 1) // 3 + 1}"].append(float(r["value"]))
    rows = []
    for r in read_csv("bea_nominal_gdp_quarterly.csv"):
        q = r["period"]
        if len(m2.get(q, [])) == 3:
            gdp_bn = float(r["value"]) / 1000
            rows.append({"quarter": q, "velocity": round(gdp_bn / statistics.mean(m2[q]), 3)})
    peak = max(rows, key=lambda r: r["velocity"])
    trough = min(rows, key=lambda r: r["velocity"])
    print("\n4. Velocity of M2 = nominal GDP (SAAR) / quarterly average of monthly M2 (SA)")
    print(f"   peak {peak['velocity']:.2f} in {peak['quarter']}; low {trough['velocity']:.2f} in {trough['quarter']}")
    for q in ("1959-Q1", "1981-Q4", "1997-Q4", "2007-Q4", "2019-Q4", "2020-Q2", rows[-1]["quarter"]):
        r = next(x for x in rows if x["quarter"] == q)
        print(f"   {q}: {r['velocity']:.2f}")
    (OUT / "velocity.json").write_text(json.dumps(rows, indent=1) + "\n")
    level = {r["period"][:7]: float(r["value"]) for r in read_csv("fed_h6_m2_sa_monthly.csv")}
    print("   M2 growth, December to December:")
    for year in (2009, 2010, 2011, 2012, 2013, 2014, 2019, 2020, 2021, 2022, 2023):
        rate = (level[f"{year}-12"] / level[f"{year - 1}-12"] - 1) * 100
        print(f"     {year}: {rate:.1f}%")
    avg = ((level["2019-12"] / level["2010-12"]) ** (1 / 9) - 1) * 100
    print(f"     2011-2019 compound average: {avg:.1f}% a year")


def pce_2021():
    idx = {r["period"]: float(r["value"]) for r in read_csv("bea_pce_price_index_quarterly.csv")}
    print("\n5. PCE price index, fourth quarter over fourth quarter (current BEA vintage)")
    for year in (2021, 2022):
        rate = (idx[f"{year}-Q4"] / idx[f"{year - 1}-Q4"] - 1) * 100
        print(f"   {year}: {rate:.1f}%")
    print("   FOMC median projection for 2021, March 17, 2021 SEP: 2.4%")


def main():
    OUT.mkdir(exist_ok=True)
    cpi = phillips()
    cpi_after_letter(cpi)
    money_inflation()
    velocity()
    pce_2021()


if __name__ == "__main__":
    main()
