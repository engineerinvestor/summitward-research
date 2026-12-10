# economic-schools-of-thought

Supports https://summitward.com/learn/economic-schools-of-thought.

Two scripts, standard library only:

```bash
python3 fetch_data.py            # downloads public data into data/
python3 analyze.py               # prints the tables below; writes output/*.json
```

`fetch_data.py` skips the BLS download when `data/bls_unemployment_cpi.csv`
already exists, because the unregistered BLS API allows 25 requests a day;
pass `--refresh` to download it again.

## Data

All inputs are committed in `data/`.

- **World Bank, World Development Indicators** (CC BY 4.0). Broad money growth
  (`FM.LBL.BMNY.ZG`) and CPI inflation (`FP.CPI.TOTL.ZG`), 1995 to 2023, plus
  the country list used to drop regional and income-group aggregates. Database
  last updated 2026-11-11; retrieved 2026-12-09.
- **U.S. Bureau of Labor Statistics, public API v2** (public domain).
  `LNS14000000`, the seasonally adjusted monthly unemployment rate, and
  `CUUR0000SA0`, CPI-U for all items with annual averages, 1959 to 2025.
- **Federal Reserve H.6** M2, seasonally adjusted, monthly, and **BEA** NIPA
  Table 1.1.5 line 1 (nominal GDP, seasonally adjusted annual rate) and Table
  2.3.4 line 1 (PCE price index), all read through the DBnomics mirror
  (`FED/H6_H6_M2/M2.M`, `BEA/NIPA-T10105/A191RC-Q`,
  `BEA/NIPA-T20304/DPCERG-Q`).

## Method

1. **Phillips curve by era.** Annual unemployment is the mean of the monthly
   seasonally adjusted readings. BLS did not collect October 2025 data, so the
   2025 figure averages 11 months. Inflation is the change in the annual-average
   CPI-U. Eras: 1960-69, 1970-82, 1983-2007, 2008-19, 2020-25. The slope is an
   OLS fit of inflation on unemployment within each era and is descriptive only.
2. **CPI-U, 2011 to 2019.** Annual-average inflation, with arithmetic and
   compound means.
3. **Money growth and inflation across countries.** For each economy, the
   geometric average of broad money growth and of CPI inflation over 1995 to
   2023, kept when both series report in at least 25 of the 29 years
   (123 economies). Aggregates are dropped. Pearson and Spearman correlations
   and an OLS slope (inflation on money growth) for all economies and split at
   10% average inflation.
4. **Velocity of M2.** Quarterly nominal GDP divided by the quarter's average
   of monthly M2. M2 growth is December over December.
5. **PCE inflation.** Fourth quarter over fourth quarter, current BEA vintage,
   compared with the median FOMC projection for 2021 in the March 17, 2021
   Summary of Economic Projections (typed into the script).

## Limitations

- The cross-country comparison is a correlation of long-run averages. It does
  not show that money growth causes inflation in any one country, and broad
  money definitions differ across countries.
- Coverage is uneven. Euro-area members have no national broad money series
  after they adopt the euro. Argentina, Venezuela, Zimbabwe and Lebanon drop out
  for gaps in the CPI series, and Canada, Switzerland, Russia and Iran for short
  money series.
- Geometric averages compress hyperinflation episodes inside the window.
- Revised BEA and Fed data will move the velocity and PCE figures slightly with
  each vintage.

## Output

Run 2026-12-09 (`output/output.txt`):

