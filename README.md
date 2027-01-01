# summitward-research

Scripts and data behind the numbers in Summitward's Learn guides, published so
that any figure a guide attributes to "our calculation" can be re-run.

Each folder is named for the guide slug it supports and contains the script,
the data files it reads, and a README stating the guide URL, the data
provenance and read dates, and the output the guide quotes. Every analysis
script runs with the Python standard library only (`inflation-beta` also
carries an optional exporter that converts vendor spreadsheets to CSV and needs
pandas or openpyxl; the committed CSVs make running it unnecessary; `small-cap-value-vs-growth` has
an optional `--funds` flag that needs yfinance, and its committed
`results.json` already holds that output; `minimum-volatility-investing` needs
numpy, pandas, openpyxl and yfinance, and downloads its AQR and Yahoo inputs;
`portable-alpha-and-return-stacking`, `factor-loadings-expected-returns` and
`quant-investing-factor-risk-models` need numpy, pandas and yfinance;
`random-stocks-vs-index-fund` needs numpy, pandas, openpyxl and yfinance;
`mean-variance-optimization`, `are-stock-returns-normally-distributed` and
`gaussian-copula-2008-financial-crisis` need numpy and scipy;
`overnight-stock-returns` needs numpy and pandas and downloads Yahoo prices;
`most-important-number-in-the-economy` needs numpy and pandas;
`emergency-fund-long-term-wealth` needs numpy;
`emergency-fund-vs-brokerage-account` has an optional 16-country check that needs pandas;
`2026-factor-investing-review` needs numpy, pandas and yfinance;
`is-nursing-a-good-career-financially` needs numpy and pandas;
`is-momentum-investing-dead` needs numpy;
`momentum-etf-avantis-dimensional` needs numpy and pandas and downloads Yahoo prices;
`r-squared-trap`, `most-stocks-lose-to-tbills` and `dividends-are-not-free-money`
need numpy and matplotlib, and `safe-withdrawal-rate` and `tals-leverage-simulator`
also need pandas; these five render Shorts and need ffmpeg for the video, and
each video renderer takes `--stats-only` to print its numbers without it):

```bash
python3 <folder>/<script>.py
```

