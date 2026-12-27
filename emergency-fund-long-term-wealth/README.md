# What an emergency fund costs and protects over 20 years

Code and data behind
[What an Emergency Fund Costs and Protects Over 20 Years](https://summitward.com/learn/emergency-fund-long-term-wealth)

The question: what does keeping some months of bills in cash do to wealth over 10, 20 or 30 years,
when layoffs and surprise bills keep arriving and some of them arrive in a bear market?

## The test

A household starts with $300,000 (other sizes are in the output), spends $5,000 a month on
essential bills and saves $1,250 a month while employed. It holds 0, 1, 3, 6 or 12 months of bills
in T-bills and the rest in US stocks. Every cash target faces the same 10,000 simulated 20-year
paths of returns, bills and layoffs.

Two measures:

- **Typical gap**: the median of the path-by-path differences against holding no cash.
- **Poor outcome**: the 5th percentile of ending wealth. The change compares the two 5th
  percentiles, which can be different paths.

## Results

Stocks beat cash by 2.6 points a year (the gap in Schwab's 2026 10-year forecast for large US
stocks):

| Cash target | Median ending wealth | Typical gap | Poor outcome | Change in poor outcome (95% range) |
|---|---|---|---|---|
| None | $823,400 |  | $226,200 |  |
| 1 month | $823,800 | +$700 | $230,400 | +$4,200 (+$3,000 to +$6,500) |
| 3 months | $819,300 | -$4,500 | $237,400 | +$11,200 (+$9,500 to +$13,600) |
| 6 months | $810,600 | -$13,700 | $247,400 | +$21,200 (+$19,300 to +$23,600) |
| 12 months | $791,200 | -$33,800 | $264,900 | +$38,700 (+$36,400 to +$42,700) |

Stocks beat cash by 6.9 points a year, as they have since 1926:

| Cash target | Median ending wealth | Typical gap | Poor outcome | Change in poor outcome (95% range) |
|---|---|---|---|---|
| None | $1,681,000 |  | $439,900 |  |
| 1 month | $1,674,400 | -$6,700 | $444,100 | +$4,200 (+$1,800 to +$5,600) |
| 3 months | $1,648,100 | -$31,500 | $447,100 | +$7,200 (+$2,900 to +$10,300) |
| 6 months | $1,606,600 | -$70,800 | $450,300 | +$10,400 (+$5,500 to +$13,700) |
| 12 months | $1,525,000 | -$152,500 | $455,400 | +$15,500 (+$8,600 to +$22,300) |

One assumption changed at a time:

| Six months of cash vs. none | Typical gap, 2.6 points | Poor outcome, 2.6 points | Typical gap, 6.9 points | Poor outcome, 6.9 points |
|---|---|---|---|---|
| Main results | -$13,700 | +$21,200 (+$19,300 to +$23,600) | -$70,800 | +$10,400 (+$5,500 to +$13,700) |
| No surprise bills and no layoffs | -$22,400 | +$18,500 (+$16,400 to +$20,500) | -$88,600 | +$3,000 (+$200 to +$8,600) |
| Bills as large as Pew's, in 2026 dollars | -$12,000 | +$23,300 (+$19,300 to +$24,600) | -$66,700 | +$10,700 (+$6,100 to +$14,000) |
| Tax on actual gains, including those left at the end | -$11,700 | +$17,900 (+$15,100 to +$20,400) | -$59,000 | +$6,700 (+$3,100 to +$10,200) |
| The same, plus yearly tax on dividends and interest | -$16,900 | +$15,300 (+$13,600 to +$18,100) | -$65,800 | +$1,900 (-$1,200 to +$6,300) |
| History joined in 12-month stretches | -$12,600 | +$20,400 (+$18,500 to +$24,500) | -$69,500 | +$8,100 (+$6,800 to +$14,500) |
| History joined in 60-month stretches | -$13,200 | +$21,200 (+$17,800 to +$23,700) | -$70,400 | +$3,800 (-$1,500 to +$9,200) |
| History joined in 120-month stretches | -$12,800 | +$17,100 (+$15,400 to +$21,000) | -$70,300 | +$7,700 (+$3,000 to +$11,700) |

- **Most of the lower-return benefit comes from owning less stock.** With no bills or layoffs at
  all, six months of cash still raised the poor outcome by $18,500 of the $21,200.
- **Small accounts run out less often.** At $60,000, 5.1% of paths used up cash and stock at
  least once with no cash, and 3.8% with six months (2.6-point case).
- **Real returns since 1926 with simulated emergencies** (965 overlapping 20-year windows, 20 random
  sets of emergencies each): the poor outcome was $700 lower with six months of cash. Five more
  draws of emergencies put it $300 to $2,500 lower.

The rest is in `output/emergency-fund-long-term-wealth.json`: account sizes from $60,000 to $600,000,
10- and 30-year horizons, refilling cash from savings or by selling stock, tax and borrowing rates,
riskier and safer jobs, low savings, stock premiums from 0 to 8 points, and the example path in the
guide's chart.

## Files

- `analyze.py` runs everything and writes `output/`. Needs numpy. About half a minute. The random
  seed is fixed, so it reproduces the committed file exactly (checked with numpy 2.5.1).
- `data/income-loss-returns.json`: monthly US stock and one-month T-bill returns after inflation,
  July 1926 to October 2026. It is the file `../emergency-fund-vs-brokerage-account/analyze.py`
  writes, built from the Kenneth R. French Data Library and BLS consumer prices.

```bash
python3 analyze.py
```

## Limits

- The surprise bills, layoffs and time out of work are assumptions. They are not estimated from
  household data. Pew's survey and BLS layoff rates are in the guide for comparison.
- The 95% ranges cover random error in the simulation only. They say nothing about whether the
  assumptions are right.
- A stretch of joined history can start or stop partway through a crash.
- In the main results, tax is a flat 7.5% of each stock sale and gains left at the end are untaxed.
  The rows on actual gains charge 15% of the gain before inflation, with prices rising 3% a year (the
  CPI-U average since July 1926), and start with half of the stock as gain. In the yearly-tax row,
  reinvested dividends join the cost basis so they aren't taxed twice.
- Debt grows at 15% a year above inflation with no limit and no bankruptcy, so averages of the worst
  paths depend on that rate for small accounts.
- No unemployment insurance, severance or fund fees.
- US returns only.

## Sources

- Kenneth R. French Data Library: US total-market and one-month T-bill returns.
- Bureau of Labor Statistics: CUUR0000SA0.
- Politis and Romano (1994), "The Stationary Bootstrap", Journal of the American Statistical
  Association 89(428).
- Schwab (January 2, 2026), 2026 Long-Term Capital Market Expectations.
- Pew Charitable Trusts (October 2015), The Role of Emergency Savings in Family Financial Security.
