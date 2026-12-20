# NYC taxi medallion sale prices, 2012-2026

An annual series of New York City yellow-cab medallion sale prices, built from
the Taxi & Limousine Commission's monthly medallion transfer reports.

## Source

- Index page: <https://www.nyc.gov/site/tlc/businesses/medallion-transfers.page>
- Reports: `https://www.nyc.gov/assets/tlc/downloads/excel/medallion_transfer_report/<file>`.
  File names vary in case and separator (`april_2014_medallion_transfers.pdf`,
  `April 2015_medallion_price_list.xlsx`, `march-2021-medallion-price-list.xls`,
  `sept_2024_medallion_price_list.xls`), so `fetch.py` scrapes the hrefs from
  the index page. `manifest.csv` records the URL, local file, size and SHA-256
  of every report.
- Formats: one-page PDFs for 2012-2014, single-sheet .xlsx for 2015 to
  January 2019, and from February 2019 cumulative .xls workbooks with one sheet
  per month back to November 2014.
- Each report lists, by medallion classification, the price of every asset
  sale and every stock transfer closed that month, with a free-text note
  ("Foreclosure", "Estate", "50%", "2 Medallions"). From March 2017 a
  "Number of Medallions" column is added. No report gives transfer dates,
  buyers, sellers or medallion numbers.

## Files

| File | What it is |
|---|---|
| `fetch.py` | Downloads every report into `raw/` (skips files already there) and writes `manifest.csv`. |
| `build.py` | Parses every report into `transfers.csv`, writes `annual.json` and `validation.txt`. Column mappings and exclusion rules are documented in its docstring. |
| `raw/` | Downloaded reports, named `YYYY-MM.<ext>`, plus `_page.html`. Untrusted input: read only. Not committed (114 MB); `fetch.py` re-downloads them and `manifest.csv` records each file's SHA-256. |
| `transfers.csv` | One row per reported transfer (7,657 rows). |
| `annual.json` | Annual series and sensitivities. |
| `validation.txt` | Category counts, cross-checks between overlapping reports, parser warnings. |

Reproduce (Python 3 with pandas, openpyxl, xlrd; `pdftotext` from poppler):

```
python3 -I fetch.py
python3 -I build.py
```

## Method

The main series is the median price per medallion of **full sales** in each
calendar year, with the 25th and 75th percentiles and the number of sales.
A full sale is an asset sale with a blank note (a medallion count such as
"2 Medallions" does not count as a note) and a price of at least $10,000 per
medallion. For a multi-medallion lot the reported price covers the whole lot,
so it is divided by the lot size; each lot is one observation.

Excluded, in this order (`transfer_category` in `transfers.csv`):

| Category | Rule | Rows |
|---|---|---:|
| `stock_transfer` | Any row in the Stock Transfers block (shares in a medallion-owning corporation, often a fraction) | 892 |
| `foreclosure` | Note contains "foreclos" | 3,659 |
| `bankruptcy` | Note contains "bankrupt" | 102 |
| `estate` | Note contains "estate" | 378 |
| `family` | Note contains "family" | 56 |
| `divorce` | Note contains "divorce" | 1 |
| `partial_interest` | Note gives a share below 100% ("50 percent", "SELLING 10%", "Half interest") | 29 |
| `restructuring` | Owner-entity change: "Individual to LLC", "Name Change", "Partnership Split", "FORMING CORP" | 173 |
| `other_noted` | Any other note: "DOF WAIVER", "Conditional Sale - 2 Med" | 7 |
| `zero_price` | $0 | 104 |
| `unknown_lot_size` | Corporate lot with no medallion count (Jun 2014) | 3 |
| `nominal_price` | Under $10,000 per medallion ($8,000, Mar 2013) | 1 |
| `full_sale` | Everything else | 2,252 |

Years are report years: no report carries a transfer date. Prices are nominal
dollars.

**Revisions.** Each cumulative workbook re-posts every earlier month, and TLC
sometimes edits them. The series uses the newest workbook's version of each
month it holds (January 2012, then November 2014 onward) and each month's own
report otherwise. Of 144 months that appear in both, 135 are identical; 9
differ (a $10,000 price corrected to $100,000 in June 2026; Foreclosure or
Estate notes added or removed in 2019-01, 2019-06, 2021-01, 2021-10, 2023-12,
2024-03, 2024-07; one $0 stock transfer dropped in 2023-01). Rebuilt from the
reports as first posted, the annual medians are the same in every year except
2019 ($140,000 instead of $138,750); see `sensitivity_first_published`.

## Result (build of 2026-12-20)

