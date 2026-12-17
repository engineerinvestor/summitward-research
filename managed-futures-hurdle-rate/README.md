# managed-futures-hurdle-rate

Supports https://summitward.com/learn/managed-futures-hurdle-rate.

Four scripts. Each prints its figures and writes a JSON file next to it.

```bash
python3 hurdle.py                          # standard library only
pip install numpy pandas openpyxl yfinance
python3 live_funds.py --end 2026-12-01     # last full month: November 2026
python3 tsmom_prepost.py
python3 decompose.py --end 2026-12-01
python3 hurdle.py                          # rerun: reads decompose.json
```

Downloads are cached in `.cache/` and are not committed or redistributed.

## hurdle.py: the model

Mean-variance utility with a tracking-error penalty against the portfolio you
hold today, B:

    U(P) = mu_P - (gamma/2) var_P - (lambda/2) TE_P^2
    gamma = m * mu_B / sigma_B^2,  lambda = q * gamma

m = 1 makes B the investor's optimal portfolio; m < 1 describes an investor
who would hold more risk but would add it only by borrowing (for example, one
already at or near all stocks). All returns are yearly, over
cash, after costs. A stack is R_B + x R_A; a carve-out is (1 - x) R_B + x R_A.
Both utility changes are linear in mu_A, which gives closed-form hurdles:

    stack:     S_A > S_B [rho + (1+q) x k / 2]
    carve-out: S_A > S_B [rho + (1+q) x (1 + k^2 - 2 rho k) / (2k)]
    k = sigma_A / sigma_B

and two results the guide relies on:

    dU_stack - dU_carve = x (1 - m) mu_B - x c
                          + ((gamma + lambda)/2) x^2 sigma_B (sigma_B - 2 rho sigma_A)
    x*_stack = (S_A / S_B - rho) / ((1 + q) k)
    x*_carve = (mu_A - mu_B + gamma (sigma_B^2 - rho sigma_B sigma_A))
               / ((gamma + lambda) (sigma_B^2 + sigma_A^2 - 2 rho sigma_B sigma_A))

c is a yearly stacking cost per sleeve dollar, which also adds c / sigma_A to
the stack hurdle. At a fixed sleeve size the gap does not depend on mu_A. At
m = 1 and c = 0, stacking beats carving out whenever rho < sigma_B / (2
sigma_A), whatever trend earns; `rho_break()` solves the general case.

Sized at their own best amounts, the comparison does depend on mu_A and c.
At m = 1 the two optimal sizes share a numerator N = mu_A - gamma rho sigma_B
sigma_A before cost, and the best stack beats the best carve-out while
c < N (1 - sigma_A / sqrt(V)), V = sigma_B^2 + sigma_A^2 - 2 rho sigma_B
sigma_A. At rho 0 and equal vols that is c < 0.29 mu_A (`break_cost_at_best()`).
x*_stack is quoted after the stacking cost, x*_stack = (mu_A - c - gamma rho
sigma_B sigma_A) / ((gamma + lambda) sigma_A^2).

