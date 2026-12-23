# 2026-factor-investing-review

Supports https://summitward.com/learn/2026-factor-investing-review.

```bash
pip install numpy pandas yfinance
python3 review.py --asof 2026-12-21   # the preliminary edition
python3 review.py --refresh           # re-download the French files
```

`review.py` prints every figure and writes `output/results.json` (full detail),
`output/output.txt` (the printed report) and `output/site.json` (the subset the
guide shows). Yahoo downloads are cached in `.cache/`, which is not committed.

## Question

Given the factor exposures each fund had shown by the end of 2025, was its 2026
return unusual?

## Grading rules

Fixed on December 22, 2026, before the full table was run, and not to be changed
when later months arrive. They are listed at the top of `review.py`:

1. Exposures from 60 months ending December 2025 (36 minimum for a grade), on
   the five Fama-French factors plus momentum, for the fund's own region.
2. Implied return = Treasury bills + exposures x 2026 factor returns. The
   regression constant is not credited to the fund.
3. Gap = actual minus implied, summed over months. Its standard error combines
   monthly noise with uncertainty in the exposures.
4. Under one standard error is "in line", one to two is "normal error", over two
   is "outside".

Earlier years give a check on the bands: across 142 fund-years (24 funds,
2018-2025, full years) 62.0% of gaps fell within one standard error and 92.3%
within two. Seven of the 11 misses came in 2020. Seven of the 24 funds are not in
the report card (`CALIBRATION` in the script).

## Added after seeing the results

These explain the outliers and are labeled that way in the guide.

- Value split into large and small companies (`value_by_size`), and the U.S.
  grades rerun with that split (`split_value_rerun`). The split closes about one
  of AVLV's 7.8 points and almost none of VLUE's 23.1.
- `micron_check`: daily VLUE minus VTI on Micron minus VTI, January to October.
  The slope is 0.15, which accounts for 19.6 of VLUE's 26.5-point lead over VTI
  (returns summed). AVLV and DFUV have slopes near zero.
- `korea_check`: VEA held 9.2% in South Korea on September 30, 2026, and
  French's developed-markets data exclude it. Scaling that weight back to
  January gives 5.6%. Without it VEA would have returned about 9.5% through
  October, against 8.7% implied.

## Data

| Input | Source | Read |
|---|---|---|
| Factors, momentum, six size and book-to-market portfolios | Kenneth R. French Data Library, 202610 files (`data/`) | Dec 22, 2026 |
| Fund closes and distributions | Yahoo Finance via yfinance | Dec 22, 2026 |
| 14 December distributions Yahoo had not posted | StockAnalysis dividend pages (`MISSING` in the script) | Dec 22, 2026 |
| Net asset value returns to Nov 30, 2026 | Fund company pages (`ISSUER_YTD_NOV`) | Dec 22, 2026 |

Fund returns are close plus distribution over the previous close. Yahoo's
adjusted close is not used because it misses some distributions. The market-price
returns match the issuers' net asset value returns within 0.3 points for 13 of 14
funds. RSSY differs by 1.1 points because it traded below net asset value at the
end of 2025.

## Limits

- Borderline verdicts depend on rule 2. Crediting the regression constant would
  move VEA from 2.11 to 1.98 standard errors and AVGE from 0.90 to 2.41
  (`z_crediting_constant`).
- French's developed-markets factors stand in for global funds (VT, AVGE, AVGV),
  which also hold emerging markets.
- All ten U.S. funds, VTI included, came in above implied. The gaps share a
  component of about one point and are not independent.
- Factor returns are before costs.
- The file covers January to October 2026. Full-year grades need the December
  factor data, expected in February 2027.