```
1. US unemployment rate (annual average of monthly SA) and CPI-U inflation
   (change in annual-average CPI-U), by era
   era        years avg unemp avg infl min infl max infl  slope
   1960-69       10       4.8      2.4      1.0      5.5  -1.19
   1970-82       13       6.7      7.8      3.2     13.5   0.32
   1983-2007     25       5.8      3.1      1.6      5.4   0.13
   2008-19       12       6.5      1.8     -0.4      3.8  -0.08
   2020-25        6       4.8      3.9      1.2      8.0  -0.81
   slope = OLS inflation on unemployment within the era (pp per pp), descriptive only
   years with fewer than 12 monthly unemployment readings: [2025] (Oct 2025 not collected)
   1969: unemployment 3.5%, inflation 5.5%
   1975: unemployment 8.5%, inflation 9.1%
   1980: unemployment 7.2%, inflation 13.5%
   2009: unemployment 9.3%, inflation -0.4%
   2019: unemployment 3.7%, inflation 1.8%
   2021: unemployment 5.4%, inflation 4.7%
   2022: unemployment 3.6%, inflation 8.0%
   2023: unemployment 3.6%, inflation 4.1%
   2024: unemployment 4.0%, inflation 2.9%
   2025: unemployment 4.3%, inflation 2.6%

2. CPI-U inflation (annual averages), 2011-2019
   2011: 3.2%
   2012: 2.1%
   2013: 1.5%
   2014: 1.6%
   2015: 0.1%
   2016: 1.3%
   2017: 2.1%
   2018: 2.4%
   2019: 1.8%
   arithmetic mean 1.79%, compound 1.78% a year
   highest 3.2%, lowest 0.1%

3. Broad money growth vs CPI inflation, geometric averages 1995-2023
   economies with both series in at least 25 of 29 years: 123
   (economies with any data on both: 164)
   all:  Pearson 0.94, Spearman 0.85, OLS slope 0.84
   inflation < 10%: n=100, Pearson 0.70, Spearman 0.77, OLS slope 0.38
   inflation >= 10%: n=23, Pearson 0.96, Spearman 0.88, OLS slope 0.92
   money growth minus inflation: median 6.3 pp
   highest-inflation economies:
     Ghana: money 30.5%, inflation 19.1% (29 yrs)
     Malawi: money 28.3%, inflation 19.1% (29 yrs)
     Ukraine: money 26.7%, inflation 20.3% (29 yrs)
     Suriname: money 33.8%, inflation 26.8% (27 yrs)
     Turkiye: money 38.1%, inflation 27.7% (29 yrs)
     Sudan: money 36.5%, inflation 29.9% (26 yrs)
     Belarus: money 51.8%, inflation 42.2% (27 yrs)
     Angola: money 70.0%, inflation 64.6% (28 yrs)
   selected economies:
     United States: money 6.6%, inflation 2.5% (29 yrs)
     Japan: money 1.7%, inflation 0.3% (29 yrs)
     CHE: not in sample
     DEU: not in sample
     United Kingdom: money 8.0%, inflation 2.4% (29 yrs)
     China: money 15.2%, inflation 2.6% (29 yrs)
     India: money 14.7%, inflation 6.6% (27 yrs)
     Brazil: money 16.1%, inflation 8.2% (29 yrs)
     Turkiye: money 38.1%, inflation 27.7% (29 yrs)
     RUS: not in sample
     South Africa: money 11.2%, inflation 5.6% (29 yrs)
     Mexico: money 12.7%, inflation 7.9% (29 yrs)

4. Velocity of M2 = nominal GDP (SAAR) / quarterly average of monthly M2 (SA)
   peak 2.19 in 1997-Q3; low 1.13 in 2020-Q2
   1959-Q1: 1.77
   1981-Q4: 1.89
   1997-Q4: 2.18
   2007-Q4: 1.97
   2019-Q4: 1.44
   2020-Q2: 1.13
   2026-Q3: 1.42
   M2 growth, December to December:
     2009: 3.7%
     2010: 3.7%
     2011: 9.8%
     2012: 8.3%
     2013: 5.5%
     2014: 6.0%
     2019: 6.7%
     2020: 24.5%
     2021: 12.4%
     2022: -1.0%
     2023: -2.4%
     2011-2019 compound average: 6.3% a year

5. PCE price index, fourth quarter over fourth quarter (current BEA vintage)
   2021: 5.7%
   2022: 6.1%
   FOMC median projection for 2021, March 17, 2021 SEP: 2.4%
```
