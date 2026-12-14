# forward-pe-vs-cape

Supports https://summitward.com/learn/forward-pe-vs-cape.

`analyze.py` prints every number the guide attributes to our calculation:

1. CAPE divided by forward P/E, which equals forecast earnings per share divided
   by the 10-year average of real earnings per share. Today's value, the value
   implied by J.P. Morgan's 30-year averages (a ratio of two averages, not an
   average of the ratio), and the value at the nine highs and lows J.P. Morgan
   dates from 1997 to 2022. Shiller's CAPE uses the month's average price, so it
   is restated at J.P. Morgan's index level first; otherwise the prices would not
   cancel. Today's gap is split (in logs) into the usual lag of a 10-year average,
   reported trailing earnings above that usual level, the step from reported
   (GAAP) to analyst-basis trailing earnings, and forecast growth. The first two
   steps are shown on the median since 1881 and on the median since October 1996.
2. Trailing real earnings divided by their 10-year average, monthly since 1881.
3. What real earnings and real total returns did after each first crossing of 1.5
   (at least five years after the last reading above it), and of 1.4.
4. Real earnings growth over the five years after each December, for Decembers
   with the ratio at 1.4 or higher and for the rest, and R2 of later real
   earnings growth and real returns on the ratio and on CAPE. The ratio always
   uses CAPE's own 10-year average (the previous 120 months). Its R2 with
   five-year earnings growth is about 0.41, but only 0.05 when the ratio starts
   above its median, so most of the fit is rebounds from recessions. The split is
   repeated at cutoffs of 1.25, 1.3, 1.4 and 1.5, from 1881, 1926 and 1957, over
   3, 5 and 10 years.
   To see how often luck alone gives that split, 5,000 histories per setting are
   built from blocks of actual monthly changes, so that no jump or drop has a
   lasting tendency to reverse. Their average gap in the share of later declines
   is 1 to 3 points, against 20 in the record, and 12% to 14% of them show a gap
   at least that large. This is a benchmark for luck only. Today's earnings sit in
   both the ratio and the base for later growth, so temporary spikes would widen
   the split too, and the histories leave those out.
5. Correlation of the ratio with later value (HML) and profitability (RMW)
   premiums since 1963.
6. The P/E at six views of sustainable earnings.
7. Real growth in reported earnings per share since 1881, 1957 and 1996, and the
   growth a 2.5%, 4%, 5% or 6% real return needs at an unchanged P/E, given the
   dividend yield. All three windows end at September 2026, when earnings were
   unusually high.

Windows overlap, so the number of independent observations is far below the
number of rows. Reported (GAAP) earnings include the 2001-02 and 2008-09
write-downs. The latest quarters of earnings in Shiller's file are estimates
until companies finish reporting.

## Data

- `data/shiller_monthly.csv`: Robert Shiller's `ie_data.xls` from
  https://shillerdata.com, read December 13, 2026. December 2026 uses the
  December 3 close, and the file labels its last CPI values as estimates.
- `data/french_monthly.csv`: Fama-French five factors, monthly, from Kenneth
  French's data library, read December 13, 2026 (through October 2026).
- Constants at the top of `analyze.py`: FactSet Earnings Insight (December 11,
  2026), J.P. Morgan Guide to the Markets (4Q 2026), Goldman Sachs (September 17,
  2026) and Treasury's par real yield curve (December 11, 2026).

`fetch_data.py` rebuilds both CSVs and needs pandas and xlrd. `analyze.py` needs
only the standard library:

```bash
python3 analyze.py > output/analyze.txt
```