| Figure (S_B 0.50, equal 10% vols, rho 0, x 20%, q 1, m 1) | Value |
|---|---|
| Stack hurdle / carve-out hurdle | 0.10 / 0.20 |
| Carve-out Sharpe needed to match a 0.50 stack | 0.60 |
| Utility change at S_A 0.50: stack / carve-out | +0.80% / +0.60% a year |
| Stack: return, vol, Sharpe, TE | 6.00%, 10.20%, 0.588, 2.00% |
| Carve-out: return, vol, Sharpe, TE | 5.00%, 8.25%, 0.606, 2.83% |
| Edge split: absolute risk / tracking error | +0.10% / +0.10% |
| m 0.5: hurdles, first-order carve-out cost | 0.05 / 0.35, 0.50% a year |
| m 1.5: hurdles, first-order carve-out cost | 0.15 / 0.05, -0.50% a year |
| m 1.5: utility change at S_A 0.50, stack / carve-out | +0.70% / +0.90% a year |
| Correlation below which stacking wins: m 0.5 / 1 / 1.5 (no cost) | 3.0 (always) / 0.50 / -0.33 |
| Same, m 1 with a 0.25% stacking cost: x 20% / 15% / 10% / 5% | 0.375 / 0.33 / 0.25 / 0.00 |
| Stack minus carve-out with a 0.25% cost, rho 0: x 10% / 15% | +0.025% / +0.075% a year |
| Same at rho -0.2: x 10% / 15% | +0.045% / +0.12% a year |
| rho -0.2: stack / carve-out hurdles; x* at S_A 0.25 | 0.00 / 0.14; 35% (32.5% after cost) |
| x* at S_A 0.25, rho 0 | 25% |
| q 0 / q 4 hurdles | 0.05 / 0.10; 0.25 / 0.50 |
| x* at S_A 0.10 / 0.30 / 0.50 | 10% / 30% / 50% |
| Stack hurdle at a stacking cost of 0 / 0.25% / 0.50% / 1.00% | 0.10 / 0.125 / 0.15 / 0.20 |
| Best sizes at S_A 0.25: stack (cost 0 / 0.25% / 0.50% / 1.00%) | 25% / 22.5% / 20% / 15% |
| Utility change at those sizes, stack | +0.31% / +0.25% / +0.20% / +0.11% a year |
| Best carve-out at S_A 0.25; utility change | 12.5%; +0.16% a year |
| Stacking cost at which the best-sized pair ties, S_A 0.25 | 0.73% (29% of mu_A) |
| Best sizes at S_A 0.50, no cost: stack / carve-out | 50% (+1.25%) / 25% (+0.62%) |
| Best stack after a 0.25% cost, S_A 0 / 0.10 / 0.20 / 0.30 / 0.50, rho 0 | 0% / 7.5% / 17.5% / 27.5% / 47.5% |
| Same at rho -0.2 | 7.5% / 17.5% / 27.5% / 37.5% / 57.5% |
| Issuer forward (stocks, bonds, trend each 0.30; 60/40 Sharpe 0.33): stack hurdle, x* | 0.066, 45.5% (41.7% with a 0.25% stacking cost) |
| Lo (2002) 95% band, true Sharpe 0.50, 10 / 17 / 50 years | -0.12 to 1.12 / 0.02 to 0.98 / 0.22 to 0.78 |
| Years for a true 0.30 to test above 0.10 at the 5% level (two-sided): even odds / 80% odds | 96 / 197 |
| Years for a true 0.10 to test above zero: even odds / 80% odds | 384 / 785 |

