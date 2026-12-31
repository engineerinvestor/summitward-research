# Did Morningstar break momentum investing?

Code and results behind <https://summitward.com/learn/is-momentum-investing-dead>.

Ben-David, Li, Rossi and Song (2024) link the decline of US stock momentum to Morningstar's
June 2002 change to its star rating. Their US sample starts in 1987 and tests one break date.
`analyze.py` adds two tests: what momentum earned before star ratings existed, and whether the
data point to June 2002 when the break date is treated as unknown. It also compares momentum
outside the US and the other US factors over the same dates.

```bash
pip install numpy
python3 analyze.py            # about 10 seconds; writes output/results.json and output/site.json
python3 analyze.py --refresh  # downloads the Ken French files again first
```

`--refresh` doesn't update `data/z1_fund_share.csv`. Download that from FRED by hand.
`site.json` is the subset that the guide's tables, charts and tests read.

## Results

US momentum factor (Mom), average percent a month, gross, Newey-West standard errors with 6 lags:

| Period | Star rating | Average | t | 95% interval |
|---|---|---|---|---|
| 1927-01 to 1984-12 | none | 0.72 | 4.20 | 0.38 to 1.05 |
| 1985-01 to 2002-06 | original | 1.03 | 3.88 | 0.51 to 1.55 |
| 2002-07 to 2026-10 | rated within categories | 0.06 | 0.20 | -0.49 to 0.61 |

Market-adjusted averages (t), the intercept from a regression on Mkt-RF. Momentum's slope was -0.56
in 1927-39, -0.01 in 1940-84 and -0.37 since July 2002, so the result depends on how often the slope
may change:

| Slope changes | 1927 to 1984 | 1985 to 2002-06 | Since 2002-07 | Since minus 1927-84 |
|---|---|---|---|---|
| 1940 and July 2002 | 0.80 (5.3) | 1.04 (3.8) | 0.36 (1.7) | -0.43 (-1.7) |
| every decade | 0.72 (4.8) | 0.85 (2.9) | 0.26 (1.1) | -0.46 (-1.6) |
| every five years | 0.68 (4.3) | 0.84 (2.9) | 0.24 (0.9) | -0.44 (-1.5) |

From 1985 to 1997 momentum averaged 0.81, against 0.80 from 1940 to 1984. From 1998 to June 2002 it
averaged 1.67, so the higher average of the ratings era depends on the years around the technology bubble.

Momentum before (1990-11 to 2002-06) and since (2002-07 to 2026-10) the change:

| Market | Before | Since | t, since |
|---|---|---|---|
| United States | 1.07 | 0.06 | 0.20 |
| Developed outside the US | 0.79 | 0.59 | 2.80 |
| Europe | 1.12 | 0.72 | 3.14 |
| Asia Pacific without Japan | 0.78 | 0.88 | 3.61 |
| Japan | 0.08 | 0.06 | 0.28 |
| Emerging markets | 0.91 | 0.85 | 4.26 |

- After June 2002 US momentum lost 0.82 a month relative to other developed markets (t -2.2). Adjusting
  each region for its own market gives -0.75 (t -2.0), -0.58 (-1.5) and -0.60 (-1.6) for the three
  slope versions above.
- The five sharpest splits in the US record since July 1963 are July to November 2002, led by October
  (t -2.85). The p-value for a break at an unknown date is 0.058 with 12-month blocks, 0.083 with
  1-month and 0.020 with 24-month. In simulated records with a break of the
  observed size at July 2002, the sharpest drop lands within 12 months of that date 28% of the time.
  With the break at January 2001 it's 15%, and with no break 4%.

US stocks sorted by past-year return, compound percent a year. The last column compounds the monthly
gap between the top and bottom tenths. The Wall Street Journal chart (December 3, 2023) appears to do
the same: it shows 17.5% and -3.8%.

| Period | Top tenth | Market | Bottom tenth | Compounded gap |
|---|---|---|---|---|
| 1927-01 to 1939-12 | 9.3 | 3.3 | -14.6 | -4.6 |
| 1940-01 to 2002-06 | 19.9 | 11.5 | -0.6 | 17.6 |
| 2002-07 to 2023-10 | 10.0 | 9.4 | 4.7 | -3.9 |
| 2002-07 to 2026-10 | 12.9 | 11.0 | 6.5 | -2.5 |

Past winners out-earned past losers in every row, though the leads since 2002 could be chance. Since July 2002 the gap's volatility is 30.5% a year,
and compounding a gap that volatile turns a small positive monthly average into a loss.

## Data

| Source | Read | Used for |
|---|---|---|
| Kenneth R. French Data Library, October 2026 files | December 30, 2026 | All factor and portfolio returns |
| Federal Reserve Z.1 via FRED, `BOGZ1LM653064100A` and `BOGZ1LM893064105A` | December 30, 2026 | Mutual funds' share of US corporate equities |
| [`engineer-investor-factor-model`](../engineer-investor-factor-model), `output/momentum_sleeve.txt` | v0 | MTUM's momentum loading and shortfall with their ranges, and the fee difference |

## Method and limits

- Changes between two periods add the squared standard errors. US-minus-foreign changes use the
  monthly difference between the two series.
- The unknown-date test resamples the record in 12-month circular blocks 20,000 times and compares
  the largest |t| over all splits between 15% and 85% of the sample.
- Star ratings debuted in 1985. The date marks when they became possible, and their effect on fund
  flows may have taken longer to build.
- Returns leave out trading costs, taxes and short-sale fees. They describe past windows.
- The paper's own estimates use factor sets that this folder doesn't include.
- The simulated breaks add a drop of the observed size to noise resampled in 12-month blocks, 6,000
  times.
