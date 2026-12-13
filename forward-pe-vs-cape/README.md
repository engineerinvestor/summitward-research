# forward-pe-vs-cape

Supports https://summitward.com/learn/forward-pe-vs-cape.

`analyze.py` prints every number the guide attributes to our calculation:

1. CAPE divided by forward P/E, which equals forecast earnings per share divided
   by the 10-year average of real earnings per share. Today's value, the value
   implied by J.P. Morgan's 30-year averages, and the March 2000 and October 2007
   peaks. Today's gap is split (in logs) into the usual lag of a 10-year average,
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
   above its median, so most of the fit is rebounds from recessions.
5. Correlation of the ratio with later value (HML) and profitability (RMW)
   premiums since 1963.
6. The P/E at six views of sustainable earnings.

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
python3 analyze.py
```
