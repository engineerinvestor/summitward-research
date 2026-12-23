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

Fixed on December 22, 2026, before the full table was run. They are listed at
the top of `review.py`:

1. Exposures from 60 months ending December 2025 (36 minimum for a grade), on
   the five Fama-French factors plus momentum, for the fund's own region.
2. Implied return = Treasury bills + exposures x 2026 factor returns. The
   regression constant is not credited to the fund.
3. Gap = actual minus implied, both compounded. It equals a weighted sum of the
   monthly differences, and its standard error applies the same weights to
   monthly noise and to uncertainty in the exposures.
4. Under one standard error is "in line", one to two is "normal error", over two
   is "outside" (printed as "large gap" in the guide).

**One amendment.** The first edition summed the monthly differences, so the gap
did not equal the two compounded returns beside it. MTUM showed 14.4 implied,
14.0 actual and a gap of +1.6. Rule 3 now compounds both. AVEM moved from in line
(0.99) to normal error (1.07); no other verdict changed. The first measure is
still in `results.json` (`gap_summed`, `z_summed`, `verdict_summed`) and in
`output.txt`. The rules do not change again when later months arrive.

## How far to trust the bands

- **Earlier years.** Over the first ten months of 2018 to 2025 (142 fund-years,
  24 funds), 63.4% of gaps fell within one standard error and 93.7% within two.
  Seven of the nine misses came in 2020. Over full years the shares are 61.3% and
  93.0%. Seven of the 24 funds are not in the report card (`CALIBRATION`).
- **Chance.** Four of 21 funds landed outside. Allowing for the funds' tendency to
  miss together, chance alone gives four or more in 11.9% of draws with correlated
  normal errors and 4.1% when five-month blocks of the funds' own residuals are
  resampled (`chance`). Only 39 months are common to all 21 funds, so the second
  figure is rough.
- **Window.** VLUE and AVLV are outside with 36, 48 or 60 months of history. VTI is
  at 2.00, 2.08 and 2.31 standard errors, VEA at 1.84, 1.83 and 2.01. AVUV and
  DFSVX are outside only with 36, and AVLV is at 2.64, 2.03 and 2.06 (`windows`).

## Added after seeing the results

These explain the outliers and are labeled that way in the guide.

- Value split into large and small companies (`value_by_size`), and the U.S.
  grades rerun with that split (`split_value_rerun`). The split closes about one
  of AVLV's 9.1 points, which moves it inside two standard errors (1.83), and almost none of VLUE's 26.1.
- `micron_check`: daily VLUE minus VTI on Micron minus VTI, January to October.
  The slope is 0.15. Micron's own return beyond its factor exposures, times that
  slope, is 92% of VLUE's gap (both as monthly sums). AVLV and DFUV have slopes
  near zero.
- `vti_minus_french_market`: VTI has differed from French's U.S. market by -3.1 to
  +1.7 points a year over 2013 to 2025. Graded against VTI (`relative`), only VLUE stays
  outside among the other nine U.S. funds.
- `korea_check`: VEA held 9.2% in South Korea on September 30, 2026, and French's
  developed-markets data exclude it. Scaling that weight back to January gives
  5.6%. Without it VEA would have returned about 9.5% through October, against
  8.7% implied. `relative` includes the developed funds against IDEV, which holds
  no South Korea, because VEA's holding makes it a poor yardstick: AVIV and DFIV are more than two
  standard errors short of VEA and inside two against IDEV.
- `em_check`: AVEM held 20.5% in South Korea and VWO, which follows FTSE, holds
  none. Without it AVEM would have returned about 6.3% through October, against
  13.2% actual and 3.6% for VWO. DFEV and AVES both held about 21% there, but SK
  Hynix and Samsung Electronics were 8.3% of DFEV and neither was in AVES's top
  ten. The estimates scale September 30 weights back to January and assume no
  trading.
- Homemade stacks (`stacked.*.homemade`): stock fund plus one other ETF minus
  Treasury bills (BIL), rebalanced daily, before taxes, trading costs and any
  borrowing spread. Three trend funds are shown because one alone could be picked
  to suit either conclusion.

## Data

| Input | Source | Read |
|---|---|---|
| Factors, momentum, six size and book-to-market portfolios | Kenneth R. French Data Library, 202610 files (`data/`) | Dec 22, 2026 |
| Fund closes and distributions | Yahoo Finance via yfinance | Dec 22, 2026 |
| 14 December distributions Yahoo had not posted | StockAnalysis dividend pages (`MISSING` in the script) | Dec 22, 2026 |
| Country weights and holdings, Sep 30, 2026 | Fund company fact sheets (`VEA_KOREA_SEP30`, `EM_SEP30`) | Dec 22, 2026 |
| Net asset value returns to Nov 30, 2026 | Fund company pages (`ISSUER_YTD_NOV`) | Dec 22, 2026 |

Fund returns are close plus distribution over the previous close. Yahoo's
adjusted close is not used because it misses some distributions. The market-price
returns match the issuers' net asset value returns within 0.3 points for 15 of 16
funds. RSSY differs by 1.1 points because it traded below net asset value at the
end of 2025.

## Limits

- Borderline verdicts depend on rule 2. Crediting the regression constant would
  move VEA from 2.01 to 1.87 standard errors and AVGE from 0.92 to 2.41
  (`z_crediting_constant`).
- French's developed-markets factors stand in for global funds (VT, AVGE, AVGV),
  which also hold emerging markets.
- Nine of the ten U.S. funds, VTI included, came in above implied. The gaps share a
  component of about one point and are not independent.
- Factor returns are before costs.
- The file covers January to October 2026. Full-year grades need the December
  factor data, expected in February 2027.