| Folder | Guide | What it reproduces |
| --- | --- | --- |
| `401k-wealth-tax` | [Why a 1% Wealth Tax on 401(k)s Is a Terrible Idea](https://summitward.com/learn/401k-wealth-tax) | Who would pay a 1% yearly tax on every 401(k) and IRA, by net worth, age and income, from the Fed's 2025 survey with standard errors; how far bills differ among households worth about $1 million; and what five exemption levels would raise (needs numpy and pandas) |
| `momentum-etf-avantis-dimensional` | [Should You Add a Momentum ETF to an Avantis or Dimensional Portfolio?](https://summitward.com/learn/momentum-etf-avantis-dimensional) | Six-factor loadings of VFMO, MTUM, QMOM, IMTM and IMOM against eight Avantis and Dimensional funds, October 2019 to October 2026; the expected gain from each swap; and a sizing rule written before the results, with 10,000 resampled sizes |
| `is-momentum-investing-dead` | [Did Morningstar Break Momentum Investing?](https://summitward.com/learn/is-momentum-investing-dead) | US momentum before, during and after Morningstar's original star rating, 1927 to October 2026; momentum in five other regions around the June 2002 change; a break-date test; and the Wall Street Journal's 1940 to 2023 chart rebuilt from public data |
| `emergency-fund-vs-brokerage-account` | [Do You Need an Emergency Fund If You Have a Large Brokerage Account?](https://summitward.com/learn/emergency-fund-vs-brokerage-account) | How many years of spending in stocks covered one or two years without pay from every US starting month since 1926, how much stock was sold, what a six-month T-bill reserve changed, and whether new unemployment lined up with market declines |
| `emergency-fund-long-term-wealth` | [What an Emergency Fund Costs and Protects Over 20 Years](https://summitward.com/learn/emergency-fund-long-term-wealth) | Ending wealth with 0 to 12 months of bills in cash on 10,000 simulated 20-year paths with layoffs and surprise bills, at stock premiums of 2.6 and 6.9 points; the same paths with no emergencies; real 20-year windows since 1926; and checks on tax, bill size, premium and how the history is joined |
| `dentist-retirement-plans` | [Should a Dentist Who Owns a Practice Open a Solo 401(k)?](https://summitward.com/learn/dentist-retirement-plans) | Counts of dental 401(k) and pension features in 2025 Form 5500 filings, and what a SIMPLE, SEP and four 401(k) designs are worth to the owner after paying for staff |
| `is-nursing-a-good-career-financially` | [Is Nursing a Surefire Path to Prosperity?](https://summitward.com/learn/is-nursing-a-good-career-financially) | Weekly pay since 1979 and unemployment for nurses and electricians against other workers, pay by age in 2024, what a nursing bachelor's adds over an associate degree, personal net worth, and construction pay against the private-sector average |
| `mortgage-rate-below-ten-percent` | [A 9% Mortgage Does Not Lose to 10% Stocks](https://summitward.com/learn/mortgage-rate-below-ten-percent) | Share of overlapping historical windows in which the S&P 500 beat a guaranteed return |
| `social-security-discount-rate` | [What Discount Rate Belongs on Social Security?](https://summitward.com/learn/social-security-discount-rate) | Present value of claiming at 62, 67 and 70 by real discount rate, with SSA mortality, and the crossover rates |
| `robo-advisor-returns` | [What Wealthfront's 9.8% Return Actually Measures](https://summitward.com/learn/robo-advisor-returns) | A published robo-advisor allocation rebuilt from index returns over two eras, and the reported risk-score ladder |
| `inflation-beta` | [Inflation Beta Is Not One Number](https://summitward.com/learn/inflation-beta) | Full-sample and rolling inflation betas for six assets under three CPI series and two shock definitions, 1960 to date, plus the data behind the guide's explorer |
| `small-cap-value-vs-growth` | [Small-Cap Value vs. Small-Cap Growth](https://summitward.com/learn/small-cap-value-vs-small-cap-growth) | 99 years of Fama-French small value, small growth and tiny-growth returns by decade and rolling window, plus index funds over matching windows |
| `minimum-volatility-investing` | [Minimum Volatility and Betting Against Beta](https://summitward.com/learn/minimum-volatility-investing) | USMV's live record against VTI and a volatility-matched stock and T-bill mix, French beta quintiles since 1963, and AQR's BAB factor before and after publication |
| `cheap-for-a-reason-value-traps` | [Cheap for a Reason: Value Traps](https://summitward.com/learn/cheap-for-a-reason-value-traps) | Returns, firm counts and five-factor loadings of Fama-French portfolios sorted on book-to-market and operating profitability since 1963, including the cheap-and-unprofitable corner |
| `roic-etfs` | [ROIC Explained](https://summitward.com/learn/roic-return-on-invested-capital) | Fama-French five-factor plus momentum loadings of ETFs that select on return on invested capital (MOAT, LCOW, GFLW) against QUAL, AVUV and VTI |
| `volatility-targeting` | [Volatility Targeting: Does Scaling Risk Improve Returns?](https://summitward.com/learn/volatility-targeting) | A constant-volatility rule on daily US market returns since 1926 against buy and hold and a volatility-matched stock and T-bill mix, with parameter, cost, episode and Moreira-Muir comparisons |
| `r-squared-trap` | [The R² Trap](https://summitward.com/learn/r-squared-trap) | In-sample R² of rolling P/E vs. 10-year return regressions in 5,000 simulated markets with zero predictability, under random-walk and mean-reverting valuation, plus the video that shows it and a second Short on what R² does not measure |
| `safe-withdrawal-rate` | [Safe Withdrawal Rate: Why the 4% Rule Isn't Enough](https://summitward.com/learn/safe-withdrawal-rate) | A 4% constant-real withdrawal from a 60/40 portfolio over every 30- and 50-year window since 1871, and the Short built on it |
| `most-stocks-lose-to-tbills` | [Most Stocks Lose to T-Bills. The Market Still Wins.](https://summitward.com/learn/most-stocks-lose-to-tbills) | 1,000 identical simulated stocks whose compounding produces the skew Bessembinder documents, and the Short built on it |
| `dividends-are-not-free-money` | [Dividends Are Not Free Money](https://summitward.com/learn/dividends-are-not-free-money) | The ex-dividend price drop, the homemade-dividend comparison and its tax timing, as worked examples in a Short |
| `tals-leverage-simulator` | [We Open-Sourced a TALS Simulator](https://summitward.com/learn/tals-leverage-simulator) | A Short rendered from talsim v0.5.0's leverage sweep and scenario comparison: harvested losses and tax benefit by book, and the paired wealth difference against long-only |
| `factor-loadings-expected-returns` | [Do Higher Factor Loadings Mean Higher Expected Returns?](https://summitward.com/learn/factor-loadings-expected-returns) | Fama-French premium means and Newey-West intervals since 1963, small-value fund loadings since 2019, and the 95% band those put around each fund's implied edge over VTI |
| `government-debt-crisis-bonds` | [Will Government Bonds Blow Up?](https://summitward.com/learn/government-debt-crisis-bonds) | France's nominal State debt rolled forward bond by bond from the AFT line table: effective interest rate and interest bill under three yield curves, against the reprice-everything shortcut, validated against the French budget's own rate sensitivity |
| `portable-alpha-and-return-stacking` | [Do You Need Return Stacking?](https://summitward.com/learn/portable-alpha-and-return-stacking) | NTSX, RSSB and RSST against SPY, VT, a 60/40 fund and costless ETF replicas: 2022 losses, RSST's gap to the S&P 500 by year and worst 12 months, RSSB's tracking of a 100/100, and stock-bond correlation by year since 2002 |
| `leverage-in-401k` | [Can You Use Leverage in a 401(k)?](https://summitward.com/learn/leverage-in-401k) | December distributions of RSSB, RSST and RSSY from the N-CSRs against start-of-year NAV (full years, with qualified-dividend shares and the issuer's 2026 estimates) against NTSX and VT, the federal tax each would cost a taxable holder at 24% and at the top rate, the calculator presets, a 20-year case of which fund to hold in the 401(k) with sell and never-sell variants and a return-gap sensitivity in which extra futures return is paid out, and the realized January 2024 to November 2026 gaps of RSSB and RSST to VT against costless replicas (`analyze.py` standard library only; `returns.py` needs numpy, pandas and yfinance) |
| `private-equity-in-401k` | [Private Equity in Your 401(k)? Checking Vanguard's 22% Claim](https://summitward.com/learn/private-equity-in-401k) | Vanguard's October 2025 Figure 3 rebuilt from its stated inputs (within 1% of all four balances), the private-sleeve edge its 22% implies (about 4.5 points a year after fees for the 20% case), Cambridge Associates' June 2026 US private equity spreads against the Russell 3000 mPME, the guide's sensitivity table of age-65 balances by sleeve edge, a stale-NAV example and AR(1) smoothing ratios (standard library only) |
| `mega-backdoor-roth` | [The Mega Backdoor Roth Is a Much Bigger Deal Than the Backdoor Roth IRA](https://summitward.com/learn/mega-backdoor-roth) | $39,500 a year of 2026 after-tax 401(k) room held 25 years in a Roth against a taxable account with dividend drag and a final sale, with return, tax-rate and horizon sensitivities, and the Short built on it |
| `mean-variance-optimization` | [Mean-Variance Optimization Out of Sample](https://summitward.com/learn/mean-variance-optimization-out-of-sample) | A known-parameter simulation of estimated mean-variance portfolios against the true optimum and 1/N, and a pre-registered walk-forward rerun of DeMiguel, Garlappi and Uppal's 1/N test on French's 10 industries through August 2026 and on Damodaran asset classes |
| `vtsax-fzrox-fskax` | [VTSAX vs FZROX vs FSKAX](https://summitward.com/compare/vtsax-vs-fzrox-vs-fskax) | Issuer-level holdings of the three total-market funds from SEC N-PORT filings and from same-date (August 31, 2026) issuer holdings files: overlap, active share and the weight in names FZROX omits; plus month-end returns since August 2018 |
| `tips-safer-than-they-seem` | [Are TIPS Safer Than They Seem? We Re-Ran Elm's Spending-Risk Test](https://summitward.com/learn/tips-safer-than-they-seem) | Elm Wealth's spending-risk test rebuilt from Fed and Treasury yield curves and CPI: annual change in 50-year real annuity spending for rolled 30-year TIPS, 30-year Treasuries and T-bills, 2000 to 2026, plus a 30-year-horizon rerun and duration table |
| `lifecycle-investing-leverage` | [Should Young Investors Use Leverage?](https://summitward.com/learn/lifecycle-investing-leverage) | Ayres and Nalebuff's leveraged lifecycle rule rebuilt on Shiller, NBER call money and French T-bill data: their 2008 Table V, 112 cohorts retiring 1915-2025 at borrowing spreads from 0 to 8 points, the same rule without borrowing, margin calls, a contribution pause and a block bootstrap; plus an exact check against the authors' workbook |
| `millionaire-renter` | [Why Would a Millionaire Rent? What 2025 Fed Data Shows](https://summitward.com/learn/millionaire-renter) | Share of U.S. families with $1M+ net worth, net worth excluding home equity, or financial assets who rent, from the 2025 and 2022 SCF with replicate-weight standard errors; a profile of millionaire renters vs owners; and a year-one user-cost example for a $1.5M home at October 2026 rates |
| `w2-vs-self-employed` | [Are W-2 Jobs a Scam? What Fed Data Shows About Getting Rich on a Salary](https://summitward.com/learn/are-w2-jobs-a-scam) | Net worth, net worth excluding business equity, financial assets and income of employee-headed vs self-employed-headed families from the 2025 and 2022 SCF, by age band, with replicate-weight standard errors; the work-status mix of $1M+, $3M+ and $10M+ families |
| `does-technical-analysis-work` | [Does Technical Analysis Work? I Tested the Famous Chart Rules on 100 Years of Data](https://summitward.com/learn/does-technical-analysis-work) | Brock, Lakonishok and LeBaron's ten moving-average rules, the golden cross, Faber's 10-month rule and 12-month trend on daily CRSP market returns 1928-2026: edges over buy and hold and over same-exposure and same-volatility stock/T-bill mixes by era, with block-bootstrap intervals and White's Reality Check, delay and cost sensitivity, an after-tax account with wash sales, the reference Backtest Overfitting Lab, and the random-walk hero chart (needs numpy; the chart also needs matplotlib) |
| `more-buyers-than-sellers` | [More Buyers Than Sellers? Why Stock Prices Move When Every Trade Has Both](https://summitward.com/learn/more-buyers-than-sellers) | Share of displayed exchange order volume that trades, and cancels per trade, for stocks and ETPs from SEC market structure data, 2012 to Q2 2026 |
| `quant-investing-factor-risk-models` | [Is Quant Investing Just Factor and Risk Models All the Way Down?](https://summitward.com/learn/quant-investing-factor-risk-models) | Tracking error of VBR, AVUV, DFSVX, USMV, QUAL and MTUM against VTI split exactly into six-factor (FF5 + momentum) and residual parts, Oct 2019 to Sep 2026 and over each fund's own history; adjusted R-squared with 11 French industry spreads added; five fund mixes; a 30% DFSVX sleeve's trailing 60-month vs next-12-month tracking error since 1993; and the data behind the guide's Tracking Error Decomposer |
| `random-stocks-vs-index-fund` | [Can a Random Stock Portfolio Beat an Index Fund?](https://summitward.com/learn/random-stocks-vs-index-fund) | Idiosyncratic volatility of current S&P 500 members, a calibrated simulation of random portfolios and of buying one random stock a month against an index fund, RSP vs SPY since 2003, and a survivorship check |
| `does-a-crash-prove-a-bubble` | [Does a Crash Prove a Bubble? Testing Jeff Yass's Expected-Value Argument](https://summitward.com/learn/does-a-crash-prove-a-bubble) | Ken French's HiTec industry portfolio against the total US market, T-bills and CPI from four dot-com entry dates to September 2026: ending wealth, drawdowns and recovery dates (standard library only) |
| `should-you-index-bonds` | [Should You Index Your Bonds? BND vs. Active Funds vs. DFA and Avantis](https://summitward.com/learn/should-you-index-bonds) | Holdings of AGG, BND, DFCF and AVIG from SEC N-PORT filings (sector mix and corporate issuer concentration), DFCF, AVIG and DFAPX against index funds over their live records with term and credit regressions, and a BND/VCIT replica matched to each systematic fund's corporate share in its first filing (needs numpy, pandas and yfinance) |
| `dividend-stocks-vs-bonds-diversification` | [Are Dividend Stocks Better Diversifiers Than Bonds? We Tested BofA's 34-of-40 Stat](https://summitward.com/learn/dividend-stocks-vs-bonds-diversification) | Calendar-year absolute and relative correlations with the US market for Ken French's top 10/20/30% dividend-yield portfolios, a stock/T-bill mix, long Treasuries, total bond, gold and REITs, 1986-2025; factor regressions; daily SPYD/SCHD/VYM counts and the 2021-2026 cross-asset comparison (needs numpy, pandas and yfinance) |
| `mutual-fund-share-classes` | [Mutual Fund Share Classes Explained: Class A vs. C, Admiral, Institutional and ETF Shares](https://summitward.com/learn/mutual-fund-share-classes) | The Growth Fund of America's Class A, C, F-2 with an advisory fee and F-3 from its November 1, 2026 prospectus: what Class C keeps relative to Class A by purchase amount and years held, with the year-eight conversion; crossover years; and a check that reproduces all 16 A, C, F-2 and F-3 figures in the prospectus fee-table example (standard library only) |
| `are-junk-bonds-worth-it` | [Are Junk Bonds Worth It? High Yield vs. Treasuries, Plus Commercial Paper and MBS](https://summitward.com/learn/are-junk-bonds-worth-it) | Vanguard high-yield, Treasury, investment-grade, GNMA and total bond funds against global stocks, January 1997 to September 2026: sleeve statistics, Newey-West regressions on stocks and Treasuries, 60/40 vs 60/20/20 vs 40/40/20 portfolios with same-volatility stock/Treasury mixes, stock down-year table, ETF robustness from 2007; and expected carry for HYG and USHY on November 25, 2026 from Moody's default and recovery rates (needs numpy, pandas and yfinance) |
| `bnd-vs-bndx` | [BND vs BNDX](https://summitward.com/compare/bnd-vs-bndx) | Monthly correlation of BND and BNDX, July 2013 to September 2026, and the return, volatility and drawdown of BND/BNDX mixes and of an 80% VT / 20% bond portfolio with and without BNDX (needs numpy, pandas and yfinance) |
| `tlt-vs-edv` | [TLT vs EDV](https://summitward.com/compare/tlt-vs-edv) | Ten-year total returns of TLT and EDV to the same end date (2015-2025) from dividend-adjusted market prices, with a check against each prospectus window (needs pandas and yfinance) |
| `are-stock-returns-normally-distributed` | [Are Stock Returns Normally Distributed? What 100 Years of Daily Data Show](https://summitward.com/learn/are-stock-returns-normally-distributed) | Fat tails in Kenneth French's daily U.S. market returns, July 1926 to May 2026: days beyond 3 to 6 standard deviations against a normal, a fitted Student t and a two-state normal mixture; clustering; EWMA volatility scaling; Hill tail exponents; and a developed ex-U.S. check from 1990 |
| `gaussian-copula-2008-financial-crisis` | [Did the Gaussian Copula Cause the 2008 Financial Crisis?](https://summitward.com/learn/gaussian-copula-2008-financial-crisis) | SciPy reference for the guide and its Copula Lab: Gaussian and Student t copula joint tails, t-copula tail dependence, and tranche expected losses for a 100-loan one-factor teaching model |
| `overnight-stock-returns` | [Do Stocks Make All Their Money Overnight? What 23/5 Trading Changes](https://summitward.com/learn/overnight-stock-returns) | SPY, QQQ and IWM daily returns split into overnight (close to open, dividends included) and trading-hours (open to close) legs from 1993 to December 4, 2026: growth of $1 by decade, the mean daily gap with iid and Newey-West t-stats, variance shares, price-only and Bespoke checks, flagged opens, overnight-only against buy-and-hold at 0 and 1 bp a round trip, the power calculation, the NightShares window, and the per-month sums the guide's explorer reads |
| `bond-convexity` | [Bond Convexity Explained: Why Bond Prices Curve, and What Extra Convexity Costs](https://summitward.com/learn/bond-convexity) | Exact repricing of 4% par bonds against duration-only and duration-plus-convexity estimates, the yield move where convexity reaches half a point, and a duration-matched 2- and 18-year zero barbell against a 10-year zero on the Fed's fitted Treasury curve from 1982 to December 4, 2026, split into roll-down, convexity and curve-shape parts, with other maturity pairs and monthly rebalancing as checks |
| `economic-schools-of-thought` | [Economic Schools of Thought: A Crash Course for Investors](https://summitward.com/learn/economic-schools-of-thought) | U.S. unemployment and CPI-U inflation by era, 1960-2025 (BLS); broad money growth against CPI inflation across 123 economies, 1995-2023 (World Bank WDI), with correlations above and below 10% inflation; M2 velocity and growth from Fed H.6 and BEA GDP; 2021-22 PCE inflation against the March 2021 FOMC projection |
| `time-diversification` | [Is Time Diversification a Fallacy? Samuelson on Cash, Stocks and Long Horizons](https://summitward.com/learn/time-diversification) | Samuelson's coin-flip bets, US stock returns and ending wealth over 1 to 30 years, the cost of matching a fixed real bill on the December 11, 2026 TIPS curve against the odds that stocks fall short of it, and the best stock share by horizon with no bills, one dated bill or a bill every year |
| `forward-pe-vs-cape` | [Is the S&P 500 Cheap or Expensive? Forward P/E vs. CAPE](https://summitward.com/learn/forward-pe-vs-cape) | Where the gap between CAPE and forward P/E comes from on December 10, 2026; trailing real earnings against their 10-year average since 1881 from Shiller, what earnings and returns did after high readings, and the ratio against later French value and profitability premiums since 1963 |
| `most-important-number-in-the-economy` | [Is the 10-Year Treasury Yield the Most Important Number in the Economy?](https://summitward.com/learn/most-important-number-in-the-economy) | The 10-year Treasury yield and six other numbers scored on mortgage rate moves, ten-year Treasury returns, recessions, inflation, growth and stock returns since 1953, in sample and out of sample; every year the 10-year came within 0.1 point of 5%; and what moved it in 2026 |
| `credit-card-interest-rate-cap` | [What a 10% Credit Card Interest Rate Cap Would Do, by Credit Score](https://summitward.com/learn/credit-card-interest-rate-cap) | The yield a card lender needs per FICO band from the New York Fed's Staff Report 1143 cost data, against 10%, 15% and 18% caps under six assumptions, and quarterly fed funds plus card charge-offs since 1985 from Fed bulk files |
| `vt-foreign-tax-credit` | [VT or VTI + VXUS? The Foreign Tax Credit Math Behind Jason Furman's Change](https://summitward.com/learn/vt-foreign-tax-credit) | What VXUS's foreign tax credit is worth after the tax on the gross-up, plus the fee gap, against VT from Vanguard's 2021-2025 credit tables and current prospectuses; break-even years for selling VT by embedded gain; and VT's 2008-2018 pass-through history from its annual reports |
| `investing-under-uncertainty` | [How to Invest When Nobody Can Predict the Future](https://summitward.com/learn/investing-under-uncertainty) | What perfect foresight of US GDP growth or NBER recession dates was worth against holding stocks, 1948-2025, before and after tax, with alternative GDP and recession-date conventions; real returns of six stock/bond mixes by decade, 1930-2025; five firms' US stock forecasts; and the savings, years or spending needed if returns come in at 2% instead of 4% (needs numpy) |
| `2026-factor-investing-review` | [2026 Factor Investing Year in Review](https://summitward.com/learn/2026-factor-investing-review) | Five Fama-French factors plus momentum by region for January to October 2026 with percentiles since 1991; what 22 Avantis, Dimensional, Vanguard and iShares funds should have returned given exposures measured through 2025, the gap and its standard error; the same test on 142 earlier fund-years; and four Return Stacked funds against the stock funds they contain (needs numpy, pandas and yfinance) |

## Data sources

- S&P 500, Baa corporate and 10-year Treasury annual returns: Aswath Damodaran,
  [Historical Returns on Stocks, Bonds and Bills](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/histretSP.html),
  NYU Stern. Used with attribution.
- Developed ex-US and emerging market annual returns, daily US and
  Developed ex-US market and factor returns, and US size and
  book-to-market, beta and variance portfolios and factors, and US
  book-to-market x operating profitability portfolios: Kenneth R. French,
  [Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html).
  Used with attribution.
- Period life table: Social Security Administration, Office of the Chief
  Actuary, [2023 period life table](https://www.ssa.gov/oact/STATS/table4c6.html),
  embedded in the script. US government work, public domain.
- CPI-U (headline, core, energy) and the 3-month Treasury bill rate: Federal
  Reserve Bank of St. Louis, [FRED](https://fred.stlouisfed.org/) series
  CPIAUCSL, CPILFESL, CPIENGSL (BLS) and TB3MS. US government work, public
  domain; citation requested.
- Monthly S&P Composite price, dividends and 10-year Treasury yield: Robert J.
  Shiller, [ie_data.xls](https://shillerdata.com/). Used with attribution.
  `safe-withdrawal-rate` uses the
  [datasets/s-and-p-500](https://github.com/datasets/s-and-p-500) CSV of the
  same series, which its maintainer dedicates to the public domain (ODC PDDL)
  and whose Shiller rows end in June 2023.
- Gold and commodity price indices: World Bank,
  [Commodity Price Data (Pink Sheet)](https://www.worldbank.org/en/research/commodity-markets).
  CC BY 4.0.
- Wealthfront risk-score ladder: twenty values read from Wealthfront's public
  [historical performance page](https://www.wealthfront.com/historical-performance)
  on the date stated in the file. Facts, reproduced for comment and analysis.

- Stock-level lifetime returns and wealth creation, 1926-2025: Hendrik
  Bessembinder (2026), "One Hundred Years in the U.S. Stock Markets,"
  [SSRN 6438198](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6438198).
  Summary figures quoted from the paper and hardcoded in the script.
- Trinity Study success rates: Cooley, Hubbard and Walz (1999), *Financial
  Counseling and Planning* 10(1), Table 2. Quoted figures.
- Betting Against Beta factor returns: AQR Capital Management,
  [data sets](https://www.aqr.com/Insights/Datasets), downloaded by the script
  and not redistributed here.
- ETF prices: Yahoo Finance adjusted closes via yfinance, downloaded by the
  scripts that use them and not redistributed here.
- Daily ETF opens, closes and dividends for `overnight-stock-returns`: Yahoo
  Finance chart API, downloaded by the script and not redistributed here; the
  committed `overnight-returns.json` holds monthly sums of log returns only.

## License

Code is MIT licensed (see `LICENSE`). Data files carry the terms of their
sources above.

## Corrections

Open an issue if a script does not reproduce the figure a guide quotes, or if
a data file has drifted from its source.
