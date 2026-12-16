# Engineer Investor Factor Model v0: test plan

Written 2026-12-15, before any spanning regression on the candidates below was
run. The commit that adds this file comes before the commit that adds
`analyze.py` output, so the order is checkable in the git history.

## The question

Ten candidate equity factors were proposed for an Engineer Investor Factor
Model (EIFM). For each one with a free return series: does it add return that
the Fama-French six factors and the Hou-Xue-Zhang q5 model do not already
explain, after its original sample and after publication, and outside the US?

EIFM v0 is the baseline model plus every candidate whose verdict is "adds".
If none adds, v0 is the baseline and that is the result.

## What was seen before these rules were written

These rules limit researcher choices; they are not blind. Before writing
them:

- The author knew the published literature, including the Hou, Xue and Zhang
  (2020) replication results for most candidates.
- A scoping pass on 2026-12-15 computed, from the free files, raw mean
  long-short returns with plain t-statistics for most candidates in some
  sub-periods (OSAP, JKP, global-q, Eisfeldt-Kim-Papanikolaou), and a
  four-factor alpha of the Pástor-Stambaugh traded factor for 1968-1999 and
  2004-2025. It showed, for example, expected growth near zero after 2018,
  residual momentum flat in the US after 2010 but positive outside the US,
  and net share issuance still positive after publication.
- The same pass regressed MTUM and IMTM on Ken French factors (momentum
  loading about +0.45 and profitability loading about -0.27 for MTUM).

No regression of any candidate on FF6 or q5 was run before this file.

## Baseline model

FF6: Ken French US `Mkt-RF`, `SMB`, `HML`, `RMW`, `CMA` (five-factor 2x3
file) and `Mom`. FF6 is the baseline because French publishes the same six
factors for developed and emerging markets, which a global model needs.
Cross-check: q5 (`R_MKT`, `R_ME`, `R_IA`, `R_ROE`, `R_EG`) from global-q;
for the expected-growth candidate, which is a q5 factor, the cross-check is
q4. Also reported for context: CAPM, FF3 (French three-factor file) and FF5.

## Candidates and series

| # | Candidate | Primary US series | Global series (JKP) |
|---|---|---|---|
| 1 | Innovative efficiency | OSAP `CitationsRD`, original-paper long-short (no decile sort exists) | none |
| 2 | Intangible value | `hml_int_t100` from github.com/edwardtkim/intangiblevalue | none |
| 3 | Expected growth | global-q `R_EG` | none |
| 4 | Customer momentum | OSAP `CustomerMomentum` | none |
| 5 | Residual momentum | OSAP `ResidualMomentum` | `resff3_12_1` |
| 6 | Net share issuance | OSAP `ShareIss1Y` | `chcsho_12m` |
| 7 | Equity duration | OSAP `EquityDuration` | `eq_dur` |
| 8 | Debt refinancing | none (untested) | none |
| 9 | MAX (lottery) | OSAP `MaxRet` | `rmax1_21d` |
| 10 | Liquidity risk | Pástor traded factor `LIQ_V` (column 4) | none |

OSAP series come from the October 2026 release. "Primary" for OSAP signals
means the value-weighted decile file (`PredictorAltPorts_DecilesVW`), decile
10 minus decile 1. OSAP signs each signal so decile 10 is the leg the
original paper predicts will earn more. A month is dropped when either leg
holds fewer than 10 stocks. Value weighting is primary because a long-only
investor holds value-weighted exposure; equal-weighted original-paper
constructions are dominated by small stocks.

Robustness rows, reported but never used for a verdict: the original-paper
long-short series (`PredictorLSretWide`); Newey-West with 12 lags; OSAP
`CompEquIss` for net issuance; Ken French "Portfolios Formed on Net Share
Issues" (lowest minus highest value-weighted decile) for net issuance; OSAP
`BetaLiquidityPS` VW deciles for liquidity; JKP `netis_at` for ex-US
issuance.

## Windows

Monthly. Full window: from the later of 1967-01 and the series start, to the
series end (2025-12 for every series except intangible value, which ends
2023-03). 1967-01 is the first month of q5, so FF6 and q5 use the same months.

