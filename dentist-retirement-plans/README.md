# Retirement plans for a dental practice

Code and data behind [Should a Dentist Who Owns a Practice Open a Solo
401(k)?](https://summitward.com/learn/dentist-retirement-plans).

Two scripts, standard library only:

```bash
python3 dentist-retirement-plans/filings.py   # downloads about 200 MB on the first run
python3 dentist-retirement-plans/analyze.py   # under a second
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

## `analyze.py`

Compares a SIMPLE IRA, SEP IRA, two safe harbor 401(k)s, flat profit sharing and new
comparability with investing the same after-tax cash in a taxable account. It writes
`output/analysis.json`. Results are the value to the owner of one year of contributions,
in today's after-tax dollars.

What it assumes:

- 7% return, of which 1.5% is dividends, for 20 years, with the same investments in both
  accounts.
- A full federal return with and without the plan: standard deduction, 2026 or 2027
  brackets, and the section 199A deduction for a specified service business.
- The owner's deferral is pre-tax or Roth, whichever is worth more. Employer money is
  pre-tax.
- Staff contributions are a full extra cost to the owner. The `offset` input lets part of
  them replace wages.
- $2,500 a year for 401(k) administration, none for a SEP or SIMPLE IRA.
- The section 45E startup and contribution credits, which end after year five.
- New comparability gives staff the smaller of 5% of pay or a third of the owner's
  profit-sharing rate, and at least 3%. The script does not run the nondiscrimination test.

What it leaves out: payroll tax, state tax in the guide's examples, related-employer and
coverage tests, C corporations, creditor protection, and the IRA deduction an owner may
lose by joining a plan. A sole proprietor's contribution limit is figured before the
plan's own staff cost.

The `calculator` section of the output is a set of test cases that the calculator on the
page has to reproduce.

This is an estimate for education. It is not tax or legal advice.
