# Is nursing a surefire path to prosperity?

Code and results behind <https://summitward.com/learn/is-nursing-a-good-career-financially>.

`analyze.py` compares US registered nurses with electricians, high school graduates and
workers whose highest degree is a bachelor's: weekly pay since 1979, unemployment, pay by
age, personal net worth, and what a nursing bachelor's degree adds over an associate degree.

```bash
pip install numpy pandas
python3 analyze.py fetch      # downloads about 5 GB, keeps about 2 GB in .cache/
python3 analyze.py analyze    # writes output/career-pay.json
```

Every source is public and needs no account. The BLS API allows 25 requests a day without a
key. We hit that limit, so the results here use BLS directly for 1970 to 1979 and 2020 to 2026
and the copies of the same series at FRED and DBnomics for 1980 to 2019. Where both were
available, yearly averages agreed within 0.1%.

## Data

| Source | Years | Used for |
|---|---|---|
| Current Population Survey: NBER MORG extracts, then Census monthly files | 1979 to 2024; January 2025 to November 2026 | Full-time weekly pay, unemployment |
| American Community Survey 1-year public file | 2024 | Yearly pay by age |
| National Sample Survey of Registered Nurses (HRSA) | 2022 | First degree, degree premium, exits |
| Survey of Income and Program Participation | 2023 to 2025 files | Personal net worth |
| BLS public API | 1970 to 2026 | CPI, construction and private hourly pay |

## Method

- **Weekly pay.** Median usual weekly earnings of full-time wage and salary workers, using
  BLS's interpolation inside $50 intervals. The results are checked against the medians BLS
  publishes.
- **Bachelor's group.** People 25 and older whose highest degree is a bachelor's. It includes
  nurses in the weekly and net worth figures and leaves them out of the pay-by-age figures.
- **Pay by age.** People who worked at least 50 weeks and usually 35 hours or more.
- **Calculator pay** (`calculatorPay`). The pay-by-age medians in 2026 dollars. Associate-degree
  nurses get bachelor's-level nurse pay less the degree premium. Curves start at 22 for graduates
  and at 25 for electricians, because many younger electricians are still apprentices.
- **Degree premium.** A weighted regression of log pay on degree path, with experience, hours
  and state held equal. It is a comparison between groups and may include other differences.
- **Standard errors.** Replicate weights for the ACS (80), nurse survey (80) and SIPP (240,
  Fay's method). The weekly series uses a bootstrap.

## Limits

- Occupation codes changed in 1983, 2003, 2011 and 2020, and the education question changed in
  1992. Small jumps in those years mean little.
- Before 2011 the registered nurse code includes nurse practitioners and nurse anesthetists.
- No survey was taken in October 2025.
- The electrician sample is about 700 to 1,300 people a year, so single years move around.
- Each age group in the pay-by-age data is a different set of people. The lines don't follow
  anyone through a career.
- SIPP has 564 nurses, so the net worth figure is imprecise.
