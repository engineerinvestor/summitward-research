"""TLT and EDV ten-year returns to the same date, from market prices.

Supports https://summitward.com/compare/tlt-vs-edv.

EDV's latest prospectus (December 2025) reports average annual returns only
through December 31, 2024, while TLT's runs through December 31, 2025. To
compare the two over the same ten years, this script downloads daily
dividend-adjusted closes for both from Yahoo Finance (yfinance), takes
month-end values, and prints annualized ten-year total returns ending
December 2024 and December 2025. Each fund's prospectus window checks the
method against its NAV return: TLT -0.55% for 2016-2025 (prospectus dated
June 2026) and EDV -2.34% for 2015-2024 (prospectus dated December 2025).
Needs pandas and yfinance.
"""

import yfinance as yf

WINDOWS = [("2014-12-31", "2024-12-31"), ("2015-12-31", "2025-12-31")]


def main():
    px = yf.download(["TLT", "EDV"], start="2014-11-01", end="2026-01-15",
                     auto_adjust=True, progress=False)["Close"]
    me = px.resample("ME").last()
    print("Annualized 10-year total return from dividend-adjusted market prices")
    for start, end in WINDOWS:
        row = []
        for t in ["TLT", "EDV"]:
            r = (me.loc[end, t] / me.loc[start, t]) ** (1 / 10) - 1
            row.append(f"{t} {r * 100:+.2f}%")
        print(f"  {start[:4]}-12 to {end[:4]}-12: " + ", ".join(row))


if __name__ == "__main__":
    main()
