# Adding a momentum ETF to an Avantis or Dimensional portfolio: test plan

Written 2026-12-31, before any regression of a swap, any tracking error, or any
sleeve size was computed for this study. The commit that adds this file comes
before the commit that adds `analyze.py` output, so the order is checkable in
the git history.

## The question

An investor holds only Avantis or only Dimensional stock funds. How much, if
anything, should move into a momentum ETF, and which fund should be sold to pay
for it?

## What was seen before these rules were written

These rules limit researcher choices. They are not blind. Already seen:

- Published six-factor loadings for QMOM, VFMO, AVUV, AVUS, IMOM, AVDV, AVGV and
  DFSV (guide `alpha-architect-etfs`, data to June 2026), for DFSVX and DFFVX
  (`better-small-cap-value-fund`, to September 2026), and for MTUM, IMTM, AVUV,
  AVDV and AVGV (`engineer-investor-factor-model`, to October 2026).
- Published alphas: MTUM -0.87% a year against VTI (t -0.6) and IMTM -1.14%
  against VXUS (t -0.9) over their own histories; IMOM -5.97% a year (t -3.0)
  against six factors for 2016 to June 2026.
- The 12% MTUM / 8% IMTM sleeve paid for from VTI and VXUS: momentum loading
  +0.100, expected gain 0.22 points a year at half premiums after fees.
- `quant-investing-factor-risk-models`: splitting a 30% US tilt between AVUV and
  MTUM cut its tracking error from 4.57% to 2.42%.
- Arithmetic on the published loadings: at 3.7% for momentum, 2% for value, 1%
  for size and 1.5% each for profitability and investment, moving 10% from AVUV
  to VFMO adds about -0.03 points a year and from AVUS about +0.12.
- US momentum averaged 0.06% a month from July 2002 to October 2026, and
  developed ex-US momentum 0.59%.

Not seen: loadings for AVDE, AVGE, DFQTX, DFIEX or DISVX; any swap's interval,
tracking error or history; any size from the rule below.

## Data

- Ken French US five factors (2x3) and momentum, Developed ex US five factors
  and momentum, Developed five factors and momentum: the files already committed
  in this repository, built from the 202610 databases.
- Monthly total returns from Yahoo Finance adjusted closes at month end.
- Expense ratios: current net ratios from prospectuses, in `data/fees.json` with
  sources.

| Role | US | Developed ex-US |
|---|---|---|
| Momentum ETF | VFMO, MTUM, QMOM | IMTM, IMOM |
| Avantis core / small value | AVUS / AVUV | AVDE / AVDV |
| Dimensional core / small value | DFQTX / DFSVX | DFIEX / DISVX |
| Broad index | VTI | VXUS |

Dimensional's older mutual funds are used for their longer history.

Main window: 2019-10 to 2026-10 (85 months), set by the Avantis funds, the same
for every fund. AVGE (from 2022-10) and AVGV (from 2023-07) are single-fund
portfolios on Developed factors, reported and labeled short. They do not set the
headline.

## Validation gate

Before new results are read, the script must reproduce the published loadings of
AVUV, AVDV, MTUM and IMTM in `engineer-investor-factor-model` over the same
windows, within 0.002 (Yahoo revises adjusted prices slightly).

## Portfolios

Four-fund mixes, one per sponsor: 60% US and 40% international, each split 70%
core and 30% small value (42 / 18 / 28 / 12). The benchmark is 60% VTI and 40%
VXUS.

A sleeve of size `w` holds 60% in the US momentum ETF and 40% in the
international one. It is paid for, within each region, in one of three ways:

- **core**: from the core fund (up to w = 70%);
- **small value**: from the small-value fund (up to w = 30%);
- **proportional**: from both in their starting proportions (up to w = 100%).

Sizes above 50% are not considered. The headline pair is VFMO and IMTM, the
broad, lowest-fee fund in each region. All six pairs are reported, and so is a
sleeve held only in the US fund.

## Loadings

Each fund minus its region's broad index is regressed on that region's six
factors with Newey-West (6 lag) standard errors. A swap's change in loadings is
the regression of the swap itself (momentum ETF minus the fund sold), which
carries the correct interval.

## Expected return

For each fund, relative to its broad index:

    expected = (size, value, profitability, investment loadings) x half their long-run averages
             + momentum loading x the momentum premium being considered
             - the fee difference
             + shrunken past surprise

- Long-run averages: July 1963 to October 2026 in the US; November 1990 to
  October 2026 in developed markets outside the US.
- Momentum premium considered: zero, the average since July 2002, one quarter,
  one half, and the full long-run average. One quarter is "equal odds of half
  and zero".
- The market term is left out of the base case, because more market exposure can
  be had by owning more stock. Results with it are reported.
- Past surprise: the fund's own-history alpha against its broad index, with the
  fee difference added back so fees are not counted twice, multiplied by
  1 / (1 + se^2), se in points a year. That is the posterior mean for a fund
  whose true surprise is drawn from a normal distribution with mean zero and a
  standard deviation of one point a year. It applies to every fund, bought or
  sold. Two variants are reported: no surprise, and momentum funds' surprise
  counted in full.

## Risk

Tracking error is measured against the 60/40 index benchmark. The covariance of
the funds' index-relative returns is B F B' + E: B the loadings, F the joint
covariance of the US and ex-US factors for November 1990 to October 2026, and E
the covariance of the residuals in the main window. The sample covariance of the
main window is a check.

## The sizing rule

The investor already accepts one active bet. The best size `w*` is the one that
gives the whole portfolio the most expected return over the index benchmark per
point of tracking error. At `w*`, the last dollar moved adds as much expected
return per point of added tracking error as the portfolio earns on average.

1. **Worth it at all.** If the sleeve's net expected gain at the half premium is
   not above zero, the size for that funding source is 0%.
2. **Suggested size.** `w*` at the quarter premium, rounded down to 5 points.
3. **Ceiling.** `w*` at the half premium, rounded down to 5 points, printed with
   what that size costs a year if momentum earns nothing.
4. **Recommended or optional.** Draw 10,000 versions of the inputs: fund months
   resampled in 12-month blocks, factor histories resampled in 12-month blocks,
   and surprises from their posterior. If the 25th to 75th percentile range of
   the quarter-premium `w*` includes 0%, the sleeve is called optional.
5. **Which fund to sell.** The source whose best size gives the higher expected
   return per point of tracking error at the quarter premium. If the two
   sponsors' mixes disagree, both answers are given.
6. **Which ETF.** One is named best only if the 95% range of its lead in
   expected return per point of tracking error, at the suggested size, excludes
   zero. Otherwise the choice is made on fee and number of holdings, and the
   guide says so.

If the two sponsors' mixes give different sizes, both are reported and the
headline uses the smaller.

## Also reported, outside the rule

- Break-even momentum premium for each swap.
- Size of QMOM (IMOM) that matches the momentum loading of 10% in VFMO (IMTM).
- What a 10% sleeve did in the main window and, with the Dimensional mix, since
  each momentum ETF launched: average, tracking error against the unchanged
  portfolio, worst 12, 36 and 60 months.
- The size that maximizes the Sharpe ratio, with the full historical market
  premium.

## Changes after this date

Any change to these rules after results exist is listed in the README under
"Deviations from the test plan", with the reason.
