# Is the 10-year Treasury yield the most important number in the economy?

Code and data for [the Summitward guide](https://summitward.com/learn/most-important-number-in-the-economy).

It asks seven questions (mortgage rates, Treasury returns, recessions, inflation,
growth, and stock returns over one and ten years) of seven numbers, and keeps every
result. The 10-year comes first on two: mortgage rate moves (where every number
competes as its change over the same 12 months) and ten-year Treasury returns.

A robustness section, added after review, reruns the scores on one common sample
from 1973, scores stock returns over Treasury bills, tries the 10-year minus past
inflation as an eighth number, and puts the 5- and 7-year yields on the mortgage
question. No winner changes on the common sample. The 5- and 7-year yields do as
well as the 10-year on mortgages.

```
python3 fetch_data.py          # downloads the public sources into data/
python3 fetch_data.py --maturities   # refreshes only data/h15_5y_7y.csv
python3 analyze.py             # prints every figure (saved in output.txt)
python3 analyze.py --write     # also writes most-important-number.json
```

Needs `numpy` and `pandas`. The download step also needs `curl`, `xlrd` and `openpyxl`.

## Data

| File | Source |
|---|---|
| `monthly.csv` | Federal Reserve H.15 via DBnomics (10-year, 3-month bill, Fed funds, 10-year TIPS); Freddie Mac PMMS; Fed excess bond premium; BLS CPI and unemployment; Robert Shiller (CAPE, real total return) |
| `gdp.csv` | BEA real GDP |
| `treasury_2026.csv` | Treasury daily par nominal and real yield curves |
| `acm_10y.csv` | New York Fed term premium (Adrian, Crump and Moench) |
| `fci_g.csv` | Fed staff FCI-G index and its components (computed here, not used in the guide) |
| `h15_5y_7y.csv` | Federal Reserve H.15 5- and 7-year yields via DBnomics (robustness only) |

## Limits

- Scores come from one-variable regressions on the full sample, which flatter every number.
- Each score is a straight-line fit on one number at a time.
- The out-of-sample test uses revised data and treats a quarter's GDP as known at its end,
  and CPI and CAPE as known at the end of their month. It is easier than forecasting in real time.
- October 2025 CPI was never collected; it is filled on a constant growth rate.
- The mortgage question compares moves over the same 12 months. It is not a forecast.
- Ten-year windows overlap: about seven separate decades since 1953.
- Only 11 recessions. The output has a range from resampling whole expansions.
- The Treasury fund is modeled: buy a par 10-year each month and sell it a month later at the new yield.
- The excess bond premium starts in 1973, so its scores cover a shorter period.
- The FCI-G contributions hold the index's other six prices fixed. Mortgage and BBB rates
  move with the 10-year and sit in the same model, so the 10-year's small direct share
  does not measure its total effect on growth.
