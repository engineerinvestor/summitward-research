# Did Morningstar break momentum investing?

Code and results behind <https://summitward.com/learn/is-momentum-investing-dead>.

Ben-David, Li, Rossi and Song (2024) link the decline of US stock momentum to Morningstar's
June 2002 change to its star rating. Their US sample starts in 1987 and tests one break date.
`analyze.py` adds two tests: what momentum earned before star ratings existed, and whether the
data point to June 2002 when the break date is treated as unknown. It also compares momentum
outside the US and the other US factors over the same dates.

```bash
pip install numpy
python3 analyze.py            # about 5 seconds; writes output/results.json and output/site.json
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

Momentum before (1990-11 to 2002-06) and since (2002-07 to 2026-10) the change:

| Market | Before | Since | t, since |
|---|---|---|---|
| United States | 1.07 | 0.06 | 0.20 |
| Developed outside the US | 0.79 | 0.59 | 2.80 |
| Europe | 1.12 | 0.72 | 3.14 |
| Asia Pacific without Japan | 0.78 | 0.88 | 3.61 |
| Japan | 0.08 | 0.06 | 0.28 |
| Emerging markets | 0.91 | 0.85 | 4.26 |

- The sharpest split in the US record since July 1963 is October 2002 (t -2.85). Of 116 possible
  splits between December 1999 and July 2009, 102 have a t of -2 or lower. The p-value for a
  break at an unknown date is 0.058 with 12-month blocks, 0.083 with 1-month and 0.020 with 24-month.
- Top minus bottom momentum decile, compounded: 17.6% a year for 1940 to June 2002 and -3.9% for
  July 2002 to October 2023. The chart in the Wall Street Journal (December 3, 2023) shows 17.5%
  and -3.8%.

## Data

| Source | Read | Used for |
|---|---|---|
| Kenneth R. French Data Library, October 2026 files | December 30, 2026 | All factor and portfolio returns |
| Federal Reserve Z.1 via FRED, `BOGZ1LM653064100A` and `BOGZ1LM893064105A` | December 30, 2026 | Mutual funds' share of US corporate equities |
| [`engineer-investor-factor-model`](../engineer-investor-factor-model), `output/momentum_sleeve.txt` | v0 | MTUM's momentum loading, its shortfall and the fee difference |

## Method and limits

- Changes between two periods add the squared standard errors. US-minus-foreign changes use the
  monthly difference between the two series.
- The unknown-date test resamples the record in 12-month circular blocks 20,000 times and compares
  the largest |t| over all splits between 15% and 85% of the sample.
- Star ratings debuted in 1985. The date marks when they became possible, and their effect on fund
  flows may have taken longer to build.
- Returns leave out trading costs, taxes and short-sale fees. They describe past windows.
- The paper's own estimates use factor sets that this folder doesn't include.
