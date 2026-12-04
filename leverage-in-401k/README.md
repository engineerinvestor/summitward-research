# leverage-in-401k

Supports https://summitward.com/learn/leverage-in-401k.

`analyze.py` (standard library only) computes, from figures typed in from
annual reports and issuer pages:

1. Each December distribution of RSSB, RSST and RSSY as a share of the
   following January 31 net asset value, split into non-qualified ordinary
   income, qualified dividends and long-term capital gain from the funds'
   tax notes and qualified-dividend designations, plus the issuer's estimated
   December 2026 distributions (counted as non-qualified ordinary income,
   the most they could cost).
2. The federal tax a taxable holder would have paid on each distribution at
   24% / 15% and at 40.8% / 23.8% (top bracket plus the 3.8% net investment
   income tax), with NTSX and VT as one-year comparisons.
3. The calculator presets: average yield and dollar-weighted character over
   each fund's record, rounded to the precision the calculator stores.
4. A modeled case: $40,000 in a stacked fund and $40,000 in VT, both earning
   7% a year before tax for 20 years, with one in the 401(k) and the other in
   a taxable account. Distributions are taxed yearly and reinvested; the
   remaining gain is taxed at the long-term rate at the end.

```bash
python3 analyze.py
```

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

## Figures the guide quotes

Average yearly tax cost as a share of the position, over each fund's record
including the 2026 estimate:

| Fund | 24% / 15% | 40.8% / 23.8% |
|---|---|---|
| RSSB | 0.27% | 0.45% |
| RSST | 0.42% | 0.71% (2.25% on the 2026 estimate alone) |
| RSSY | 0.20% | 0.34% |
| NTSX (FY Jun 2026) | 0.18% | 0.29% |
| VT (FY Oct 2025) | 0.29% | 0.47% |

Modeled case, VT in taxable and the stacked fund in the 401(k), against the
reverse (positive means that arrangement wins):

| Stacked fund | 24% / 15% | 40.8% / 23.8% |
|---|---|---|
| RSSB | +$137 | +$368 |
| RSST | +$2,863 | +$4,876 (9.4 bp a year on the combined $80,000) |
| RSSY | -$729 | -$928 |
| NTSX | -$1,454 | -$2,239 |

Records run two to four Decembers per fund, and capital-loss carryforwards
inside the funds have held down some distributions. Re-run after the final
2026 tax character is published in early 2027.
