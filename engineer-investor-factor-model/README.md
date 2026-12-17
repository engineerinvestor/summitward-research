# engineer-investor-factor-model

Supports https://summitward.com/learn/engineer-investor-factor-model.

Version 0 of the Engineer Investor Factor Model (EIFM): ten proposed equity
factors tested against the Fama-French six-factor model (FF6) and the
Hou-Xue-Zhang q5 model under rules written down first, in
[`PREREGISTRATION.md`](PREREGISTRATION.md). That file was committed before
`analyze.py` or `momentum_sleeve.py` was run; the git history shows the order.
The plan lists the scoping results already seen when it was written, including
a four-factor alpha of the liquidity factor for 2004-2025 and a regression of
MTUM and IMTM on Ken French's factors.

```bash
pip install -r requirements.txt   # the versions used for v0
python3 analyze.py           # the ten candidates      -> output/results.json, output/output.txt
python3 momentum_sleeve.py   # the momentum sleeve test -> output/momentum_sleeve.json, .txt
python3 export_site_json.py  # US-only slim file for the guide's explorer -> output/eifm-site.json
```

`eifm-site.json` leaves out every JKP-derived figure (see Data); the guide
copies it to `web/src/data/eifm-results.json`.

Both scripts are deterministic given the cached inputs: a second run from the
same `.cache/` reproduces `results.json` byte for byte. `output/SHA256SUMS`
lists the checksum of every input file used for v0, cached and committed;
upstream files are revised, so a fresh download may not match it. The git tag
`engineer-investor-factor-model-v0` marks the version the guide describes.

## Result

No candidate met every condition for "adds", so EIFM v0 is the FF6 baseline.
Verdicts, value-weighted US series, full window from 1967-01 (or the series
start) to 2025-12, alphas annualized with Newey-West (6 lag) t-statistics:

| Candidate | FF6 alpha | q5 alpha | Post-publication FF6 alpha | Verdict |
|---|---|---|---|---|
| Innovative efficiency | +0.62% (t 0.53) | -1.24% (t -1.16) | +0.73% (t 0.34), 2014-2025 | fails |
| Intangible value | +2.54% (t 4.27) | +2.31% (t 2.74) | +0.61% (t 0.17), 28 months after the working paper | watch list |
| Expected growth | +8.46% (t 10.22) | q4: +8.13% (t 9.62) | +0.77% (t 0.30), 2022-2025 | watch list (US only) |
| Customer momentum | +8.56% (t 2.50) | +7.03% (t 1.96) | +9.77% (t 2.19), 2009-2025 | watch list |
| Residual momentum | +2.07% (t 1.40) | +1.93% (t 0.82) | -2.54% (t -1.22), 2012-2025 | redundant (momentum) |
| Net share issuance | +5.17% (t 4.04) | +2.32% (t 1.63) | +7.38% (t 3.46), 2009-2025 | watch list |
| Equity duration | +5.44% (t 2.88) | +3.32% (t 1.45) | +7.03% (t 3.19), 2005-2025 | watch list |
| Debt refinancing | no free series | | | untested |
| MAX (lottery stocks) | +6.27% (t 2.81) | +5.28% (t 2.27) | +11.11% (t 4.36), 2012-2025 | watch list |
| Liquidity risk | +3.91% (t 2.14) | +4.87% (t 2.64) | -1.21% (t -0.37), 2004-2025 | decayed |

`output/output.txt` has every window, model and robustness row. Points the
table hides:

- **Construction matters.** Equity duration's FF6 alpha is +5.44% with
  value-weighted deciles and +0.40% (t 0.31) with the original paper's
  quintiles. Residual momentum's is +2.07% (t 1.40) value-weighted and +7.10%
  (t 6.40) with the original equal-weighted deciles, which small stocks
  dominate. Net share issuance holds up across OSAP's two issuance signals and
  Ken French's NI deciles (FF6 t 2.31 to 4.04).
- **Long leg against short leg.** For net share issuance, equity duration and
  MAX, almost all of the FF6 alpha comes from the short side (the heaviest
  issuers, the longest-duration stocks, the most lottery-like stocks). The
  long legs' alphas are +0.55%, +0.72% and -0.42%, none significant.
- **Outside the US** (JKP data, `world_ex_us`, JKP's own versions of the six
  factors as controls): residual momentum alpha +2.74% (t 4.96), the only
  candidate that is stronger abroad than in the US; net share issuance
  (`chcsho_12m`) +2.47% (t 1.91), but JKP's broader `netis_at` measure +4.67%
  (t 5.25); equity duration -0.22% (t -0.44); MAX +0.47% (t 0.37).

### Post hoc (added after the verdicts; changes none of them)

MAX loaded -0.57 on the market and +1.13 on profitability, the profile of a
low-risk bet, and FF6 has no low-risk factor. Adding AQR's US
betting-against-beta factor to FF6 for every tested candidate: MAX's alpha
falls to +4.42% (t 1.94) with a BAB loading of +0.44 (t 6.24). No other
candidate loads significantly on BAB over the full sample; after publication,
customer momentum loads -0.39 (t -2.84).

## Momentum sleeve test

Swapping 12 points of VTI for MTUM and 8 of VXUS for IMTM in the 36/24/40
VTI/VXUS/AVGV portfolio, February 2015 to October 2026 (141 months), Ken
French Developed factors:

- momentum (WML) loading +0.100 (95% interval +0.078 to +0.122); size -0.033
  (-0.061 to -0.005); value -0.012 (-0.049 to +0.025); profitability -0.042
  (-0.097 to +0.012);
