# mutual-fund-share-classes

Supports https://summitward.com/learn/mutual-fund-share-classes.

The Growth Fund of America (Capital Group / American Funds) sells one
portfolio in 18 share classes. This folder compares what an investor keeps in
Class A, Class C, F-2 with an outside advisory fee, and F-3, using the fee
table, Class A sales-charge schedule and Class C terms in the fund's
November 1, 2026 prospectus.

`data/fees.json` holds the figures copied from the SEC filings (URLs inside):
total annual operating expense and 12b-1 fee by class, the equity Class A
breakpoint schedule, the Class C 1% first-year sales charge and its conversion
to Class A after eight years, and the prospectus fee-table example.

`analyze.py` (Python standard library only) reads that file and prints:

1. Class C relative to Class A after a sale, by purchase amount and years
   held, at 4%, 7% and 10% returns before fees.
2. The first holding period at which Class A keeps at least as much as
   Class C, with and without the conversion.
3. What $10,000 and $100,000 keep in A, C, F-2 + 1% and F-3 at 7%.
4. A check against the prospectus example ($10,000 at 5%): the model's fee
   counting reproduces all 16 printed A, C, F-2 and F-3 figures to the dollar,
   and Class C's ten-year figure matches only with the year-eight conversion.

Conventions: one purchase; annual compounding at (1 + r - expense - outside
fee); Class C pays the Class A expense from year 9 (the model's stand-in for
conversion in the month of the eighth anniversary); the Class C charge
applies to a sale at the end of year 1; no taxes. Fees paid in section 4 are
counted the way the SEC example counts them (load, each year's expense on the
average of that year's starting and ending balance, and any deferred sales
charge).

```
python3 analyze.py
```

Output as run on November 28, 2026: `output/analyze.txt`.

Fees change with each annual prospectus (Capital Group files in late
October). Update `data/fees.json` and rerun.
