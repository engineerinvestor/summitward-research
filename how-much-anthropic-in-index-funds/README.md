# How much Anthropic do you own through VOO, VTI and VT?

Code and data behind <https://summitward.com/learn/how-much-anthropic-in-index-funds>.

`analyze.py` works out the Anthropic behind $100,000 of VOO, VTI, VT, and a 60% VTI, 40%
VXUS mix, at December 24, 2026 closing prices. It counts shares the fund holds itself and
shares held by companies the fund owns.

```bash
python3 analyze.py            # print the tables
python3 analyze.py --write    # also write output/how-much-anthropic-in-index-funds.json
```

It needs Python 3.10 or later and nothing else.

## Method

For each fund and each company that owns Anthropic:

    fund's shares of the company / company's shares outstanding x company's Anthropic shares

That needs no price for the company. The result is priced at Anthropic's close and divided by
the fund's net assets on the same date.

## Assumptions

- Fund share counts are for November 30, 2026, the latest Vanguard had published. Fund assets
  are carried to December 24 with the ETF's price, which assumes new money bought everything
  in proportion.
- VT's index was due to add Anthropic after the close on December 18. VT is assumed to own the
  same share of Anthropic's float as it does of Microsoft, about 0.09%. The estimate is the
  midpoint of two counts of that float: the 980 million shares first offered and the 1.127
  billion finally sold.
- VTI's index completed a review on December 23, after the holdings used here. The result was
  not found. `ifFloatRises` in the output shows VTI if the index's float factor went from 15%
  to 20% of Class A shares, and VT if its index also counts the 315 million employee shares
  that were free to sell from the first trading day.
- Class N shares have no vote and the same economic rights as Class A. Both are valued at the
  Class A price.
- Stakes are valued before tax, with no discount.
- One level of ownership only. Anthropic held by a company that owns Amazon stock is not
  counted.
- The 847 million shares held by Anthropic's own subsidiary are left out of the company total.

## Data

| File | Contents | Source |
|---|---|---|
| `data/fund_holdings.csv` | Shares of each company held by each fund, November 30, 2026 | Vanguard holdings pages |
| `data/funds.csv` | Total net assets, November 30; ETF closing prices, November 30 and December 24 | Vanguard; Yahoo Finance |
| `data/stakes.csv` | Anthropic shares held by each company, and that company's shares outstanding | Source links in each row |

The `evidence` column in `stakes.csv`:

- `filing`: full share count printed in Anthropic's prospectus.
- `placement`: shares bought alongside the IPO, from the prospectus.
- `minimum`: the same, for companies known to have bought more earlier without saying how much.
- `derived`: a dollar value from the company's filing divided by a share price. Zoom uses the
  November 20 close of $88.91, Micron the December 3 close of $121.04, and Salesforce the $58.90
  paid in Anthropic's May 2026 round. Micron's filing does not name the investment.
- `press`: a count reported by Korean media from SK Telecom's half-year report.

Samsung, SK Hynix, Cisco and JPMorganChase have invested without giving amounts. They are
counted as zero.
