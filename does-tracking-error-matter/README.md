# does-tracking-error-matter

Supports https://summitward.com/learn/does-tracking-error-matter.

`analyze.py` prints every Summitward-calculated figure in the guide and writes
`output/results.json`. It uses only the Python standard library:

```bash
python3 analyze.py > output/output.txt
```

- **A. Model.** A stock portfolio with beta 1 whose difference from the market
  is independent, zero-mean noise with annual standard deviation TE (its
  tracking error), held as a share w of wealth with the rest in cash. Risk
  aversion is implied by the stock share, gamma = ERP / (w sigma^2), with a 5%
  equity premium (an assumption) and 15.29% market volatility (Blitz, Hanauer
  and Lohre's cap-weighted universe). For the largest 20, 100 and 300 stocks
  (tracking error about 8%, 4% and 2%; the 4% and 2% are stated in the paper's
  text, the 8% is our reading of its Exhibit 1) it reports the change in
  mean-variance certainty-equivalent return at 100% and 60% stocks, the
  break-even return over the market, (ERP / 2)(TE / sigma)^2, the median
  growth lost, the 16th to 84th percentile of ending wealth relative to the
  market after 20 years, the chance of trailing, and the expected maximum
  relative drawdown of a driftless random walk, sqrt(pi / 2) TE sqrt(T)
  (Magdon-Ismail et al. 2004).
- **Paper footnotes 3 and 4**, restated in wealth terms: the paper's ±27%
  (6% x sqrt(20)) is a log figure, -23.5% to +30.8% in wealth, and its
  expected maximum relative drawdown of 0.336 in log terms is 28.6% of
  relative wealth.
- **Calculator test vectors** for `web/src/lib/tracking-error-cost-math.ts`
  in the Summitward app, pinned by its unit tests.
- **B. History.** Ken French's value-weighted U.S. small-value portfolio
  (SMALL HiBM in the 2x3 size and book-to-market sort) against the market
  (Mkt-RF + RF), and a 70% market / 30% small-value mix rebalanced monthly,
  July 1926 to September 2026 and from January 1990. For each: tracking error,
  active log return, information ratio, the three deepest relative drawdowns
  with the month each was regained, the longest stretch below a relative peak,
  distance from the March 2006 peak and the September 2020 trough at the end
  of the data, the share of rolling 10-year windows that ended behind the
  market, and the zero-drift expected maximum drawdown for comparison.
  Quarter-end relative wealth for the guide's chart is in `results.json`
  under `chart`.

Methods: active returns are monthly log differences; tracking error is the
standard deviation of those differences (n - 1 divisor) times sqrt(12);
drawdowns are measured on cumulative relative wealth and reported in simple
terms. Rolling 10-year windows start each month. Research portfolios carry no
fees, trading costs or taxes.

## Data

- Kenneth R. French,
  [Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html),
  files built from the 202609 CRSP database, downloaded 2026-12-08; used with
  attribution. Committed in `data/`: `F-F_Research_Data_Factors.csv` and
  `6_Portfolios_2x3.csv`. Since its January 2025 release the library uses
  CRSP's CIZ files, so figures can differ slightly from studies built on
  earlier releases.
- Blitz, D., M.X. Hanauer and H. Lohre, "(I Can't Get No) Diversification: Why
  Twenty Stocks Are Not Enough," working paper, November 2026,
  [SSRN 7771338](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7771338).
  Only the tracking errors and market volatility quoted above are used.
