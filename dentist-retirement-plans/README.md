# Retirement plans for a dental practice

Code and data behind [Should a Dentist Who Owns a Practice Open a Solo
401(k)?](https://summitward.com/learn/dentist-retirement-plans).

Two scripts and a set of checks, standard library only:

```bash
python3 dentist-retirement-plans/filings.py   # downloads about 200 MB on the first run
python3 dentist-retirement-plans/analyze.py   # under a second
python3 -m unittest discover -s dentist-retirement-plans
```

## `filings.py`

Counts dental practices' plans in the Labor Department's 2025 Form 5500-SF and Form 5500
files (posted December 1, 2026) and writes `output/filings.json`. Downloads go to
`.cache/`, which is not committed. The output has counts, shares and quartiles, and no
sponsor names.

- Dental means the sponsor reported business code 621210.
- Safe harbor is line 14b of the 2025 Form 5500-SF, "design-based safe harbor method".
- Weighted means feature code 2A: employer contributions that year were allocated by age,
  service, new comparability or a similar method.
- Cash balance is code 1C. Frozen plans carry code 1I.
- The 2025 file is not final. SEP and SIMPLE IRAs do not file, owner-only plans file Form
  5500-EZ, and employers choose their own codes.
- The Labor Department replaces its "Latest" files. `output/filings.json` records the
  SHA-256 of the two used here.

## `analyze.py`

Compares two SIMPLE IRAs (3% match, or 2% to everyone), a SEP IRA, two safe harbor 401(k)s,
flat profit sharing and new comparability with having no plan. It writes
`output/analysis.json`. Results are the value to the owner of one year of contributions, in
today's after-tax dollars.

Both households save the same cash. With no plan, a couple funds the best IRAs it can and
invests the rest in a taxable account. With a plan, it funds the IRAs it is still allowed.

What it assumes:

- 7% return, of which 1.5% is dividends, for 20 years, with the same investments in every
  account.
- A simplified federal return with and without the plan: standard deduction, 2026 or 2027
  brackets, and the section 199A deduction for a specified service business.
- Two IRAs for a couple, one for a single filer, funded to the limit either way. An IRA is
  deductible up to the income limits, which apply only if someone in the household has a plan
  at work. Above the Roth income limit the household uses a backdoor Roth, which needs no
  other pre-tax IRA money. A SEP or SIMPLE balance rules that out for the owner.
- The owner's deferral is pre-tax or Roth, whichever is worth more. Employer money is
  pre-tax. 401(k) catch-ups are Roth when W-2 pay is above the limit in IRC 414(v)(7).
- Staff contributions are a full extra cost to the owner. The `offset` input lets part of
  them replace wages.
- $2,500 a year for 401(k) administration, none for a SEP or SIMPLE IRA.
- The section 45E startup and contribution credits, which end after year five. They assume
  every employee earns the same. The $1,000 cap and the pay limit apply person by person, so
  uneven pay lowers them: see `uneven_credit` in the output.
- New comparability gives staff the smaller of 5% of pay or a third of the owner's
  profit-sharing rate, and at least 3%. The script does not run the nondiscrimination test.

What it leaves out: payroll tax, the alternative minimum tax, itemized deductions, the net
investment income tax inside the return, state tax in the guide's examples, related-employer
and coverage tests, C corporations and creditor protection. A sole proprietor's contribution
limit is figured before the plan's own staff cost.

`test_analyze.py` checks the matches, credits, catch-up rule and IRA limits against figures
worked out by hand. The `calculator` section of the output is a set of test cases that the
calculator on the page has to reproduce.

## Changes

- December 26, 2026, second version. IRAs became part of the comparison, and the 2% SIMPLE
  IRA was added. The first version got matches wrong when the owner saved less than about 9%
  of pay, which did not affect the published tables.
  `uneven_pay` and `saving_needed` show how the results change when staff pay differs and when
  the household saves less.

This is an estimate for education. It is not tax or legal advice.
