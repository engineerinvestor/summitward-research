"""AQR time-series momentum factor before and after the Moskowitz-Ooi-Pedersen
(2012) sample and publication.

Data: AQR "Time Series Momentum: Factors, Monthly" (xlsx), downloaded on first
run into .cache/ and not redistributed (AQR's terms of use bar
redistribution). The file holds monthly excess returns of the long/short
TSMOM factor (12-month signal, 1-month hold) for all assets and by asset class.
AQR does not state in readable text whether the series is net of trading
costs; it is gross of management fees. Only summary statistics are published.

Windows:
  1985-01..2009-12  the paper's sample
  2010-01..latest   after the paper's sample
  2012-06..latest   after journal publication (JFE 104(2), May 2012)

Run: pip install numpy pandas openpyxl; python3 tsmom_prepost.py
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
URL = (
    "https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/"
    "Time-Series-Momentum-Factors-Monthly.xlsx"
)
UA = "Mozilla/5.0 (summitward-research script)"
FEE = 0.01  # illustrative annual fee haircut, close to today's 0.80-0.90% ETFs


def load() -> pd.DataFrame:
    CACHE.mkdir(exist_ok=True)
    f = CACHE / "tsmom.xlsx"
    if not f.exists():
        req = urllib.request.Request(URL, headers={"User-Agent": UA})
        f.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    raw = pd.read_excel(f, "TSMOM Factors", header=None)
    hdr = raw.index[raw[1].astype(str).str.strip().eq("TSMOM")][0]
    df = raw.iloc[hdr + 1 :].copy()
    df.columns = ["Date"] + [str(c).strip() for c in raw.iloc[hdr, 1:]]
    df = df[pd.to_datetime(df["Date"], errors="coerce").notna()]
    df["Date"] = pd.to_datetime(df["Date"])
    return df.set_index("Date").astype(float)


def stats(r: pd.Series, fee: float = 0.0) -> dict:
    r = r.dropna() - fee / 12
    yrs = len(r) / 12
    mu, vol = r.mean() * 12, r.std() * np.sqrt(12)
    sr = mu / vol
    return {
        "start": f"{r.index[0]:%Y-%m}",
        "end": f"{r.index[-1]:%Y-%m}",
        "years": round(yrs, 1),
        "mean": mu,
        "vol": vol,
        "sharpe": sr,
        # Lo (2002) IID standard error for a Sharpe ratio annualized from monthly
        # returns: sqrt((1 + S^2/24) / years), not the annual-data 1 + S^2/2.
        "se": float(np.sqrt((1 + sr**2 / 24) / yrs)),
    }


def main() -> None:
    df = load()
    print(
        f"AQR TSMOM factors {df.index[0]:%Y-%m}..{df.index[-1]:%Y-%m}; columns {list(df.columns)}"
    )
    windows = {
        "paper_sample_1985_2009": ("1985-01-01", "2009-12-31"),
        "after_sample_2010_on": ("2010-01-01", None),
        "after_publication_2012_06_on": ("2012-06-01", None),
        "2010_2021": ("2010-01-01", "2021-12-31"),
        "2022_on": ("2022-01-01", None),
        "full": ("1985-01-01", None),
    }
    out: dict = {
        "source_range": [f"{df.index[0]:%Y-%m}", f"{df.index[-1]:%Y-%m}"],
        "fee": FEE,
        "windows": {},
    }
    for col in df.columns:
        out["windows"][col] = {}
        print(f"\n{col}")
        for name, (s, e) in windows.items():
            g = stats(df[col].loc[s:e])
            n = stats(df[col].loc[s:e], FEE)
            out["windows"][col][name] = {"gross": g, "after_fee": n}
            print(
                f"  {name:30s} {g['start']}..{g['end']} mean {g['mean'] * 100:5.2f}% vol "
                f"{g['vol'] * 100:5.2f}% SR {g['sharpe']:5.2f} (SE {g['se']:.2f}); "
                f"after {FEE * 100:.0f}% fee SR {n['sharpe']:5.2f}"
            )
    a = out["windows"]["TSMOM"]
    pre = a["paper_sample_1985_2009"]["gross"]["mean"]
    post = a["after_publication_2012_06_on"]["gross"]["mean"]
    out["post_pub_decline_mean"] = 1 - post / pre
    print(
        f"\nTSMOM mean return after publication vs paper sample: {(1 - post / pre) * 100:.0f}% lower"
    )
    # AQR's terms bar redistributing its data: print calendar years, do not
    # write the series to the JSON.
    yr = (1 + df["TSMOM"]).groupby(df.index.year).prod() - 1
    print(
        "Calendar years 2008-2026:",
        {int(k): round(v * 100, 1) for k, v in yr.loc[2008:].items()},
    )
    (HERE / "tsmom_prepost.json").write_text(json.dumps(out, indent=2))
    print("Wrote tsmom_prepost.json")


if __name__ == "__main__":
    main()
