# Is the 10-year Treasury yield the most important number in the economy?

Code and data for [the Summitward guide](https://summitward.com/learn/most-important-number-in-the-economy).

It asks seven questions (mortgage rates, Treasury returns, recessions, inflation,
growth, and stock returns over one and ten years) of seven numbers, and keeps every
result. The 10-year's level comes first on mortgage rate moves and on ten-year
Treasury returns.

```
python3 fetch_data.py          # downloads the public sources into data/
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

## Limits

- Scores come from one-variable regressions on the full sample, which flatter every number.
- The out-of-sample test uses revised data and treats a quarter's GDP as known at its end.
- The mortgage question compares moves over the same 12 months. It is not a forecast.
- Ten-year windows overlap: about seven separate decades since 1953.
- Only 11 recessions. The output has a range from resampling whole expansions.
- The Treasury fund is modeled: buy a par 10-year each month and sell it a month later at the new yield.
- The excess bond premium starts in 1973, so its scores cover a shorter period.
