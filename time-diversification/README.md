# time-diversification

Supports https://summitward.com/learn/time-diversification.

`analyze.py` prints every number the guide attributes to our calculation:

1. Samuelson's 1963 coin bet: one flip, 100 flips, and 100 flips at 1/100 the
   size (exact binomial probabilities).
2. US stocks after inflation, 1928-2025, over every calendar-year window from 1
   to 30 years: the worst, median and best result, as a compound return per year
   and as the ending value of $1.
3. A firm, inflation-adjusted $100,000 bill due in 5, 10, 20 or 30 years. The
   cost to match it comes from Treasury's par real yield curve for December 11,
   2026, turned into zero-coupon prices with an annual-pay bootstrap (par yields
   interpolated linearly, held flat below five years). The chance that the same
   money in stocks falls short uses independent lognormal returns, alongside how
   often US stocks would have missed the same bill in every window since 1928.
   Four checks follow: the cost on the day in 2021 when the 30-year TIPS yield
   was lowest, the result when savings cover only half the matched cost, the
   share of 30-year outcomes in Anarkulova, Cederburg and O'Doherty's 38-country
   bootstrap that fall short of the bill (interpolated from the percentiles in
   their Table III, so approximate), and the 30-year miss rate if stock returns
   partly reverse, using the 30-year variance ratios in Internet Appendix Table
   C.I of the same authors' "Beyond the Status Quo" (August 27, 2026 version).
4. The stock share by horizon under Samuelson's 1989 reserve rule, with one dated
   bill (his Eq. 21) or a bill every year (his Eqs. 24-28).
5. The best constant stock share when the expected return is itself uncertain:
   a closed form, checked against a seeded simulation. The no-bill share is also
   solved with yearly instead of continuous rebalancing.
6. Four measures of stock risk by horizon, with the insurance cost checked
   against Table 3 of Bodie (2020).

Base case: stocks return 5% a year after inflation with 18% volatility, the safe
asset yields the 30-year zero rate from step 3, and relative risk aversion is 2.
These are assumptions, and the guide shows how the results move when the stock
return changes. The model leaves out wages, Social Security, taxes, fees and any
chance to reduce a bill.

## Data

- `data/damodaran_returns.json`: annual real returns of the S&P 500 and T-bills,
  1928-2025, from Aswath Damodaran, NYU Stern (`histretSP.xls`).
- `data/treasury_par_real_2026-12.csv`: U.S. Treasury Daily Par Real Yield Curve
  Rates, read December 11, 2026.
- `data/treasury_par_real_2021.csv`: the same series for calendar year 2021.

## Run

```bash
python3 analyze.py
```

Standard library only. It writes `output/time-diversification.json`, which is
identical to `web/src/data/time-diversification.json` in the site repo.

## Output

