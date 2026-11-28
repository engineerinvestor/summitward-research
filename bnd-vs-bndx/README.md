# bnd-vs-bndx

Supports https://summitward.com/compare/bnd-vs-bndx.

`analyze.py` downloads BND, BNDX and VT prices from Yahoo Finance (yfinance),
computes monthly market-price total returns from July 2013 to September 2026,
and prints the BND-BNDX correlation, each fund's correlation with global
stocks (VT), and the return, volatility and maximum drawdown of BND, BNDX and
70/30 and 50/50 mixes rebalanced monthly, plus an 80% VT / 20% bond
portfolio with and without a third of the bonds in BNDX. Output as run on November 28, 2026:
`output/output.txt`. Needs numpy, pandas and yfinance; rerunning later adds
months only if `END` is changed.