**Sharpe standard errors.** Every script uses Lo's (2002) IID standard error
for a Sharpe ratio annualized from monthly returns, sqrt((1 + S^2/24) / T)
with T in years. Versions before December 17, 2026 used the annual-data
formula sqrt((1 + S^2/2) / T), which overstated every standard error (for
example 0.28 instead of 0.21 for TSMOM's 1985-2009 Sharpe ratio of 1.41).

The issuer's forward Sharpe ratio of 0.30 applies to U.S. stocks and U.S.
bonds separately. `live_funds.py` combines two 0.30 assets at VT and BND
volatilities (14.7%, 4.5%) and correlation (+0.30), February 2010 to
November 2026, for a 60/40 Sharpe ratio of 0.33 (`issuer_6040` in
live_funds.json).

The calculator presets and their outputs are pinned by
`web/src/lib/stack-carveout-math.test.ts` in the Summitward app.

## live_funds.py: retail funds after fees

Monthly total returns built here from Yahoo Finance closes plus dividends
((close + dividend) / previous close), not from Yahoo's adjusted close.
Mutual funds are NAV; ETFs are market price. The benchmark is 60% VT + 40%
BND rebalanced monthly, with VBINX as a check; cash is BIL. The realized stack
is R_B + 0.2 (R_A - cash) minus 0.25% a year on the sleeve; the carve-out is
0.8 R_B + 0.2 R_A.

| Fund | Window | Return over cash | Vol | Sharpe (SE) | Corr. with 60/40 |
|---|---|---|---|---|---|
| AQMIX | Feb 2010-Nov 2026 | 3.37% | 9.9% | 0.34 (0.24) | -0.23 |
| AQMIX | Feb 2010-Dec 2021 | 0.60% | 9.0% | 0.07 (0.29) | -0.03 |
| AQMIX | Jan 2022-Nov 2026 | 10.09% | 11.7% | 0.86 (0.46) | -0.53 |
| ASFYX | Sep 2010-Nov 2026 | 3.00% | 12.3% | 0.24 (0.25) | -0.02 |
| ASFYX | Sep 2010-Dec 2021 | 3.69% | 11.0% | 0.33 (0.30) | +0.24 |
| ASFYX | Jan 2022-Nov 2026 | 1.41% | 14.9% | 0.09 (0.45) | -0.39 |
| DBMF | Jun 2019-Nov 2026 | 6.68% | 11.2% | 0.60 (0.37) | -0.23 |

| 20% sleeve | Compound return | Vol | Worst drawdown |
|---|---|---|---|
| 60/40, Feb 2010-Nov 2026 | 7.38% | 9.5% | -21.2% |
| + AQMIX stacked (after 0.25% cost) | 8.07% | 9.2% | -15.5% |
| AQMIX carved out | 6.96% | 7.4% | -11.3% |
| 60/40, Sep 2010-Nov 2026 | 7.48% | 9.4% | -21.2% |
| + ASFYX stacked | 8.05% | 9.7% | -14.6% |
| ASFYX carved out | 6.93% | 7.9% | -10.7% |

t-statistics of the monthly return difference from the 60/40: AQMIX stack
+1.29, carve-out -0.76; ASFYX stack +0.90, carve-out -0.84.

**Realized utility.** `boot_du()` scores each 20% sleeve by the model's own
objective, U = mean excess return - (gamma/2) var - (lambda/2) TE^2 with
gamma = lambda = 5, against the 60/40 over the fund's window. Intervals come
from a circular block bootstrap of 12-month blocks (5,000 draws, fixed seed).

| Utility change vs 60/40, % a year | Point | 5% to 95% | Share above 0 |
|---|---|---|---|
| AQMIX stacked (after 0.25% cost) | +0.64 | -0.17 to +1.53 | 90% |
| AQMIX carved out | +0.09 | -1.06 to +1.41 | 51% |
| ASFYX stacked | +0.27 | -0.88 to +1.50 | 64% |
| ASFYX carved out | -0.24 | -1.62 to +1.30 | 37% |

**Bad markets.** Month-end 60/40 drawdowns worse than -7% since February
2010, peak month to trough month, and each fund's return over the same months:

| 60/40 peak to trough | 60/40 | AQMIX | ASFYX | DBMF |
|---|---|---|---|---|
| Apr 2011-Sep 2011 | -11.9% | -5.4% | -6.2% | n/a |
| May 2015-Feb 2016 | -7.6% | +1.5% | +0.7% | n/a |
| Jan 2018-Dec 2018 | -8.3% | -12.3% | -17.8% | n/a |
| Dec 2019-Mar 2020 | -12.9% | +3.2% | +7.1% | +0.2% |
| Dec 2021-Sep 2022 | -21.2% | +40.9% | +47.6% | +31.6% |

RSST minus SPY, Oct 2023-Nov 2026: -1.01% a year, 10.7% volatility.

**Cross-check against sponsors.** Calendar-year returns match AQR's and
Virtus's published Class I returns within 0.26 and 0.69 percentage points a
year (2011-2025), with the small gaps reversing in adjacent years. DBMF
differs from its NAV returns by up to 1.6 points in 2021 and 2022 because
Yahoo is market price. Two Yahoo gaps were found and handled:

- ASFYX went ex-dividend on 2026-12-15 (its price fell from $9.04 to $7.79)
  with no dividend on Yahoo. Windows end at November 30, 2026; through that
  date the 2026 returns match the sponsors (AQMIX 11.49%, ASFYX 15.25%).
- KMLM fell $3.54 on its 2022-12-28 ex-date while Yahoo records $2.481, and
  its 2022 total return (24.5%) is 6 points below the 30.52% in its
  prospectus. Its sponsor returns compound to the 6.90% a year since inception
  that KraneShares reports; Yahoo's compound to about 6.0%. KMLM is printed
  as a diagnostic only and is not quoted in the guide.

CTA and RSST are computed but are too short to say much.

## tsmom_prepost.py: before and after publication

AQR's "Time Series Momentum: Factors, Monthly" (January 1985 to May 2026),
gross of fees. Excess returns, annualized.

| Window | Mean | Vol | Sharpe (SE) | Minus 1% fee |
|---|---|---|---|---|
| 1985-2009 (paper sample) | 16.84% | 11.93% | 1.41 (0.21) | 1.33 |
| 2010-May 2026 (after the sample) | 5.25% | 13.06% | 0.40 (0.25) | 0.33 |
| Jun 2012-May 2026 (after publication) | 4.38% | 13.02% | 0.34 (0.27) | 0.26 |
| 2010-2021 | 4.16% | 13.45% | 0.31 (0.29) | 0.23 |
| 2022-May 2026 | 8.22% | 12.02% | 0.68 (0.48) | 0.60 |

By asset class, 1985-2009 / 2010 on / after publication: commodities 1.01 /
0.18 / 0.17, equity indexes 0.83 / 0.09 / 0.16, bonds 0.71 / 0.45 / 0.29,
currencies 0.78 / 0.19 / 0.19.

## decompose.py: trend signal vs. volatility scaling

A simplified reconstruction in the spirit of Kim, Tse and Wald (2016). Not an
investable fund. Part A uses 21 ETFs as stand-ins for futures markets (SPY
EFA EWJ EEM IWM, SHY IEF TLT BWX, GLD SLV USO UNG DBA DBB, FXE FXY FXB FXA FXC
FXF), total returns from closes plus dividends, in excess of the 13-week bill
(^IRX). Eighteen markets have a 12-month signal in February 2008, all 21 by
the end. Volatility is an EWMA of daily returns with a 60-day center of mass.
Every variant is scaled to 10% volatility over the full sample; costs are
5 bp per unit of turnover. All figures are returns over T-bills: they include
the ETFs' own expense ratios, ignore the cost of borrowing ETFs for short
positions, and exclude any strategy fee. Full-sample scaling uses hindsight
for return levels and drawdowns but leaves the Sharpe ratio unchanged; each
variant is also run scaled by its trailing 36-month volatility, from
February 2010 (the "Trailing" columns). `evaluate()` stops if any held
position has a missing return.

| Feb 2008-Nov 2026, over T-bills | Sharpe | After cost | Corr. 60/40 | 2008 | 2022 |
|---|---|---|---|---|---|
| Long all, equal | 0.07 | 0.07 | +0.86 | -21.5% | -8.8% |
| Long all, vol-scaled | -0.01 | -0.02 | +0.78 | -11.3% | -18.2% |
| 12-month sign, equal | 0.18 | 0.16 | -0.24 | +16.3% | +11.3% |
| 12-month sign, vol-scaled | 0.32 | 0.28 | -0.20 | +14.8% | +19.5% |
| 1/3/12-month, vol-scaled | 0.29 | 0.16 | -0.30 | +20.8% | +15.8% |

| Trailing-scaled, Feb 2010-Nov 2026 | Sharpe | Worst drawdown |
|---|---|---|
| Long all, equal | 0.07 | -33.6% |
| Long all, vol-scaled | 0.00 | -33.5% |
| 12-month sign, equal | 0.26 | -21.5% |
| 12-month sign, vol-scaled | 0.38 | -16.7% |
| 1/3/12-month, vol-scaled | 0.24 | -22.4% |

Sharpe standard errors are about 0.23. Difference t-statistics: sign trend vs
long all 0.33; vol-scaled trend vs vol-scaled long 1.00; vol-scaled vs sign
trend 1.29. Correlations from July 2008, when the benchmark begins.

Part B applies the same rules to AQR's Century of Factor Premia asset-class
Market series (equity indices, fixed income, commodities), with a 12-month
rolling volatility, January 1928 to February 2026, over cash and before
costs. AQR's Market series are excess returns, so the drawdowns are of
returns over cash:

| Variant | Sharpe | Worst drawdown | 1974 | 2008 |
|---|---|---|---|---|
| Long all, equal | 0.65 | -61.2% | -11.6% | -34.2% |
| Long all, vol-scaled | 0.81 | -45.9% | -22.6% | -10.0% |
| 12-month sign, equal | 0.70 | -34.4% | +36.2% | +30.6% |
| 12-month sign, vol-scaled | 1.02 | -22.6% | +36.4% | +15.4% |

t-statistics: sign trend vs long all 0.32; vol-scaled trend vs vol-scaled
long 1.79. Scaled by trailing 36-month volatility from 1930, the worst
drawdowns are -46.3% (long all, equal) and -41.2% (12-month sign, equal);
Sharpe ratios 0.74 and 0.78.

`hurdle.py` passes the Part A rows through the stack hurdle: long all (0.07,
+0.86) needs 0.53 and fails; sign trend (0.18, -0.24) needs -0.02 and passes.

## Data and terms

- AQR Capital Management datasets ("Time Series Momentum: Factors, Monthly";
  "Century of Factor Premia, Monthly"), downloaded December 17, 2026. AQR's
  terms do not permit redistribution, so only summary statistics are published
  here, plus four calendar years of the century variants (1929, 1974, 2008,
  2022) that the guide discusses. Calendar-year TSMOM returns are printed by
  the script and not written to its JSON.
- Yahoo Finance prices and dividends via `yfinance`, downloaded December 17,
  2026, not redistributed.
- Sponsor returns for the cross-check: AQR fact sheet (9/30/2026) and annual
  reports; Virtus fact sheet (9/30/2026) and Natixis annual reports; iMGP
  annual reports; KraneShares KMLM summary prospectus (7/31/2026).

These scripts use numpy, pandas, openpyxl and yfinance, an exception to this
repository's standard-library default, because they read spreadsheets and
price histories.