Splits, from OSAP SignalDoc's `SampleEndYear` and `Year` for OSAP signals:

- post-sample: January after the original sample's last year, to the end;
- post-publication: January after the publication year, to the end.

Non-OSAP series: expected growth, sample end 2018 and publication 2021
(Review of Finance 25(1)); liquidity, OSAP's `BetaLiquidityPS` record
(sample end 1999, publication 2003); intangible value, publication 2022
(Critical Finance Review 11(2)), with the paper's sample end not verified, so
the split uses the working paper's release (NBER w28056, November 2020): the
window 2020-12 to 2023-03 is reported and labeled too short for inference.

## Statistics

OLS with Newey-West (Bartlett, 6 lags) standard errors. Alpha is 12 times
the monthly intercept. The raw premium is the mean long-short return with a
Newey-West t-statistic.

## Out-of-region test

For candidates with a JKP characteristic: the JKP `world_ex_us` factor
(`vw_cap`, all stocks), regressed on six JKP controls from the same region
and construction: `mkt`, `market_equity`, `be_me`, `ope_be`, `at_gr1` and
`ret_12_1`, the JKP versions of the FF6 characteristics. JKP signs as
published. Window: series start to 2025-12. `developed` and `emerging`
results are reported and not used for the verdict.

JKP data is licensed CC BY-NC 4.0. JKP-derived results stay in this
repository unless the maintainers allow other use.

## Verdicts

Let A be the full-window FF6 alpha t-statistic, Q the q5 (or q4) alpha
t-statistic, P the post-publication FF6 alpha, R the full-window raw-premium
t-statistic, and G the ex-US alpha t-statistic. Applied in order:

1. No free series: **untested**.
2. A >= 3.0, Q >= 3.0, P > 0, and G >= 2.0 with A and G of the same sign:
   **adds**. If the first three hold and there is no global series:
   **watch list (US only)**.
3. A >= 2.0 or Q >= 2.0, and P > 0: **watch list**.
4. A >= 2.0 or Q >= 2.0, and P <= 0: **decayed**.
5. R >= 2.0 with A and Q below 2.0: **redundant**. Name the baseline factor
   with the largest t-statistic in the FF6 regression.
6. Otherwise: **fails**.

The 3.0 bar follows Harvey, Liu and Zhu (2016). With nine tested candidates
it is also stricter than a Bonferroni correction at 5% (about 2.77).

## Implementation descriptors

Reported for each tested candidate; not part of the verdict: rebalancing
period (SignalDoc `Portfolio Period`); the FF6 alpha of the long leg alone
(decile 10 minus the risk-free rate) and of the short leg alone (risk-free
rate minus decile 1), so a long-only reader can see which side earned it;
and whether a low-cost fund targets the characteristic.

## Momentum sleeve test

One of the proposals was to add 12% MTUM and 8% IMTM to the existing
Engineer Investor portfolio (36% VTI, 24% VXUS, 40% AVGV).

- The swap: take 12 points from VTI and 8 from VXUS, so AVGV stays at 40%:
  S = 0.12 (MTUM - VTI) + 0.08 (IMTM - VXUS), monthly returns from Yahoo
  Finance adjusted closes, 2015-02 (IMTM's first full month) to 2026-10 (the
  last month of French data).
- Regress S on Ken French Developed five factors plus WML. Report the change
  in each loading with a 95% interval, and the implied change in expected
  return at 100%, 50% and 0% of the Developed factor means for 1990-11 to
  2026-10, against the added expense ratio at current fees.
- Robustness: the two legs separately on their own region's factors.
- Context only: MTUM and IMTM over their own histories; the current portfolio
  over AVGV's history (from 2023-07), labeled imprecise.

The write-up recommends adding a momentum sleeve only if both hold: the
lower 95% bound of the WML change is above zero, and the implied return
change at 50% of historical premiums exceeds the added fee. Otherwise it
reports the result and recommends no change.

## Changes after this date

Any change to these rules after results exist is listed in the README under
"Deviations from the test plan", with the reason.
