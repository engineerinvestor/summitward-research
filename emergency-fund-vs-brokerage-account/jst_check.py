"""The 12-month test in 16 countries, with annual data back to 1870.

Reads the Jordà-Schularick-Taylor Macrohistory Database, Release 6 (JSTdatasetR6.dta,
https://www.macrohistory.net/database/, CC BY-NC-SA 4.0), which is not copied here.
Annual total returns are spread evenly over each year's months, so a fall and rebound
inside one year does not show. Local stocks, local inflation.

Three results need care, and the script records why in `notes`:
- Germany's worst start (1924) comes from consumer prices rising 8.3 times that year while
  stocks rose 4%. The hyperinflation ended in November 1923, so this looks like yearly
  average prices set against year-end stock prices. The article uses starts from 1925.
- Portugal's returns for 1975 to 1977 are interpolated in the dataset. Share trading was
  suspended after the April 1974 revolution and came back in 1977, so the article gives no
  figure for it.
- Japan has no stock returns for 1946 and 1947, so starts that need them are not tested.

Needs pandas. Usage: python3 jst_check.py <path to JSTdatasetR6.dta>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from analyze import MAX_DELAY, growth, needed

HERE = Path(__file__).resolve().parent


def runs(df: pd.DataFrame) -> list[pd.DataFrame]:
    """Unbroken stretches of years."""
    gap = df.year.diff().fillna(1).ne(1).cumsum()
    return [g for _, g in df.groupby(gap)]


def worst(df: pd.DataFrame, out: int = 12) -> tuple[float, int]:
    best = (0.0, 0)
    for g in runs(df):
        r, yrs = [], []
        for y, x in zip(g.year, g.real):
            r += [(1 + x) ** (1 / 12) - 1] * 12
            yrs += [int(y)] * 12
        gr = growth(r)
        for s in range(len(r) - MAX_DELAY - out + 1):
            w = max(needed(gr, s, h, out) for h in range(MAX_DELAY + 1))
            best = max(best, (w, yrs[s]))
    return round(best[0], 1), best[1]


def kept(d: pd.DataFrame, country: str, first: int, last: int) -> float:
    """Real value left at the end of `last` from $1 at the start of `first`."""
    x = d[(d.country == country) & d.year.between(first, last)].real
    assert len(x) == last - first + 1
    return round(float((1 + x).prod()), 4)


def main() -> None:
    d = pd.read_stata(sys.argv[1])[
        ["year", "country", "eq_tr", "eq_tr_interp", "cpi"]
    ].sort_values(["country", "year"])
    d["real"] = (1 + d.eq_tr) / (d.cpi / d.groupby("country").cpi.shift(1)) - 1
    japan = d[(d.country == "Japan") & d.year.between(1940, 1955)]
    gaps = [int(y) for y in japan[japan.eq_tr.isna()].year]
    portugal = d[(d.country == "Portugal") & (d.eq_tr_interp == 1) & (d.year >= 1950)]
    filled = [int(y) for y in portugal.year]
    d = d.dropna(subset=["real"])
    rows = []
    for country, g in d.groupby("country"):
        a, b, c = worst(g[g.year >= 1950]), worst(g), worst(g[g.year >= 1925])
        rows.append(
            {
                "country": str(country),
                "since1950": a[0],
                "since1950Start": a[1],
                "all": b[0],
                "allStart": b[1],
                "since1925": c[0],
                "since1925Start": c[1],
                "firstYear": int(g.year.min()),
                "lastYear": int(g.year.max()),
            }
        )
    rows.sort(key=lambda r: -r["since1950"])
    (HERE / "output" / "jst.json").write_text(
        json.dumps(
            {
                "source": "Jordà-Schularick-Taylor Macrohistory Database, Release 6",
                "license": "CC BY-NC-SA 4.0",
                "notes": {
                    "Germany": "1924 looks like a hyperinflation timing error; use since1925",
                    "Portugal": {"interpolatedYears": filled},
                    "Japan": {"missingYears": gaps},
                },
                "kept1944to1945": {
                    c: kept(d, c, 1944, 1945) for c in ("Italy", "Japan")
                },
                "rows": rows,
            },
            indent=1,
            ensure_ascii=False,
        )
        + "\n"
    )
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
