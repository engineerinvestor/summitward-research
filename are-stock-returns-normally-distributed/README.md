# are-stock-returns-normally-distributed

Supports https://summitward.com/learn/are-stock-returns-normally-distributed.

`analyze.py` measures fat tails and volatility clustering in daily U.S. stock
returns from July 1926 to May 2026, with a check on developed markets outside
the U.S. from July 1990. It writes `output/results.json` (every figure the
guide quotes) and `output/return-tails.json` (the series behind the guide's
chart, copied to `web/src/data/return-tails.json` in the site repo).

```bash
pip install numpy scipy
python3 analyze.py
```

## Data

- `data/us_market_daily.json`: Kenneth French's daily Fama/French 3 Factors
  file, market excess return plus the risk-free rate (the value-weighted CRSP
  U.S. market), 26,253 trading days from 1926-07-01 to 2026-05-29.
- `data/Developed_ex_US_3_Factors_Daily.csv`: the Developed ex US 3 Factors
  daily file from the same library, in U.S. dollars, 1990-07-02 to 2026-10-30
  (9,480 days).

Two traps in French's daily file: the risk-free rate is published in whole
basis points, and the file includes 1,158 Saturday sessions through
1952-05-24. Neither moves the tail statistics here by a visible amount; the
script reports the main moments from June 1952 as a check.

## Method

Daily log returns, measured in standard deviations from the full-sample mean.
Tail counts compare the observed number of days beyond 3, 4, 5 and 6 standard
deviations with the number a normal distribution with the same mean and
standard deviation would produce.

- Clustering: days beyond 4 standard deviations by calendar year and by
  episode (1929-34, 1937-40, 1987, 2008-09, 2020); autocorrelation of returns
  and of absolute returns at 1, 5, 20 and 60 days.
- Volatility scaling: each day divided by an exponentially weighted volatility
  built from earlier days only (RiskMetrics decay factor 0.94, seeded with the
  variance of the first 60 days, first 252 days dropped as burn-in).
- Fits: Student t by maximum likelihood (location, scale, degrees of freedom)
  and a two-component normal mixture by EM. Each model's implied number of
  down days beyond k standard deviations is its probability times 26,253.
- Hill estimator of the lower-tail exponent using the worst 0.25%, 0.5%, 1%,
  2% and 5% of days.
- October 19, 1987 measured against the full-sample standard deviation, the
  standard deviation of the previous 252 days and the volatility forecast.

## Output the guide quotes

U.S. market, 1926-07-01 to 2026-05-29, 26,253 days:

| | Value |
| --- | --- |
| Excess kurtosis / skew | 17.0 / -0.46 |
| Days beyond 3, 4, 5, 6 SD (either direction) | 463, 192, 104, 59 |
| Normal expectation | 70.9, 1.66, 0.015, 0.00005 |
| Down days beyond 4, 5, 6 SD | 110, 56, 33 |
| Excess kurtosis from June 1952 | 19.1 |
| Monthly excess kurtosis (1,199 months) | 6.5 |
| Calendar-year excess kurtosis / skew, 1927-2025 | 1.25 / -1.05 |
| Student t degrees of freedom (MLE) | 2.48 |
| Mixture weights / daily SDs | 0.82, 0.18 / 0.62%, 2.16% |
| Implied down days beyond 4, 5, 6 SD: mixture | 136, 39, 9 |
| Implied down days beyond 4, 5, 6 SD: Student t | 122, 71, 46 |
| Hill tail exponent (worst 0.25%, 1%, 5% of days) | 3.59, 2.95, 2.36 |
| Autocorrelation, returns, lag 1 | 0.047 |
| Autocorrelation, absolute returns, lags 1 / 20 / 60 | 0.30 / 0.22 / 0.14 |
| Days beyond 4 SD: years with any / share in five episodes / 1941-86 | 33 of 101 / 80.7% / 10 |

After volatility scaling: excess kurtosis 5.9; 76 days beyond 4 standard
deviations of the scaled series (1.6 expected under a normal).

| Day | Return | Forecast daily vol | Log return / forecast |
| --- | --- | --- | --- |
| 1929-10-29 | -11.5% | 3.60% | -3.4 |
| 2008-10-15 | -8.8% | 4.26% | -2.2 |
| 2020-03-16 | -12.0% | 4.39% | -2.9 |
| 1955-09-26 | -6.5% | 0.41% | -16.4 |
| 1987-10-19 | -17.4% | 1.70% | -11.2 |
| 1989-10-13 | -5.5% | 0.51% | -11.2 |

October 19, 1987: simple return -17.41%; -17.8 full-sample standard
deviations; -20.7 against the previous 252 days (one-sided normal probability
1.7e-95).

Developed ex-U.S., 1990-07-02 to 2026-10-30: excess kurtosis 7.3; 52 days
beyond 4 standard deviations against 0.60 expected. U.S. over 1990-07-02 to
2026-05-29: 10.2 and 55.

Worked example in the guide (`theory` in results.json): a market with 95% of
days at 1% volatility and 5% at 4% has a 1.32% standard deviation; a one-day
loss of 5% or more has probability 0.53% under the mixture and 0.0079% under
a single normal with the same standard deviation (67 times).