| Year | Median | n | P25 | P75 | Note |
|---|---:|---:|---:|---:|---|
| 2012 | $710,000 | 133 | $700,000 | $800,000 |  |
| 2013 | $980,000 | 77 | $875,000 | $1,025,000 |  |
| 2014 | $1,000,000 | 72 | $971,500 | $1,025,000 |  |
| 2015 | $802,500 | 14 | $734,375 | $875,000 |  |
| 2016 | $570,000 | 13 | $405,000 | $600,000 |  |
| 2017 | $230,000 | 45 | $180,000 | $399,291 |  |
| 2018 | $175,000 | 88 | $160,000 | $185,000 |  |
| 2019 | $138,750 | 124 | $125,000 | $173,125 |  |
| 2020 | $125,000 | 76 | $88,750 | $145,000 | 10 months (no April or May report) |
| 2021 | $85,000 | 221 | $75,000 | $105,000 |  |
| 2022 | $140,000 | 291 | $125,000 | $145,000 |  |
| 2023 | $125,000 | 292 | $120,000 | $135,000 |  |
| 2024 | $95,000 | 400 | $90,000 | $115,000 |  |
| 2025 | $105,000 | 240 | $95,000 | $115,000 |  |
| 2026 | $105,000 | 166 | $100,000 | $115,000 | 11 months (through November) |

Peak year 2014 at $1,000,000; latest complete year 2025 at $105,000, down
89.5%. The reports start in 2012, so the peak is the peak within this
coverage.

## Validation

- **PDF parser against TLC's own spreadsheets.** The newest workbook re-posts
  January 2012, November 2014 and December 2014, which also exist as PDFs. The
  PDF parse matches the spreadsheet in all three months on every
  (block, price, category) triple.
- **PDF column geometry.** In all 36 PDFs every asset-side price ends to the
  left of where every stock-side price starts in the `pdftotext -layout`
  output; `build.py` warns if this fails.
- **Spot check.** April 2014 independent unrestricted full sales:
  $1,050,000, $1,025,000, $1,024,000, $1,020,000, $1,010,000, $1,010,000,
  $1,000,000, $972,000.
- **Every month parsed.** 177 of 179 listed months produced rows; the two
  without data are April and May 2020, for which TLC posted a disclaimer and
  no report (the newest workbook has no sheets for them either). Parser
  warnings are listed in `validation.txt`; the only one is a row in
  October 2026 with a Foreclosure note and no price.

## Caveats

1. **Thin market.** Full sales number 13 to 14 a year in 2015-2016, so those
   medians rest on few trades. Most transfers in every year are not full
   sales (see the category table).
2. **Distressed sales dominate after 2017.** Foreclosure and bankruptcy sales
   are 44% to 83% of priced asset sales each year from 2018 on (4% in 2014).
   They are excluded from the main series. `sensitivity_incl_distressed` adds
   them back.
3. **Foreclosure prices at $200,000 in 2024-2026.** 736 of 1,314 foreclosure
   asset sales in 2024-2026 (56%) are recorded at exactly $200,000 per
   medallion, about twice the full-sale median. These look like loan
   balances rather than market prices; the reports do not say. They are
   excluded from the main series and push the distressed sensitivity series
   up (2025: $170,000 vs $105,000).
4. **Category change in March 2017.** Through February 2017 the reports split
   independent (individual) from corporate (minifleet) medallions. From March
   2017 they report only Wheelchair Accessible, Alternative Fuel and
   Unrestricted, with a lot-size column. The independent/corporate series in
   `by_class` therefore stops in 2016 (January and February 2017 had no full
   sales). Corporate medallions sold for more per medallion (2014 median
   $1,200,000 vs $1,000,000 for independent), so the pre-2017 overall median
   mostly reflects independent sales, which were 78% of full sales in
   2012-2016 (241 of 309).
5. **Unlabelled low prices.** Some asset sales with a blank note sit far below
   the month's other prices (January 2012 $446,636.67 against ~$700,000;
   March 2013 $111,536.75 against ~$900,000; several two-medallion lots after
   2017 priced at a single medallion's level). Their cents suggest loan
   balances or partial interests, but the report does not say, so they stay
   in. They move the 25th percentile more than the median.
6. **Lot size.** When no count is given, an independent or post-2017 row is
   taken as one medallion. Corporate rows with no count get no per-medallion
   price and are excluded.
7. **Index page defects.** February 2016 has no link, March 2016's link is
   broken, December 2021 is not listed and the 2023 "Jan" link points to the
   February file. `fetch.py` retrieved all four by trying the naming pattern
   used in neighbouring months (`source=guessed_url` in `manifest.csv`). The
   October 2015 file's title row reads "NOVEMBER 2015"; its contents differ
   from the November file, so it is treated as October.
8. **Lending.** The 2002-2014 run-up was partly driven by lending: the Times
   found that lenders and brokers pushed prices up with risky loans,
   including interest-only loans with balloon payments. Brian M. Rosenthal,
   "'They Were Conned': How Reckless Loans Devastated a Generation of Taxi
   Drivers," *The New York Times*, May 19, 2019
   (<https://www.nytimes.com/2019/05/19/nyregion/taxi-medallions.html>; the
   URL returned 403 to an automated check and should be confirmed by hand).
   Part of the peak price therefore reflects easy credit as well as
   capitalized regulatory rent.
