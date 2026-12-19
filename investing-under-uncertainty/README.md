# investing-under-uncertainty

Supports https://summitward.com/learn/investing-under-uncertainty.

`analyze.py` prints every number the guide attributes to our calculation:

1. What perfect knowledge of the economy was worth, 1948-2025. An investor holds
   the US stock market when the news is good and one-month T-bills otherwise,
   knowing (a) whether the year's real GDP growth falls in the slower half or the
   slowest quarter of all 78 years, (b) the exact NBER recession months, or (c)
   whether stocks will beat bills that year. Each is compared with holding stocks
   throughout, before tax and after tax. Checks: other cutoffs, the best cutoff in
   hindsight, each half of the sample, random schedules with the same number of
   years in stocks, growth measured by year averages instead of fourth quarter to
   fourth quarter, counting each peak month as part of the recession, buying back
   up to nine months before each recession ends, and knowing growth for this year
   and the next.
2. How much of the variation in yearly stock returns is explained by GDP growth
   this year, this year and next, and a wider set of variables.
3. Real return by decade for six S&P 500 / 10-year Treasury mixes, the gap to each
   decade's best mix, and how the smallest worst gap moves when the decades start
   in other years.
4. The worked example in the guide's calculator, solved independently of the
   site's TypeScript.
5. What each firm's forecast would turn $100,000 into over ten years.
6. The deepest month-end falls in the US market since 1948.

## Assumptions to know about

- GDP is the current revised series, and the cutoffs use the whole sample. Nobody
  had either at the time, so both flatter the forecaster.
- Taxes: 15% on gains and dividends, 24% on bill interest, losses deductible in
  full at 15%, everything sold at the end. Dividend yields are Shiller's. State
  tax and trading costs are left out.
- GDP growth is fourth quarter over fourth quarter unless the output says otherwise.
- A recession runs from the month after the NBER peak through the trough month.

## Data

- `data/F-F_Research_Data_Factors.csv`: monthly US market excess return and
  one-month bill, Kenneth R. French Data Library.
- `data/gdp.csv`: quarterly real GDP, Bureau of Economic Analysis.
- `data/damodaran_returns.json`: annual S&P 500, 10-year Treasury, T-bill and
  inflation series, Aswath Damodaran, NYU Stern.
- `data/shiller_annual.json`: S&P Composite dividend yield and earnings, Robert
  Shiller.
- Firm forecasts are typed into `analyze.py` with the page each came from. All
  were read on December 18, 2026.

## Run

```bash
pip install numpy
python3 analyze.py            # print
python3 analyze.py --write    # also write output/investing-under-uncertainty.json
```

The JSON is identical to `web/src/data/investing-under-uncertainty.json` in the
site repo. `output/analyze.txt` is the printed output.
