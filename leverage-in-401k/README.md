# leverage-in-401k

Supports https://summitward.com/learn/leverage-in-401k.

`analyze.py` (standard library only) computes, from figures typed in from
annual reports and issuer pages:

1. Each December distribution of RSSB, RSST and RSSY as a share of the net
   asset value at the start of that fiscal year, split into non-qualified
   ordinary income, qualified dividends and long-term capital gain from the
   funds' tax notes and qualified-dividend designations, plus the issuer's
   estimated December 2026 distributions (counted as non-qualified ordinary
   income, the most they could cost).
2. The federal tax a taxable holder would have paid on each distribution at
   24% / 15% and at 40.8% / 23.8% (top bracket plus the 3.8% net investment
   income tax), with NTSX and VT as one-year comparisons.
3. The calculator presets: average payout and dollar-weighted character over
   each fund's full years, rounded to the precision the calculator stores.
4. A modeled case: $40,000 in a stacked fund and $40,000 in VT, both earning
   7% a year before tax for 20 years, with one in a Roth 401(k) and the other
   in a taxable account. Distributions are taxed yearly and reinvested; the
   remaining gain is taxed at the long-term rate at the end, or never (step-up
   at death or a gift).
5. The same case when the stacked fund earns more or less than VT. Extra
   return from futures is paid out each year, so a positive gap is added to
   the payout: 60% long-term and 40% ordinary for RSSB and NTSX (Section
   1256), all ordinary for RSST and RSSY (offshore subsidiary income; the high
   end). A negative gap leaves the payout unchanged, since losses stay inside
   the fund.

6. The same case at the gap in the issuer's own backtest: a 100/100 of
   global stocks and a 2/5/10/30-year Treasury futures ladder returned 10.4%
   a year against 8.8% for global stocks (December 2002 to December 2024,
   gross of fees), 1.6 points, or 1.27 points net of RSSB's 0.39% expense
   ratio and VT's 0.06%.

`curve.py` (standard library only) measures how steep the Treasury curve was
over that backtest (Fed H.15 monthly 10-year and 3-month constant-maturity
yields via DBnomics) and on a given day (Treasury's daily par yield curve).
Output: `curve.json`.

`returns.py` (numpy, pandas, yfinance) measures the realized gaps from
dividend-adjusted market prices, January 2024 through November 2026: RSSB,
RSST and VT, and costless daily-rebalanced replicas of RSSB (VT plus IEF or
BND, minus BIL), with tracking error and the standard error of the average
yearly gap. Output: `returns.json`.

```bash
python3 analyze.py
python3 curve.py
pip install numpy pandas yfinance && python3 returns.py
```

## Method choices

- **Start-of-year denominator.** The simulation applies the payout rate to
  the balance at the start of each year, so each payout is divided by the NAV
  at the start of its fiscal year (Financial Highlights, "beginning of
  period"). An earlier version divided by the NAV after the payout year, which
  understated every fund's payout by about that year's return.
- **Full years only.** Each fund's partial first year is shown but left out of
  the averages (RSSB launched December 4, 2023 and paid its first
  distribution weeks later).
- **No foreign tax credit.** VT's FY2025 tax information designates no
  foreign taxes paid, and RSSB's FY2026 tax information has no foreign tax
  designation, so neither passes a credit through to shareholders.

## Sources

- Return Stacked ETFs annual reports (Tidal Trust II, Form N-CSR), fiscal
  years ended January 31:
  [2024](https://www.sec.gov/Archives/edgar/data/1924868/000199937124004564/rs-ncsr_013124.htm),
  [2025](https://www.sec.gov/Archives/edgar/data/1924868/000199937125004015/return-ncsr_013125.htm),
  [2026](https://www.sec.gov/Archives/edgar/data/1924868/000199937126008023/returnstacker-ncsr_013126.htm)
- Estimated 2026 distributions as of October 31, 2026:
  https://www.returnstackedetfs.com/distribution-schedules/ (read December 3, 2026)
- NTSX: [WisdomTree Trust annual report, fiscal year ended June 30, 2026](https://www.sec.gov/Archives/edgar/data/1350487/000121465926011412/wtt827261ncsr.htm)
- VT: [Vanguard International Equity Index Funds annual report, fiscal year ended October 31, 2025](https://www.sec.gov/Archives/edgar/data/857489/000110465925125085/tm2530396d11_ncsr.htm);
  qualified share from [Vanguard's 2025 qualified dividend income figures](https://advisors.vanguard.com/tax-center/qualified-dividend-income) (74.78%)
- Prices: Yahoo Finance via yfinance (dividend-adjusted closes)
- Issuer backtest: [RSSB presentation, January 2025](https://www.returnstackedetfs.com/rssb/presentation/), "Potential Benefits of Diversification" (read December 3, 2026)
- VT expense ratio 0.06% as of February 27, 2026: [Vanguard VT profile](https://investor.vanguard.com/investment-products/etfs/profile/vt)
- Yields: Federal Reserve H.15 via [DBnomics](https://db.nomics.world/FED/H15); [Treasury daily par yield curve rates](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve)

## Figures the guide quotes

Average yearly tax cost as a share of the position, full years including the
2026 estimate:

| Fund | 24% / 15% | 40.8% / 23.8% |
|---|---|---|
| RSSB | 0.37% | 0.61% |
| RSST | 0.58% | 0.98% (2.59% on the 2026 estimate alone) |
| RSSY | 0.21% | 0.34% |
| NTSX (FY Jun 2026) | 0.21% | 0.34% |
| VT (FY Oct 2025) | 0.34% | 0.56% |

Modeled case, stacked fund in the Roth 401(k) and VT in taxable, against the
reverse (positive means that arrangement wins), equal returns, selling at the
end:

| Stacked fund | 24% / 15% | 40.8% / 23.8% |
|---|---|---|
| RSSB | +$643 | +$1,126 (2.2 bp a year on the combined $80,000) |
| RSST | +$4,696 | +$7,811 (15.3 bp) |
| RSSY | -$1,365 | -$1,859 |
| NTSX | -$1,782 | -$2,730 |

RSSB when its return differs from VT's, 24% bracket: -1 point a year -$4,382;
-0.5 point -$1,983; +0.5 point +$4,872; +1 point +$9,670.

RSSB at the issuer backtest's net gap (+1.27 points a year): +$12,519 at the
24% bracket, +$19,391 at the top rate (gross 1.6 points: +$16,266 / +$25,105).

Over that backtest the 10-year yield averaged 4.03% in December 2002 and
4.39% in December 2024; 3-month bills averaged 1.60% and were under 0.25% in
108 of 264 months; the 10-year beat 3-month bills by 1.42 points on average.
On December 3, 2026: 10-year 5.08%, 3-month 4.34%, a 0.74-point slope.

Realized, January 2024 through November 2026: RSSB 12.9% a year, VT 15.9%,
the VT + IEF - BIL replica 13.1% (RSSB trailed it by 0.2 point a year); the
standard error of RSSB's average yearly gap to VT is 2.9 points.

Records run two or three full years per fund, and capital-loss carryforwards
inside the funds have held down some distributions. Re-run after the final
2026 distributions (mid-December 2026) and their tax character (early 2027).