```
1. Coin bets
     1 bets of +200/-100: expected 50, sd 150, P(net loss) 50.0000%, worst -100
    10 bets of +200/-100: expected 500, sd 474, P(net loss) 17.1875%, worst -1,000
   100 bets of +200/-100: expected 5,000, sd 1,500, P(net loss) 0.0437%, worst -10,000
   100 bets of +2/-1: expected 50, sd 15, P(net loss) 0.0437%, worst -100

   compound real return 1928-2025: 6.78% a year
2. S&P 500, real, 1928-2025, calendar-year windows
    1y (98 windows): annualized -38.1% (1931) to +53.7% (1954); $1 becomes 0.62 / 1.11 / 1.54, best/worst 2.5x; lost purchasing power 32%; behind T-bills 33%
    5y (94 windows): annualized -10.3% (1937) to +25.3% (1995); $1 becomes 0.58 / 1.50 / 3.09, best/worst 5.3x; lost purchasing power 23%; behind T-bills 22%
   10y (89 windows): annualized -3.8% (1999) to +17.9% (1949); $1 becomes 0.68 / 1.91 / 5.21, best/worst 7.7x; lost purchasing power 12%; behind T-bills 15%
   20y (79 windows): annualized +0.6% (1929) to +13.2% (1980); $1 becomes 1.13 / 3.88 / 11.85, best/worst 10.5x; lost purchasing power 0%; behind T-bills 0%
   30y (69 windows): annualized +4.3% (1965) to +10.1% (1932); $1 becomes 3.53 / 8.18 / 17.94, best/worst 5.1x; lost purchasing power 0%; behind T-bills 0%

3. Firm real bill of $100,000, Treasury par real curve 12/11/2026 {5: 0.0264, 7: 0.0271, 10: 0.0279, 20: 0.030299999999999997, 30: 0.0317}
   stocks 4.0% real,  5y: zero 2.64%, match $87,784; same money in stocks misses 43.5%, median 1.07x the bill, average gap when missed 24%; stocks for a 5% miss $159,351, 1% $209,642
   stocks 4.0% real, 10y: zero 2.80%, match $75,852; same money in stocks misses 41.9%, median 1.12x the bill, average gap when missed 31%; stocks for a 5% miss $172,299, 1% $253,952
   stocks 4.0% real, 20y: zero 3.09%, match $54,438; same money in stocks misses 41.3%, median 1.19x the bill, average gap when missed 39%; stocks for a 5% miss $171,544, 1% $296,910
   stocks 4.0% real, 30y: zero 3.27%, match $38,035; same money in stocks misses 41.6%, median 1.23x the bill, average gap when missed 44%; stocks for a 5% miss $156,055, 1% $305,545
   stocks 5.0% real,  5y: zero 2.64%, match $87,784; same money in stocks misses 38.9%, median 1.12x the bill, average gap when missed 23%; stocks for a 5% miss $151,906, 1% $199,848
   stocks 5.0% real, 10y: zero 2.80%, match $75,852; same money in stocks misses 35.5%, median 1.24x the bill, average gap when missed 29%; stocks for a 5% miss $156,575, 1% $230,776
   stocks 5.0% real, 20y: zero 3.09%, match $54,438; same money in stocks misses 32.4%, median 1.44x the bill, average gap when missed 36%; stocks for a 5% miss $141,663, 1% $245,192
   stocks 5.0% real, 30y: zero 3.27%, match $38,035; same money in stocks misses 30.7%, median 1.64x the bill, average gap when missed 41%; stocks for a 5% miss $117,112, 1% $229,296
   stocks 7.0% real,  5y: zero 2.64%, match $87,784; same money in stocks misses 30.3%, median 1.23x the bill, average gap when missed 21%; stocks for a 5% miss $138,230, 1% $181,856
   stocks 7.0% real, 10y: zero 2.80%, match $75,852; same money in stocks misses 24.1%, median 1.49x the bill, average gap when missed 26%; stocks for a 5% miss $129,652, 1% $191,094
   stocks 7.0% real, 20y: zero 3.09%, match $54,438; same money in stocks misses 17.7%, median 2.11x the bill, average gap when missed 31%; stocks for a 5% miss $97,133, 1% $168,119
   stocks 7.0% real, 30y: zero 3.27%, match $38,035; same money in stocks misses 14.0%, median 2.90x the bill, average gap when missed 35%; stocks for a 5% miss $66,491, 1% $130,185
   US history: 5-year bill missed in 26 of 94 windows (growth needed 1.14x)
   US history: 10-year bill missed in 21 of 89 windows (growth needed 1.32x)
   US history: 20-year bill missed in 13 of 79 windows (growth needed 1.84x)
   US history: 30-year bill missed in 0 of 69 windows (growth needed 2.63x)
   2021: 30-year TIPS par yield below zero on 193 of 251 days; lowest -0.59% on 12/03/2021, when the 30-year bill cost $120,155 to match
   half-funded 1-year bill ($48,714 saved): matching pays 50%; all stocks pay it in full 0.0%, pay less than half 45.0%
   half-funded 2-year bill ($47,461 saved): matching pays 50%; all stocks pay it in full 0.5%, pay less than half 42.9%
   half-funded 5-year bill ($43,892 saved): matching pays 50%; all stocks pay it in full 7.5%, pay less than half 38.9%
   half-funded 10-year bill ($37,926 saved): matching pays 50%; all stocks pay it in full 19.9%, pay less than half 35.5%
   half-funded 20-year bill ($27,219 saved): matching pays 50%; all stocks pay it in full 34.3%, pay less than half 32.4%
   half-funded 30-year bill ($19,017 saved): matching pays 50%; all stocks pay it in full 42.1%, pay less than half 30.7%
   38-country bootstrap, domestic stocks: 36% of 30-year outcomes below the 2.63x the bill needs (interpolated from published percentiles)
   38-country bootstrap, international stocks: 25% of 30-year outcomes below the 2.63x the bill needs (interpolated from published percentiles)
   30-year variance ratio 0.79 (simulated): all stocks miss the 30-year bill 28.5%
   30-year variance ratio 0.47 (history): all stocks miss the 30-year bill 23.1%

4. Stock share of the whole portfolio; 50.6% with no bills (risk aversion 2, stocks 5% real, safe 3.27%); one bill = 40% of the portfolio, or 4% every year
    1y: one bill 31% (reserve 39%); yearly 49% (reserve 4%)
    5y: one bill 33% (reserve 34%); yearly 41% (reserve 18%)
   10y: one bill 36% (reserve 29%); yearly 34% (reserve 34%)
   20y: one bill 40% (reserve 21%); yearly 21% (reserve 58%)
   30y: one bill 43% (reserve 15%); yearly 12% (reserve 76%)
   40y: one bill 45% (reserve 11%); yearly 6% (reserve 88%)

5. Best constant share, premium 1.66% log over the 30-year TIPS zero, risk aversion 2
   doubt 0%,  1y: 50.6%, simulated 50.6%
   doubt 0%, 10y: 50.6%
   doubt 0%, 20y: 50.6%
   doubt 0%, 30y: 50.6%, simulated 50.6%
   doubt 1%,  1y: 50.5%, simulated 50.5%
   doubt 1%, 10y: 49.8%
   doubt 1%, 20y: 49.1%
   doubt 1%, 30y: 48.3%, simulated 48.4%
   doubt 2%,  1y: 50.3%, simulated 50.3%
   doubt 2%, 10y: 47.6%
   doubt 2%, 20y: 45.0%
   doubt 2%, 30y: 42.7%, simulated 42.7%
   no doubt, rebalanced once a year instead of continuously: 50.6%

6. Base case by horizon, all stocks against the matched safe asset
    1y: behind 46.3%, spread of annual average 18.0%, wealth 0.76/1.02/1.37x, insurance 7.2%
    5y: behind 41.8%, spread of annual average 8.0%, wealth 0.56/1.09/2.11x, insurance 15.9%
   10y: behind 38.6%, spread of annual average 5.7%, wealth 0.46/1.18/3.01x, insurance 22.4%
   20y: behind 34.0%, spread of annual average 4.0%, wealth 0.37/1.39/5.24x, insurance 31.3%
   30y: behind 30.7%, spread of annual average 3.3%, wealth 0.32/1.64/8.32x, insurance 37.8%
   40y: behind 28.0%, spread of annual average 2.8%, wealth 0.30/1.94/12.62x, insurance 43.1%
   check: insurance at 20% volatility, 30y 41.61% (Bodie 2020, Table 3: 41.61%)

Saved output/time-diversification.json
```
