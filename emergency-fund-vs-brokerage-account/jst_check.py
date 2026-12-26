"""The 12-month test in 16 countries, with annual data back to 1870.

Reads the Jordà-Schularick-Taylor Macrohistory Database, Release 6 (JSTdatasetR6.dta,
https://www.macrohistory.net/database/, CC BY-NC-SA 4.0), which is not copied here.
Annual total returns are spread evenly over each year's months, so a fall and rebound
inside one year does not show. Local stocks, local inflation.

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


def main() -> None:
    d = pd.read_stata(sys.argv[1])[["year", "country", "eq_tr", "cpi"]].sort_values(
        ["country", "year"]
    )
    d["real"] = (1 + d.eq_tr) / (d.cpi / d.groupby("country").cpi.shift(1)) - 1
    d = d.dropna(subset=["real"])
    rows = []
    for country, g in d.groupby("country"):
        a, b = worst(g[g.year >= 1950]), worst(g)
        rows.append(
            {
                "country": str(country),
                "since1950": a[0],
                "since1950Start": a[1],
                "all": b[0],
                "allStart": b[1],
                "firstYear": int(g.year.min()),
                "lastYear": int(g.year.max()),
            }
        )
    rows.sort(key=lambda r: -r["since1950"])
    (HERE / "output" / "jst.json").write_text(
        json.dumps(
            {
                "source": "Jordà-Schularick-Taylor Macrohistory Database, Release 6",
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