- implied change in expected return at 100% / 50% / 0% of the 1990-11 to
  2026-10 Developed factor means: +0.51% / +0.25% / 0.00% a year, against an
  added expense ratio of 0.034%;
- alpha of the swap -0.22% a year (t -0.78); realized mean +0.20% a year;
  tracking error 1.45%.

By the rule in `PREREGISTRATION.md` (lower bound of the momentum change above
zero, and the implied change at 50% of historical premiums above the added
fee), the sleeve passes. The swap's own alpha, fees included, is about the
size of the implied gain at half premiums: if it continued, the gain at half
premiums would be +0.04% a year, and breaking even would take 43% of the
historical premiums instead of 7% for the fee alone. The alpha's 95% interval
runs from -0.77% to +0.33% a year, so the shortfall is not established either.

## Deviations from the test plan and clarifications

- Added one post hoc analysis (FF6 plus AQR BAB), described above. No rule or
  verdict changed.
- Departure in the write-up (2026-12-16, after the results and an outside
  review): `PREREGISTRATION.md` says a sleeve that passes the rule is
  recommended. The sleeve passed, and the guide reports that verdict, but the
  guide does not recommend it; it calls the sleeve optional and leaves the
  Engineer Investor portfolio at 36/24/40. Reason: the rule credited the funds
  with their full factor loadings and charged only the added expense ratio
  (0.034% a year). Over their own histories MTUM and IMTM earned 0.87% and
  1.14% a year less than their loadings predicted against VTI and VXUS, and
  the swap's alpha was -0.22% a year (fees included), which would cancel the
  half-premium gain if it continued. The rule should have charged an
  implementation shortfall; the next version's plan will. This makes the
  write-up more conservative than the plan; no number or verdict changed.
- Clarification: `PREREGISTRATION.md` did not say which split to use when a series has no
  verified original sample end; for intangible value only the
  post-publication split (from the November 2020 working paper) is run, as the
  plan's "Windows" section implies.

## Data

- Kenneth R. French,
  [Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html):
  US five factors (2x3), three factors, momentum, Portfolios Formed on Net
  Share Issues, and the Developed, Developed ex US five-factor and momentum
  files, all built from the 202610 CRSP or Bloomberg database (data through
  2026-10), downloaded 2026-12-15. Committed in `data/`, used with
  attribution.
- Kewei Hou, Haitao Mo, Chen Xue and Lu Zhang,
  [q-factors data library](https://global-q.org/factors.html),
  `q5_factors_monthly_2025.csv` (1967-01 to 2025-12). Downloaded to `.cache/`;
  not redistributed.
- Andrew Y. Chen and Tom Zimmermann,
  [Open Source Asset Pricing](https://www.openassetpricing.com/), October 2026
  release (data through 2025-12), CC BY 4.0: `PredictorAltPorts_DecilesVW`,
  `PredictorLSretWide` and `SignalDoc.csv`. Downloaded to `.cache/`.
- Andrea L. Eisfeldt, Edward T. Kim and Dimitris Papanikolaou,
  [intangible value data](https://github.com/edwardtkim/intangiblevalue),
  `output/int_factors.csv` column `hml_int_t100` (1975-01 to 2023-03). The
  repository has no license file; downloaded to `.cache/`, not redistributed.
- Lubos Pastor,
  [liquidity data](https://faculty.chicagobooth.edu/lubos-pastor/data),
  `liq_data_1962_2025.txt`, column 4 (traded factor, 1968-01 to 2025-12). The
  file notes that this traded factor sorts on historical liquidity betas,
  which is simpler than the original study's predicted betas.
- Theis Ingerslev Jensen, Bryan Kelly and Lasse Heje Pedersen,
  [Global Factor Data](https://jkpfactors.com/), monthly `vw_cap` factor
  returns for `world_ex_us`, `developed`, `emerging` and `usa` (data through
  2025-12), licensed
  [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Downloaded
  to `.cache/`; the JKP-derived figures in `output/` are for non-commercial
  research use under that license.
- AQR Capital Management,
  [Betting Against Beta: Equity Factors, Monthly](https://www.aqr.com/Insights/Datasets/Betting-Against-Beta-Equity-Factors-Monthly),
  USA column, through 2026-10. Not redistributed.
- Yahoo Finance adjusted closes via yfinance for VTI, VXUS, MTUM, IMTM, AVGV
  and AVGV's six underlying funds, resampled to month end. Not committed.

## Methods

OLS by numpy with Newey-West (Bartlett) standard errors, 6 lags (12 as a
robustness row). Alpha is 12 times the monthly intercept. OSAP value-weighted
long-short returns are decile 10 minus decile 1, where OSAP has signed each
signal so decile 10 is the leg the original paper expects to earn more; a
month is dropped when either leg holds fewer than 10 stocks (21 months for
customer momentum, 12 for equity duration). Customer momentum's legs hold a
median of 55 stocks, so its value-weighted returns are concentrated.

The OLS code was checked against the `beyond-fama-french` folder: run on that
folder's committed 202608-cut data, it reproduces its published RMW-on-q5,
CMA-on-q5 and R_EG-on-FF6 alphas and t-statistics to every printed digit. On
the 202610 cut used here, RMW on q5 is +0.10% a year (t 0.11), against +0.20%
(t 0.21) on the earlier cut; Ken French revises history with each update.

Every figure describes a named past window. None is a forecast.
