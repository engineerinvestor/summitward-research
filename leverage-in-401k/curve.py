"""How steep the Treasury curve was over the issuer's RSSB backtest, and how
steep it is now. Supports https://summitward.com/learn/leverage-in-401k

A Treasury futures overlay earns roughly the curve's slope (yield over the
T-bill financing rate) plus or minus price changes, so the backtest's edge over
cash depends on the slope it happened to see.

History: Federal Reserve H.15 monthly constant-maturity yields (10-year and
3-month), read from the DBnomics mirror because FRED refuses automated
requests. Today: Treasury's daily par yield curve CSV, the source of those
constant-maturity yields. Standard library only; writes curve.json.

    python3 curve.py [--start 2003-01] [--end 2024-12] [--date 12/03/2026]
"""

import argparse
import csv
import io
import json
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DBNOMICS = "https://api.db.nomics.world/v22/series/FED/H15/{}?observations=1&format=json"
SERIES = {"10y": "RIFLGFCY10_N.M", "3m": "RIFLGFCM03_N.M"}
TREASURY = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve"
    "&field_tdr_date_value={year}&page&_format=csv"
)
UA = {"User-Agent": "Mozilla/5.0 (research script)"}


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def monthly(series_code: str) -> dict[str, float]:
    doc = json.loads(fetch(DBNOMICS.format(series_code)))["series"]["docs"][0]
    # Periods are month-end dates (YYYY-MM-DD); key by YYYY-MM.
    return {
        p[:7]: float(v)
        for p, v in zip(doc["period"], doc["value"], strict=True)
        if isinstance(v, int | float)
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2003-01", help="first month of the backtest")
    ap.add_argument("--end", default="2024-12", help="last month of the backtest")
    ap.add_argument("--date", default="12/03/2026", help="Treasury curve date, MM/DD/YYYY")
    args = ap.parse_args()

    y10, y3m = monthly(SERIES["10y"]), monthly(SERIES["3m"])
    months = sorted(m for m in y3m if args.start <= m <= args.end and m in y10)
    slope = [y10[m] - y3m[m] for m in months]
    before = f"{int(args.start[:4]) - 1}-12"

    rows = list(csv.DictReader(io.StringIO(fetch(TREASURY.format(year=args.date[-4:])).decode())))
    today = next(r for r in rows if r["Date"] == args.date)

    out = {
        "backtest_window": [months[0], months[-1]],
        "months": len(months),
        "ten_year_month_before_window_pct": y10[before],
        "ten_year_last_month_pct": y10[months[-1]],
        "three_month_mean_pct": round(sum(y3m[m] for m in months) / len(months), 2),
        "months_three_month_under_0_25_pct": sum(y3m[m] < 0.25 for m in months),
        "slope_10y_minus_3m_mean_pts": round(sum(slope) / len(slope), 2),
        "today": {
            "date": args.date,
            "ten_year_pct": float(today["10 Yr"]),
            "three_month_pct": float(today["3 Mo"]),
            "slope_pts": round(float(today["10 Yr"]) - float(today["3 Mo"]), 2),
        },
        "sources": {
            "history": "Federal Reserve H.15 via DBnomics (FED/H15 "
            + ", ".join(SERIES.values())
            + "), monthly averages",
            "today": "U.S. Treasury daily par yield curve rates",
        },
    }
    (HERE / "curve.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
