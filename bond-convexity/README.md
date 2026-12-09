# bond-convexity

Supports https://summitward.com/learn/bond-convexity.

`analyze.py` has two parts.

**Part A, bond math.** Exact repricing of fixed cash flows against the
duration-only and duration-plus-convexity estimates: 4% par bonds from 2 to 30
years, the error table for a 30-year bond, the semiannual 20-year example the
guide's calculator opens with, the yield move at which the convexity term
reaches half a percentage point, a 10-year zero bullet against a 50/50 barbell
of 2-year and 18-year zeros on a flat 4% curve, and an equal-duration mix of
GOVZ and T-bills against TLT built from iShares-published duration and
convexity.

**Part B, Federal Reserve curve data.** The Gurkaynak-Sack-Wright fitted
nominal Treasury curve (`feds200628.csv`, Federal Reserve Board). Zero prices
come from the published Nelson-Siegel-Svensson parameters (continuously
compounded); the script checks them against the published `SVENY` columns
first. It reports:

- the latest curve's zero yields and instantaneous forwards, and how often
  since 2007 the 25-year forward has sat below the 20-year forward;
- a duration-matched comparison of a 10-year zero (bullet) and 50/50 2-year
  and 18-year zeros (barbell), rebalanced at each year end, with each year's
  return gap split into roll-down (curve unchanged), the first-order effect of
  yield changes, and the second-order convexity term;
- the same for 1/19, 3/17 and 5/15 barbells, sub-periods, and monthly
  rebalancing;
- realized volatility of zero yields by maturity;
- the latest curve's one-year roll-down give-up for the barbell and the
  break-even yield volatility at which its extra convexity pays for it;
- whether a smaller starting give-up predicted a better year for the barbell.

The sample starts in 1982: GSW publish the 18-year point from July 1981, and
earlier long maturities are extrapolations. The last holding year runs to the
latest row in the file. These are synthetic zero-coupon positions priced off a
fitted curve, with no trading costs, taxes or bid-ask spreads. They are not
investable fund returns.

Standard library only. The GSW file (about 14 MB) downloads once into `.cache/`
(uncommitted); `--refresh` downloads it again. The script writes
`bond-convexity.json`, identical to `web/src/data/bond-convexity.json` in the
site repo.

```bash
python3 analyze.py
```

iShares figures (duration and convexity for SHY, IEF, AGG, MBB, TLT, GOVZ)
were read from the iShares product pages on 2026-12-08 and are typed into the
script. iShares does not state a scaling for convexity; the figures match
textbook convexity divided by 100 (a zero with GOVZ's 26.5-year modified
duration at a 5% yield has convexity of about 727; iShares reports 7.17).

Output quoted in the guide (run 2026-12-09, curve through 2026-12-04; full
printout in `output.txt`):

```
== B2. 10y zero bullet vs 50/50 2y + 18y zero barbell, rebalanced each year end
window      n  gap bp/yr  roll  first  conv  barbell won   t   sd
1982-2026   45     -68      -81    -8   +23   17 of 45  -2.00  229
1982-1989    8     +17      -36    -1   +43    5 of 8   +0.19  252
1990-2026   37     -87      -91    -9   +18   12 of 37  -2.36  224
2008-2026   19     -76      -99    -1   +28    7 of 19  -1.68  197

== B5. Latest curve (2026-12-04): one-year roll-down vs convexity value, 2/18 vs 10
one-year roll-down: bullet 5.54%, barbell 5.44%, give-up 10 bp
convexity gap (cc units) 64; break-even yield volatility 57 bp/yr

== B6. Did the starting roll-down give-up predict the year's gap?
median starting give-up 60 bp; years at or below it: mean gap -56 bp (won 9 of 23);
above it: -81 bp (won 8 of 22); correlation -0.24
```

The residual between the gap and the sum of its three parts is the cross term
between roll-down and yield changes; it averages a few basis points.
