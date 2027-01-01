# Adding a momentum ETF to an Avantis or Dimensional portfolio

Code and results behind <https://summitward.com/learn/momentum-etf-avantis-dimensional>.

The question: if all your stock funds are Avantis or Dimensional, how much should move into a
momentum ETF, and which fund should pay for it? The rules were written and pushed before any result
(`PREREGISTRATION.md`, commit 5917508).

```bash
pip install -r requirements.txt
python3 analyze.py            # about 10 seconds; writes output/results.json
python3 export_site_json.py   # writes output/site.json and output/model.json for the guide
```

`analyze.py` downloads month-end prices from Yahoo Finance and keeps them in `.cache/`, which is not
committed. It reads the Ken French factor files and the published loadings from
`../engineer-investor-factor-model`. Fees and their sources are in `data/fees.json`.
The guide's tables and tests read `site.json`; its calculator reads `model.json`.

## Results

Four-fund mixes, 60% US and 40% international, 70% core and 30% small value in each region. The
sleeve is 60% VFMO and 40% IMTM. Loadings and risk use October 2019 to October 2026 (85 months).

Size with the most expected return per point of tracking error against 60% VTI and 40% VXUS, when
core funds pay for the sleeve:

| Momentum earns | Avantis | Dimensional |
|---|---|---|
| nothing | 0% | 0% |
| a quarter of its long-run average (equal odds of half and zero) | 6.1% | 17.7% |
| its average since July 2002 (0.7% a year in the US, 7.1% elsewhere) | 19.4% | 34.6% |
| half | 23.2% | 38.1% |
| all | 50% (cap) | 50% (cap) |

| | Avantis | Dimensional |
|---|---|---|
| Suggested size (rule 2) | 5% | 15% |
| Ceiling (rule 3) | 20% | 35% |
| Middle half of 10,000 resampled sizes at the quarter premium (rule 4) | 0% to 21.4%: optional | 3.4% to 34.4% |
| Paid for by small value only (rule 1) | 0% | 0% |
| 10% sleeve, points a year at half / quarter / zero | +0.089 / +0.021 / -0.046 | +0.112 / +0.040 / -0.033 |

Small value alone is out because of rule 1: it lowers the expected return. On the ratio itself it
scores slightly better than core for Avantis (0.3215 against 0.3166 at the quarter premium), because
selling small value cuts tracking error.

Cross-check, the size with the highest Sharpe ratio at the quarter premium: 16.7% for Avantis and
31.5% for Dimensional from core funds, and 0% and 1.0% from small value.

The headline uses the smaller of the two, 5% with a 20% ceiling, as the plan requires.

Expected change from moving 10% of a portfolio, points a year, at half the long-run premiums and at
a zero momentum premium:

| Sold | Bought | Half | Zero | Momentum premium to break even |
|---|---|---|---|---|
| AVUS | VFMO | +0.13 | -0.01 | 0.2% |
| DFQTX | VFMO | +0.18 | +0.04 | below zero |
| AVUV | VFMO | -0.06 | -0.19 | 5.2% |
| DFSVX | VFMO | +0.04 | -0.11 | 2.7% |
| AVDE | IMTM | +0.03 | -0.11 | 3.0% |
| DFIEX | IMTM | +0.00 | -0.15 | 3.8% |
| AVDV | IMTM | -0.12 | -0.24 | 7.8% |
| DISVX | IMTM | -0.11 | -0.24 | 7.3% |

Correlations of returns relative to the index fund: VFMO with AVUV +0.37, QMOM with AVUV +0.21, MTUM
with AVUV -0.30, IMOM with AVDV +0.23, IMTM with AVDV -0.22.

Best sizes move a lot with the assumptions. `output/output.txt` has every variant. For the Avantis
mix, suggested size and ceiling:

| Variant | Suggested | Ceiling |
|---|---|---|
| Base | 5% | 20% |
| No past surprises | 5% | 30% |
| Value, size, profitability and investment at their full averages | 0% | 5% |
| The same four at a quarter | 20% | 50% |
| Sample covariance in place of the factor model | 25% | 50% |
| US sleeve only | 0% | 10% |
| International sleeve only | 10% | 25% |

## Deviations from the test plan

- **Rule 5 is a tie, and the guide recommends core funds.** Read literally, it picks "proportional" over "core" by 0.001 in expected return
  per point of tracking error for Avantis and less for Dimensional. The 95% range of that lead, added
  after the result was seen, runs from about -0.02 to +0.03. Core funds win on a different
  ground: that version raises the expected return, while the proportional one mostly lowers tracking error.
- **Rule 6 found no winner.** No other pair's lead over VFMO and IMTM, in either direction, is larger
  than chance explains, so the choice rests on fees and breadth, as the
  plan says.

Added after the results were seen:

- `international_only`, a sleeve held only in the international fund.
- `source_lead`, the resampled lead of core over proportional funding described above.

- `free_split`, the best US and international sleeves when the 60/40 split is dropped. At the quarter
  premium it puts 11.6% in IMTM and nothing in VFMO for Avantis, and 17.9% in VFMO and nothing in IMTM
  for Dimensional. The Avantis answer lowers the expected return by 0.04 points a year and wins by
  cutting tracking error. With past surprises removed, the Dimensional answer becomes 2.5% VFMO and
  13.6% IMTM. The guide keeps the simple split.

## Corrections

- **December 31, 2026: one-region sleeves could sell more than the mix held.** The largest sleeve was a
  fixed number for each funding source (70% from core, 30% from small value), which is right only when
  the sleeve is split 60/40 like the portfolio. An international-only sleeve can take at most 28% from
  core, and a US-only sleeve at most 18% from small value. The limit now comes from the weights held,
  and `analyze.py` stops if any fund would go below zero. Two results changed:
  - Avantis, international only, from core: ceiling 30% to 25% (best size at half 30.2% to 28.0%).
  - Dimensional, US only, from small value: ceiling 20% to 15% (22.9% to 18.0%).

  No 60/40 sleeve changed, so the headline, the resampled ranges and the calculator are the same. An
  outside reviewer found the first one.

## Inputs

`output/results.json` records the day prices were downloaded and a SHA-256 of each fund's monthly
returns (month and return to five decimals, one per line). The prices themselves are not republished here. Yahoo
revises them, so a checksum that differs explains a small gap from these results.

## Limits

- Seven years of fund data, and several funds changed during it. MTUM's index changed in 2020, and
  QMOM and IMOM moved to monthly trading in 2024.
- Past surprises add back today's fee differences. QMOM and IMOM charged more in the past, so their
  shortfalls are slightly overstated.
- Factor returns are before trading costs.
- DFIEX and DISVX are charged the fees of DFIC and DISV, the ETFs with the same strategies.
