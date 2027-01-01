# 401k-wealth-tax

Supports https://summitward.com/learn/401k-wealth-tax.

```bash
pip install numpy pandas
python3 analyze.py                 # writes output/results.json
```

The Fed's files are downloaded to `cache/`, which is not committed.

## Question

If every 401(k)-type account and IRA paid 1% of its balance each year, which
households would pay, and how far would the bills differ among households with
the same net worth?

## Data

- 2025 Survey of Consumer Finances, summary extract and replicate weights,
  Federal Reserve Board. 4,360 households.
- Distributional Financial Accounts, Federal Reserve Board, third quarter of
  2026. Its defined benefit total ($18.6 trillion) is higher than table S.129.s of
  the Financial Accounts ($16.7 trillion). The guide uses S.129.s for both plan
  types; defined contribution plans are $14.3 trillion in both sources.

## Method

- Accounts are the survey's `RETQLIQ`: IRAs, Keogh plans and account-type
  pensions from current and past jobs. Traditional pensions are excluded.
- Groups are weighted percentiles of household net worth.
- Tax as a share of net worth is a group's total tax over its total net worth.
- Standard errors combine 999 replicate weights with the spread across the five
  implicates (variance + 1.2 x between-implicate variance).
- The same rates are also shown for households 65 and older, and as a share of
  usual income (`NORMINC`) by income group.
- `sameWealth` compares households with a net worth of $750,000 to $1.25 million
  (about 312 in the sample): the 10th to 90th percentile of the yearly bill, and
  the share with no account.
- Nobody changes behavior. Exemptions are per household.

## Checks

Ownership (54.9%), the median balance ($106,000) and the mean ($451,100) match
the Fed's published tables.

## Limits

The survey excludes the Forbes 400, and the top 0.1% group is small, so the
ratio between the middle and the top is imprecise (13.5, standard error 3.2).
