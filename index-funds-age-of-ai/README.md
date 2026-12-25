# Will index funds still work in the age of AI?

Code and data behind <https://summitward.com/learn/index-funds-age-of-ai>.

`analyze.py` works out:

1. **Technology against the market.** Ken French's HiTec portfolio (computers, software and
   electronic equipment) against his US market return, July 1926 to October 2026: selected
   periods, every 10- and 20-year window by starting month, tech's share of market value,
   and the most an all-tech portfolio could have gained on the market from each date (one
   divided by that share).
2. **The leading-industry rule.** Each month, buy whichever of 49 industries had the best
   return over the last 3, 5 or 10 years and hold it for 10. Five minimum sizes, from none
   to 5% of the market, make 15 versions. All 15 are in the output.
3. **Where wealth came from.** Counts, ranks and new listings from Hendrik Bessembinder's
   company-level wealth-creation files for 1926-2016, 2019, 2022, 2024 and 2025.
4. **Arithmetic.** The 100-stock example, the calculator's break-even odds, and simple
   sums on cited figures (IPO market values, a fund's premium to net asset value, the tax
   on switching).

## Assumptions

- Returns include dividends and leave out taxes, fees and trading costs.
- Windows overlap. The 965 twenty-year windows since 1926 contain only five that don't.
- The 1970-1989 period is the worst 20-year window for tech relative to the market. It was
  picked for that reason, and the guide says so.
- Bessembinder states wealth in end-of-period dollars, so the 2016 total is grown at the
  Treasury bill rate before it is subtracted from the 2025 total.
- "First listed" means a company's first month in the data. That counts spin-offs and
  re-registrations as new; the output shows the result without six large ones.
- The new-listing figures count returns after listing. Growth while a company was private is
  not in the data, so they say nothing about what index investors missed before an IPO.
- Each version of the leading-industry rule is reported next to the odds for a random pick
  from the same industries in the same months.
- "Cautious" means log utility (relative risk aversion of 1): halving wealth hurts as much
  as doubling it helps. "More cautious" means a relative risk aversion of 2: halving hurts
  twice as much as doubling helps.
- Averages and percentiles across windows are of ending wealth divided by the market's, so
  a few very large wins count in full.
- The market return includes the technology stocks it is compared with, and French's
  technology portfolio changes its members over time.
- The most an all-AI or all-tech portfolio can gain on the market (one divided by its
  share) assumes the same proportions as the fund, no trading, and a fund whose list of
  companies stays the same. Funds sell a little of everything to buy new listings, which
  can move the limit.
- The calculator's starting returns are placeholders chosen by us. They are not forecasts.
- The companies in the rank table were selected to show both kinds of leader.

## Data

| File | Source | In this repo |
|---|---|---|
| `data/*.csv` | [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html), October 2026 cut | Yes |
| `.cache/wc*.xlsx` | [Hendrik Bessembinder, Arizona State University](https://wpcarey.asu.edu/department-finance/faculty-research/do-stocks-outperform-treasury-bills) | No, downloaded by `fetch_data.py` |

Figures typed into `CALC`, `CITED` and `AI_SHARE` come from: Vanguard, "AI exposure is up.
Stock picking isn't why" (December 17, 2026) and "Anthropic's IPO puts index rules in the
spotlight"; Jay Ritter, "Initial Public Offerings: Updated Statistics", Table 4d (December
22, 2026); Destiny Tech100's May 2026 prospectus supplement and its November 16, 2026
results; and StockAnalysis for the December 24, 2026 price.

The 2016 wealth file stores 1926-1929 as 2026-2029, and the 2019 file ends in a Total row.
`wealth_file` handles both.

## Run

```bash
pip install numpy openpyxl
python3 fetch_data.py
python3 analyze.py --write
```
