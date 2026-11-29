# tlt-vs-edv

Supports https://summitward.com/compare/tlt-vs-edv.

EDV's latest prospectus reports returns only through 2024, and TLT's through
2025. `analyze.py` computes both funds' ten-year total returns over the same
windows from dividend-adjusted Yahoo Finance prices, so the page can compare
them to the same end date. On each prospectus window the market-price figure
lands within 0.02 point of the fund's published NAV return (TLT -0.54% vs.
-0.55% for 2016-2025; EDV -2.36% vs. -2.34% for 2015-2024). Output as run on
November 29, 2026: `output/output.txt`. Needs pandas and yfinance.
