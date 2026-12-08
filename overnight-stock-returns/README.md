# overnight-stock-returns

Supports https://summitward.com/learn/overnight-stock-returns.

`analyze.py` splits each trading day of SPY, QQQ and IWM into an overnight leg
(prior close to open, with any dividend going ex that day added to the open)
and a trading-hours leg (open to close), using log returns so the two legs add
to buy-and-hold. It prints growth of $1 for each leg by decade, the mean daily
gap (overnight minus trading hours) with iid and Newey-West (10 lags) t-stats,
annualized volatility and the overnight leg's share of daily variance, the
price-only version, a check against the Bespoke figures the New York Times
published in 2018, data-quality flags, weekend nights, the overnight-only
strategy against buy-and-hold before and after a per-round-trip cost, the same
strategy against a mix of SPY and T-bills with matching volatility (with Sharpe
ratios, drawdowns and the break-even cost), a test of whether the 1990s gap
differs from the later one, a 95% confidence interval for the 2001-2026 gap,
rolling 10-year windows, the dividend-reinvestment convention, a power
calculation, and the NightShares fund window. It writes `overnight-returns.json`,
the per-month sums the guide's explorer reads (identical to the file in the
site repo).

Data: Yahoo Finance daily bars (`query2.finance.yahoo.com/v8/finance/chart`,
unadjusted open and close, which Yahoo split-adjusts; dividend events), from
each fund's first session through 2026-12-04, the last session before U.S.
exchanges began overnight trading on 2026-12-06. Not committed; downloaded into
`.cache/` on first run (`--refresh` re-downloads). Yahoo's daily open is a
single reported price and may differ from the official opening auction; 237
SPY days where the open equals the prior close or the same day's close are
flagged, and the script reports the gap with them dropped. T-bill returns are
the monthly risk-free rate from Kenneth French's data library
(`F-F_Research_Data_Factors_CSV.zip`), spread evenly over each month's trading
days; months not yet in the file reuse the latest value.

Needs numpy and pandas.

```bash
python3 analyze.py
```

Output quoted in the guide (run 2026-12-08; full printout in `output.txt`):

```
== SPY total return (dividends in the overnight leg)  (1993-02-01 to 2026-12-04)
window      days   ON $1  DAY $1  B&H $1  ONshr  gap bp  t iid   t NW  volON volDAY  varON
1993-2026   8520   26.04    1.16   30.24    96%    3.65   2.89   3.12  10.7%  15.2%    33%
1993-1999   1748    3.96    0.96    3.82   103%    8.10   3.22   3.56   7.9%  14.0%    26%
2000-2009   2515    1.53    0.59    0.90   nan%    3.80   1.36   1.48  11.7%  19.0%    27%
2010-2019   2516    2.28    1.55    3.53    65%    1.54   0.86   0.91   8.9%  11.4%    37%
2020-2026   1741    1.88    1.32    2.49    69%    2.03   0.68   0.73  13.4%  14.8%    44%
2000-2026   6772    6.57    1.21    7.92    91%    2.50   1.72   1.86  11.3%  15.5%    34%
2001-2026   6520    5.19    1.69    8.78    76%    1.72   1.17   1.28  11.3%  15.2%    35%
1996-2025   7550   17.25    1.08   18.65    97%    3.67   2.63   2.87  11.1%  15.8%    33%
```
