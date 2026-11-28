# are-junk-bonds-worth-it

Supports https://summitward.com/learn/are-junk-bonds-worth-it.

Tests what high-yield ("junk") bonds have added to a portfolio of stocks and
Treasuries, using the returns of investable funds rather than licensed index
data, and works out the expected carry of two high-yield ETFs from their
yields, their rating mix and Moody's historical default and recovery rates.

`fetch_data.py` downloads month-end dividend-adjusted prices from Yahoo
Finance (via yfinance) for Vanguard's long-lived investor-class mutual funds
(VTSMX, VGTSX, VWEHX, VFITX, VFICX, VBMFX, VFIIX, VUSTX) and several ETFs
(HYG, JNK, IEF, LQD, VTI, VXUS, VT), and Ken French's one-month T-bill rate.
Data are frozen at October 2026 (`END_MONTH`); the analysis window ends in
September 2026, the last month of French's series.

`analyze.py` prints and saves (`output/output.txt`, `output/results.json`):

- **A.** Each sleeve from January 1997 to September 2026: annualized return,
  volatility, Sharpe ratio, worst month, maximum drawdown, and calendar 2008,
  February-March 2020 and 2022. Global stocks are 60% VTSMX + 40% VGTSX,
  rebalanced monthly. High yield is VWEHX (Vanguard High-Yield Corporate,
  actively managed, net of its expenses, with a higher-quality tilt than the
  broad junk market).
- **B.** Monthly excess returns of VWEHX, VFICX and VFIIX regressed on global
  stocks and intermediate Treasuries (OLS, Newey-West standard errors).
- **C.** Portfolios rebalanced each January: 60/40 stocks/Treasuries;
  60/20/20 with high yield replacing Treasuries; 40/40/20 with high yield
  replacing stocks; 60/40 with total bond; and the stock/Treasury mixes with
  the same volatility as 40/40/20 and as 60/20/20. Also the share of rolling 10-year windows
  in which 60/20/20 beat 60/40.
- **E.** Calendar years in which global stocks lost money, with Treasury, high
  yield and investment-grade corporate returns.
- **F.** Expected carry on November 25, 2026 for HYG and USHY: SEC yield minus
  expected default loss (default rate implied by each fund's Moody's rating
  mix at Moody's 1970-2008 one-year default rates, times one minus Moody's
  1982-2008 average senior unsecured bond recovery), against the 3-year
  Treasury par yield; break-even default rate; and a 2001 stress year (2001's
  10.1% default rate and 21.45% senior unsecured recovery).
  Sources for each input are in the code comments.
- **D.** Robustness: U.S.-only stocks from January 1994, and ETFs (HYG, IEF,
  VTI/VXUS) from May 2007, including a stock/IEF mix with the same volatility
  as the ETF 40/40/20 portfolio.

```bash
pip install numpy pandas yfinance
python3 fetch_data.py   # writes data/
python3 analyze.py      # writes output/
```

These rules were set before the run: annual January rebalancing, the
1997-2026 window (VGTSX's first full calendar year), equal treatment of every
fund's returns after its own expenses. The expected-carry section was added
after the portfolio results were in; it does not use them.

## Data

- `data/monthly_prices.csv`: month-end adjusted closes, Yahoo Finance via
  yfinance (mutual fund NAVs and ETF market prices, distributions reinvested).
- `data/ff_rf_monthly.csv`: one-month T-bill rate from Ken French's data
  library (F-F_Research_Data_Factors).

Fund returns from Yahoo were spot-checked against the funds' prospectuses
(VWEHX 2022: -9.0% here vs -9.06% filed).
