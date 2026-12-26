# Emergency fund vs. a large brokerage account

Code and data behind
[Do You Need an Emergency Fund If You Have a Large Brokerage Account?](https://summitward.com/learn/emergency-fund-vs-brokerage-account)

The question: if your pay stops, how large does a taxable stock account have to be before it can
do the job of an emergency fund?

## The test

Every month since July 1926 takes a turn as "today". The job loss comes 0 to 24 months later, and
then pay is zero for a set number of months. One month of spending comes out at the start of each
month, cash first, and the rest earns that month's return. Everything is after inflation and
measured in months of essential spending, net of income that would continue.

## Results

Years of spending needed in stocks today, worst start, before tax:

| Stocks held | 12 months without pay | 24 months without pay |
|---|---|---|
| US since 1926 | 3.3 | 6.0 |
| US since 1946 | 1.8 | 3.4 |
| Developed markets since 1990 | 1.8 | 3.3 |
| Japan since 1990 | 2.2 | 4.5 |

Share of the stock sold to cover 12 months, no cash, 7.5% tax cost on each sale:

| Stock at the start | Typical | Worst since 1946 | Worst since 1926 |
|---|---|---|---|
| 2 years of spending | 49% | over 99% | ran out from 27 of 1,169 starts |
| 5 years | 19% | 40% | 71% |
| 10 years | 10% | 20% | 35% |

The same five years of total wealth with part of it in T-bills, US starts since 1926, 7.5% tax cost:

| Months of it in cash | Worst share of stock sold, 12 months | Money left at the end, worst | Ran out over 24 months |
|---|---|---|---|
| 0 | 71% | 4.7 months of spending | 12 of 1,157 starts |
| 1 | 67% | 5.0 | 12 |
| 3 | 58% | 5.7 | 7 |
| 6 | 38% | 7.4 | 3 |
| 12 | 9% | 13.1 | 0 |

Cash lowers the share of stock sold partly because the cash is spent instead, so read it next to the
money left. The median left is 56 to 57 months in every row.

The rest is in `output/analyze.txt`: smaller accounts before tax, the long-run cost of a reserve,
single industries, 16 countries, how new unemployment lined up with market declines at the time and
up to 18 months later, and how long the money lasts if stocks fall and stay down.

## Files

- `analyze.py` runs everything and writes `output/`. Standard library only. About 15 seconds.
- `jst_check.py` runs the 16-country check on annual data. Needs pandas and a copy of the
  Jordà-Schularick-Taylor Macrohistory Database, Release 6, which is not included here
  (CC BY-NC-SA 4.0). Only its summary, `output/jst.json`, is. That summary, and the `countries`
  section copied into the main JSON, are shared under the same CC BY-NC-SA 4.0 license.
- `fetch_data.py` downloads the inputs in `data/` again.
- `output/emergency-fund-vs-brokerage-account.json` and `output/income-loss-returns.json` are the
  files the web page and its calculator read.

```bash
python3 analyze.py
python3 jst_check.py /path/to/JSTdatasetR6.dta   # optional, run before analyze.py
```

## Limits

- The starting months overlap. 1,169 of them hold only a few separate crashes, and the worst US
  cases start in 1929 to 1931 and in 1973. These are counts of past starts, not odds.
- Spending is flat after inflation, fund fees are zero, and nobody saves more after today.
- Tax is a flat share of each sale.
- The annual 16-country data hides falls that reversed within a year. The same method on US data
  since 1927 gives 2.2 years of spending for 12 months out, where monthly data gives 3.3.
- Three countries need care. Germany's 1924 inflation in the dataset appears to include the 1923
  hyperinflation, so use `since1925` (7.8 years, starting in 1946), not `all` (11.4). Portugal's
  returns for 1975 to 1977 are interpolated, and share trading was suspended from 1974 to 1977.
  Japan has no stock returns for 1946 and 1947, so its worst starts are untested.
- The job-loser comparison rests on six separate crashes since 1967, outside 2020.
- People unemployed under five weeks include those who quit or just started looking. Job losers
  include people at any point in their search and those whose temporary jobs ended.

## Sources

- Kenneth R. French Data Library: US, developed-market, Europe and Japan factors, 12 industry
  portfolios.
- Jordà, Knoll, Kuvshinov, Schularick and Taylor (2019), "The Rate of Return on Everything,
  1870–2015", Quarterly Journal of Economics 134(3). Macrohistory Database, Release 6, downloaded
  October 18, 2026.
- Bureau of Labor Statistics: CUUR0000SA0, LNS13008396, LNS13023621, LNS11000000. October 2025
  consumer prices were never published, so the script uses the geometric mean of September and
  November.
