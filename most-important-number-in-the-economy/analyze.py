"""How much does the 10-year Treasury yield tell you? Seven questions, seven numbers.

    python3 analyze.py            prints every figure the guide attributes to us
    python3 analyze.py --write    also writes most-important-number.json

Needs numpy and pandas. Rules fixed before the final run:

* The same numbers are tried on every question, and every result is kept.
* Mortgage question: 12-month change in the mortgage rate against the 12-month
  change in each number over the same 12 months. Every other question uses the
  number's level today against what happened next.
* Score: R2 of a one-variable regression on the full sample. The out-of-sample
  score is 1 - MSE(model) / MSE(average so far), forecasting from January 1985
  with an expanding window that only uses outcomes already known at the time.
  It uses today's revised GDP and treats each quarter's GDP as known at its end,
  so it is a little easier than real-time forecasting. It is not run for mortgages
  (a same-period comparison) or recessions.
* Recession question: months inside an NBER recession are dropped. The score is
  the share of (pre-recession, other) month pairs the number ranks correctly
  (AUC; 0.5 is a coin toss), in the direction theory expects.

The ROBUSTNESS section was added after publication, in response to review. It
reruns the scores on one common sample from 1973 (when the excess bond premium
starts), scores stock returns over Treasury bills, tries the 10-year minus past
inflation as an eighth number, and puts the 5- and 7-year yields on the mortgage
question. It changes none of the earlier figures.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
START, END = "1953-04", "2026-11"
OOS_START = "1985-01"

# NBER: first month after the peak through the trough month.
RECESSIONS = [
    ("1953-08", "1954-05"),
    ("1957-09", "1958-04"),
    ("1960-05", "1961-02"),
    ("1970-01", "1970-11"),
    ("1973-12", "1975-03"),
    ("1980-02", "1980-07"),
    ("1981-08", "1982-11"),
    ("1990-08", "1991-03"),
    ("2001-04", "2001-11"),
    ("2008-01", "2009-06"),
    ("2020-03", "2020-04"),
]

# key: (label, sign that points to a recession)
NUMBERS = {
    "y10": ("10-year Treasury yield", 1),
    "dy10": ("10-year yield, 12-month change", 1),
    "slope": ("10-year minus 3-month yield", -1),
    "funds": ("Fed funds rate", 1),
    "ebp": ("Excess bond premium", 1),
    "infl": ("Inflation, past 12 months", 1),
    "ey": ("CAPE earnings yield", -1),
}


def period(s: pd.Series | pd.DataFrame) -> pd.Series | pd.DataFrame:
    s.index = pd.PeriodIndex(s.index, freq="M")
    return s


def load() -> pd.DataFrame:
    d = period(pd.read_csv(DATA / "monthly.csv", index_col="month"))
    # October 2025 CPI was never collected; fill it on a constant growth rate.
    d["cpi"] = np.exp(np.log(d["cpi"]).interpolate(limit_area="inside"))
    disc = d["bill_discount"] / 100
    d["bill"] = 100 * 365 * disc / (360 - 91 * disc)  # bond-equivalent basis
    d["slope"] = d["y10"] - d["bill"]
    d["dy10"] = d["y10"].diff(12)
    d["infl"] = 100 * d["cpi"].pct_change(12, fill_method=None)
    d["ey"] = 100 / d["cape"]
    d = d.loc[START:END].copy()
    rec = pd.Series(0, index=d.index)
    for a, b in RECESSIONS:
        rec[a:b] = 1
    d["recession"] = rec
    return d


def treasury_fund(y: pd.Series) -> pd.Series:
    """Monthly total-return index: buy a 10-year par note, sell it a month later, repeat."""
    r = [1.0]
    v = (y / 100).to_numpy()
    for c, new in zip(v[:-1], v[1:], strict=True):
        n = 2 * (10 - 1 / 12)
        price = c / 2 * (1 - (1 + new / 2) ** -n) / (new / 2) + (1 + new / 2) ** -n
        r.append(r[-1] * (price + c / 12))
    return pd.Series(r, index=y.index)


def ahead(index: pd.Series, months: int) -> pd.Series:
    """Compound growth over the next `months`, in percent a year."""
    return 100 * ((index.shift(-months) / index) ** (12 / months) - 1)


def r2(x: pd.Series, y: pd.Series) -> tuple[float, int]:
    z = pd.concat([x, y], axis=1).dropna()
    return float(z.corr().iloc[0, 1] ** 2), len(z)


def oos(x: pd.Series, y: pd.Series, horizon: int, start: pd.Period, min_obs: int) -> tuple[float, int]:
    """Out-of-sample R2 and the year of the first forecast."""
    z = pd.concat([x, y], axis=1).dropna()
    z.columns = ["x", "y"]
    model, naive, first = [], [], None
    for t in z.loc[start:].index:
        past = z.loc[: t - horizon]
        if len(past) < min_obs:
            continue
        first = first or t.year
        b, a = np.polyfit(past["x"], past["y"], 1)
        model.append(z.at[t, "y"] - a - b * z.at[t, "x"])
        naive.append(z.at[t, "y"] - past["y"].mean())
    return float(1 - np.sum(np.square(model)) / np.sum(np.square(naive))), first


def auc(x: np.ndarray, y: np.ndarray) -> float:
    ranks = pd.Series(x).rank().to_numpy()
    n1 = y.sum()
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1)))


def robustness(d, q, gdp4, rec12, outcomes, horizon, scores) -> dict:
    """Checks added after review. Prints them and returns them for the JSON."""
    out: dict = {}
    keys = list(NUMBERS)
    sign = {k: s for k, (_, s) in NUMBERS.items()}

    def best(row: dict) -> str:
        return max(row, key=lambda k: row[k].get("auc", row[k].get("r2")))

    # 1. One sample for everyone: months where all seven numbers exist, from 1973.
    common: dict[str, dict] = {}
    start = pd.Period(OOS_START, "M")
    for name, y in outcomes.items():
        z = pd.concat([d[keys], y.rename("_y")], axis=1).loc["1973-01":].dropna()
        common[name] = {}
        for k in keys:
            v, n = r2(z[k], z["_y"])
            o, first = oos(z[k], z["_y"], horizon[name], start, 120)
            common[name][k] = {"r2": v, "n": n, "oos": o, "oosFrom": first}
    ch = {k: d[k].diff(12) for k in keys if k != "dy10"}
    z = pd.concat([pd.DataFrame(ch), d["mortgage"].diff(12).rename("_y")], axis=1)
    z = z.loc["1973-01":].dropna()
    common["mortgage"] = {k: {"r2": r2(z[k], z["_y"])[0], "n": len(z)} for k in ch}
    z = pd.concat([q[keys], gdp4.rename("_y")], axis=1).loc["1973Q1":].dropna()
    common["gdp4"] = {}
    for k in keys:
        o, first = oos(z[k], z["_y"], 4, pd.Period("1985Q1", "Q"), 40)
        common["gdp4"][k] = {"r2": r2(z[k], z["_y"])[0], "n": len(z), "oos": o, "oosFrom": first}
    z = pd.concat([d[keys] * pd.Series(sign), rec12.rename("_y")], axis=1).loc["1973-01":].dropna()
    common["recession"] = {
        k: {"auc": auc(z[k].to_numpy(), z["_y"].to_numpy()), "n": len(z)} for k in keys
    }
    print("\nROBUSTNESS 1: one common sample from 1973 (all seven numbers present)")
    winners = {}
    for name in scores:
        full, same = best(scores[name]), best(common[name])
        winners[name] = {"full": full, "common": same}
        ten = common[name]["y10"]
        print(
            f"  {name:9s} winner full {full:6s} common {same:6s}  10-year",
            {a: round(b, 2) for a, b in ten.items() if isinstance(b, float)},
            f"n {ten['n']}",
        )
    out["common"] = {
        "from": "1973-01",
        "winners": winners,
        "sameWinners": all(w["full"] == w["common"] for w in winners.values()),
        "y10": {name: {a: round(b, 4) for a, b in common[name]["y10"].items() if isinstance(b, float)} for name in common},
    }

    # 2. Stocks over Treasury bills, the measure Goyal, Welch and Zafirov use.
    nominal = d["real_total_return"] * d["cpi"]
    bills = (1 + d["bill"].shift(1).fillna(0) / 1200).cumprod()
    excess = nominal / bills
    xs = {"xs12": (ahead(excess, 12), 12), "xs10": (ahead(excess, 120), 120)}
    print("\nROBUSTNESS 2: stock returns over 3-month bills (R2, out-of-sample R2, slope sign)")
    out["excess"] = {}
    for name, (y, h) in xs.items():
        out["excess"][name] = {}
        for k in keys:
            v, n = r2(d[k], y)
            o, first = oos(d[k], y, h, start, 120)
            zz = pd.concat([d[k], y], axis=1).dropna()
            slope = float(np.polyfit(zz.iloc[:, 0], zz.iloc[:, 1], 1)[0])
            out["excess"][name][k] = {"r2": round(v, 4), "n": n, "oos": round(o, 4), "oosFrom": first, "slope": round(slope, 3)}
            print(f"  {name} {NUMBERS[k][0]:34s} r2 {v:.3f} oos {o:+.3f} slope {slope:+.2f} n {n}")

    # 3. The 10-year minus past inflation, a rough real yield, as an eighth number.
    ry = d["y10"] - d["infl"]
    print("\nROBUSTNESS 3: 10-year minus past-year inflation, against the best of the seven")
    real: dict[str, dict] = {}
    for name, y in outcomes.items():
        o, first = oos(ry, y, horizon[name], start, 120)
        real[name] = {"r2": r2(ry, y)[0], "oos": o, "oosFrom": first}
    real["mortgage"] = {"r2": r2(ry.diff(12), d["mortgage"].diff(12))[0]}
    rq = q["y10"] - q["infl"]
    o, first = oos(rq, gdp4, 4, pd.Period("1985Q1", "Q"), 40)
    real["gdp4"] = {"r2": r2(rq, gdp4)[0], "oos": o, "oosFrom": first}
    zr = pd.concat([ry, rec12], axis=1).dropna()
    real["recession"] = {"auc": auc(zr.iloc[:, 0].to_numpy(), zr.iloc[:, 1].to_numpy())}
    for name, v in real.items():
        top = best(scores[name])
        metric = "auc" if name == "recession" else "r2"
        v["beatsBest"] = v[metric] > scores[name][top][metric]
        print(
            f"  {name:9s}", {a: round(b, 2) if isinstance(b, float) else b for a, b in v.items()},
            f"best of seven: {top} {scores[name][top][metric]:.2f}",
        )
    out["realYield"] = {
        name: {a: round(b, 4) if isinstance(b, float) else b for a, b in v.items()} for name, v in real.items()
    }

    # 4. Other long Treasury yields on the mortgage question.
    m = pd.read_csv(DATA / "h15_5y_7y.csv", index_col="month")
    m.index = pd.PeriodIndex(m.index, freq="M")
    dm = d["mortgage"].diff(12)
    print("\nROBUSTNESS 4: 12-month changes against 12-month mortgage rate changes, since 1972")
    out["maturities"] = {}
    for k, series in (("y5", m["y5"]), ("y7", m["y7"]), ("y10", d["y10"])):
        x = series.reindex(d.index).diff(12)
        v, n = r2(x, dm)
        v90 = r2(x["1990":], dm["1990":])[0]
        out["maturities"][k] = {"r2": round(v, 4), "n": n, "since1990": round(v90, 4)}
        print(f"  {k:4s} r2 {v:.3f} since 1990 {v90:.3f} n {n}")
    return out


def main() -> None:
    d = load()
    q = d.groupby(d.index.asfreq("Q")).mean(numeric_only=True)
    gdp = pd.read_csv(DATA / "gdp.csv", index_col="quarter")["real_gdp"]
    gdp.index = pd.PeriodIndex(gdp.index.str.replace("-", ""), freq="Q")
    gdp4 = 100 * (gdp.shift(-4) / gdp - 1)

    rec = d["recession"]
    soon = sum(rec.shift(-k) for k in range(1, 13))
    rec12 = (soon > 0).astype(float).where(rec.shift(-12).notna() & (rec == 0))
    outcomes = {
        "bond10": ahead(treasury_fund(d["y10"]), 120),
        "cpi12": ahead(d["cpi"], 12),
        "stock12": ahead(d["real_total_return"], 12),
        "stock10": ahead(d["real_total_return"], 120),
    }
    horizon = {"bond10": 120, "cpi12": 12, "stock12": 12, "stock10": 120}

    scores: dict[str, dict[str, dict]] = {}
    dm = d["mortgage"].diff(12)
    scores["mortgage"] = {}
    for k in NUMBERS:
        change = d["y10"].diff(12) if k in ("y10", "dy10") else d[k].diff(12)
        if k == "dy10":
            continue  # the same thing as y10 on this question
        v, n = r2(change, dm)
        scores["mortgage"][k] = {"r2": v, "n": n, "oos": None}
        scores["mortgage"][k]["since1990"] = r2(change["1990":], dm["1990":])[0]
    for name, y in outcomes.items():
        scores[name] = {}
        for k in NUMBERS:
            v, n = r2(d[k], y)
            o, first = oos(d[k], y, horizon[name], pd.Period(OOS_START, "M"), 120)
            scores[name][k] = {"r2": v, "n": n, "oos": o, "oosFrom": first}
    scores["gdp4"] = {}
    calm = gdp4.drop(pd.period_range("2019Q2", "2020Q4", freq="Q"))
    for k in NUMBERS:
        v, n = r2(q[k], gdp4)
        o, first = oos(q[k], gdp4, 4, pd.Period("1985Q1", "Q"), 40)
        scores["gdp4"][k] = {
            "r2": v,
            "n": n,
            "oos": o,
            "oosFrom": first,
            "r2ExCovid": r2(q[k], calm)[0],
            "oosExCovid": oos(q[k], calm, 4, pd.Period("1985Q1", "Q"), 40)[0],
        }
    scores["recession"] = {}
    for k, (_, sign) in NUMBERS.items():
        z = pd.concat([sign * d[k], rec12], axis=1).dropna()
        z73 = z.loc["1973":]
        scores["recession"][k] = {
            "auc": auc(z.iloc[:, 0].to_numpy(), z.iloc[:, 1].to_numpy()),
            "n": len(z),
            "since1973": auc(z73.iloc[:, 0].to_numpy(), z73.iloc[:, 1].to_numpy()),
        }

    print("SCORES (R2, out-of-sample R2 against the average so far; AUC for recessions)")
    for name, row in scores.items():
        print(f"\n{name}")
        for k, s in row.items():
            print(f"  {NUMBERS[k][0]:34s}", {a: None if b is None else round(b, 2) for a, b in s.items()})

    # How sure is the recession comparison? Resample whole expansions.
    cycle = (rec.diff() == -1).cumsum()
    z = pd.DataFrame({"y10": d["y10"], "slope": -d["slope"], "r": rec12, "c": cycle}).dropna()
    ids, rng, draws = z["c"].unique(), np.random.default_rng(0), []
    for _ in range(5000):
        s = pd.concat([z[z["c"] == c] for c in rng.choice(ids, len(ids))])
        y = s["r"].to_numpy()
        if 0 < y.sum() < len(y):
            draws.append((auc(s["y10"].to_numpy(), y), auc(s["slope"].to_numpy(), y)))
    a = np.array(draws)
    ci = {
        "y10": np.percentile(a[:, 0], [5, 95]),
        "slope": np.percentile(a[:, 1], [5, 95]),
        "gap": np.percentile(a[:, 1] - a[:, 0], [5, 95]),
    }
    print(f"\nRECESSION AUC, 90% range from resampling {len(ids)} expansions")
    for k, v in ci.items():
        print(f"  {k:6s} {v[0]:.2f} to {v[1]:.2f}")

    # How close does the starting yield come to the next decade's fund return?
    z = pd.concat([d["y10"], outcomes["bond10"]], axis=1).dropna()
    miss = (z.iloc[:, 1] - z.iloc[:, 0]).abs()
    print(f"\nTREASURY FUND: average miss {miss.mean():.2f} points, largest {miss.max():.2f}")

    # The same return after inflation, and whether the 10-year says where mortgage rates go next.
    real = 100 * ((1 + outcomes["bond10"] / 100) / (d["cpi"].shift(-120) / d["cpi"]) ** 0.1 - 1)
    extra = {
        "bond10Real": r2(d["y10"], real)[0],
        "mortgageNextYear": r2(d["y10"], d["mortgage"].shift(-12) - d["mortgage"])[0],
        "mortgageNextYearFromChange": r2(d["y10"].diff(12), d["mortgage"].shift(-12) - d["mortgage"])[0],
    }
    print("10-YEAR ON OTHER OUTCOMES (R2):", {k: round(v, 3) for k, v in extra.items()})

    # Every calendar year in which some month averaged within 0.1 point of 5%.
    print("\nMONTHS NEAR 5%: in each calendar year, the month closest to 5.00% if within 0.1 point")
    near = d[(d["y10"] - 5).abs() <= 0.1]
    pick = [(g["y10"] - 5).abs().idxmin() for _, g in near.groupby(near.index.year)]
    rows = []
    for m in pick:
        g = gdp4.get(m.asfreq("Q"))
        done = pd.notna(rec.shift(-12)[m])
        rows.append(
            {
                "month": str(m),
                "y10": round(float(d.at[m, "y10"]), 2),
                "bill": round(float(d.at[m, "bill"]), 2),
                "slope": round(float(d.at[m, "slope"]), 2),
                "inflation": round(float(d.at[m, "infl"]), 1),
                "unemployment": float(d.at[m, "unemployment"]),
                "gdpNext": None if g is None or pd.isna(g) else round(float(g), 1),
                "stocksNext": None
                if pd.isna(outcomes["stock12"][m])
                else round(float(outcomes["stock12"][m]), 0),
                "recession": "now" if rec[m] else ("yes" if soon[m] > 0 else "no") if done else None,
            }
        )
        print("  ", rows[-1])
    band = d["y10"].between(4.5, 5.5)
    band_stats = {}
    for k in ("cpi12", "stock12", "stock10"):
        s = outcomes[k][band].dropna()
        print(f"   4.5% to 5.5%, {k}: {s.min():.1f} to {s.max():.1f}, median {s.median():.1f}, n {len(s)}")
        band_stats[k] = {"min": round(s.min(), 1), "max": round(s.max(), 1), "median": round(s.median(), 1), "n": len(s)}
    s = gdp4[q["y10"].between(4.5, 5.5).reindex(gdp4.index, fill_value=False)].dropna()
    print(f"   4.5% to 5.5%, gdp4: {s.min():.1f} to {s.max():.1f}, median {s.median():.1f}, n {len(s)}")

    now = float(d["y10"].iloc[-1])
    rank = {y: float((d.loc[y:, "y10"] < now).mean()) for y in ("1953", "1990", "2010")}
    print(
        f"\nNOVEMBER 2026 ({now}%) is above this share of months:", {k: round(v, 2) for k, v in rank.items()}
    )
    gap = (d["mortgage"] - d["y10"]).dropna()
    print(f"MORTGAGE minus 10-year: average {gap.mean():.2f} since {gap.index[0]}, now {gap.iloc[-1]:.2f}")

    # 2026, from Treasury's daily par curves.
    t = pd.read_csv(DATA / "treasury_2026.csv", index_col="date")
    t["breakeven"] = t["y10"] - t["tips10"]
    peak = t["y10"].idxmax()
    print("\n2026, TREASURY PAR YIELDS")
    for day in (t.index[0], t["y10"].idxmin(), peak, "2026-12-10", t.index[-1]):
        print("  ", day, t.loc[day].round(2).to_dict())
    print("   first day to peak:", (t.loc[peak] - t.iloc[0]).round(2).to_dict())
    dec, nov = d.loc["2025-12"], d.loc["2026-11"]
    print(
        f"   Dec 2025 to Nov 2026, monthly averages: 10-year {nov.y10 - dec.y10:+.2f}, "
        f"TIPS {nov.tips10 - dec.tips10:+.2f}"
    )
    acm = pd.read_csv(DATA / "acm_10y.csv", index_col="date")
    last25 = acm.loc[:"2025-12-31"].index[-1]
    print(
        "   ACM 10-year term premium:",
        {k: float(acm.at[k, "term_premium"]) for k in (last25, peak, acm.index[-1])},
    )
    rise = acm.loc[peak] - acm.loc[t.index[0]]
    print("   ACM, first day to peak:", rise.round(2).to_dict())

    # The Fed staff's FCI-G: drag (+) or boost (-) to next year's GDP growth.
    f = pd.read_csv(DATA / "fci_g.csv", index_col="date")
    parts = f.columns[1:]
    size = f[parts].abs().mean().sort_values(ascending=False)
    print("\nFCI-G: average absolute contribution since 1990, points of GDP growth")
    print(size.round(3).to_string())
    print("   latest", f.index[-1], f.iloc[-1].round(3).to_dict())
    print(
        "   Caution: these are direct contributions with the other six held fixed. Mortgage and\n"
        "   BBB rates move with the 10-year and sit in the same model, so the 10-year's small\n"
        "   direct share does not measure its total effect. Not used in the guide."
    )

    robust = robustness(d, q, gdp4, rec12, outcomes, horizon, scores)

    if "--write" not in sys.argv:
        return

    def clean(s: pd.Series, nd: int = 2) -> list:
        return [None if pd.isna(v) else round(float(v), nd) for v in s]

    keep = d.index[d.index.month % 3 == 0]  # quarter-end months, for the scatter
    gdp_m = pd.Series([gdp4.get(m.asfreq("Q"), np.nan) for m in keep], index=keep)
    gdp_x = q.reindex(keep.asfreq("Q"))
    out = {
        "meta": {"start": START, "end": END, "now": str(d.index[-1])},
        "months": [str(m) for m in keep],
        "numbers": {k: clean(d[k].reindex(keep)) for k in NUMBERS},
        "changes": {k: clean(d[k].diff(12).reindex(keep)) for k in NUMBERS if k != "dy10"},
        "outcomes": {
            "mortgage": clean(dm.reindex(keep)),
            **{k: clean(v.reindex(keep), 1) for k, v in outcomes.items()},
            "gdp4": clean(gdp_m, 1),
            "recession": clean(rec12.reindex(keep), 0),
        },
        "quarterly": {k: clean(gdp_x[k]) for k in NUMBERS},
        "today": {k: round(float(d[k].iloc[-1]), 2) for k in NUMBERS},
        "todayChange": {k: round(float(d[k].diff(12).iloc[-1]), 2) for k in NUMBERS if k != "dy10"},
        "scores": {
            name: {k: {a: None if b is None else round(b, 4) for a, b in s.items()} for k, s in row.items()}
            for name, row in scores.items()
        },
        "extra": {k: round(v, 4) for k, v in extra.items()},
        "rise2026": {
            **{k: round(float(t.at[peak, k] - t.iloc[0][k]), 2) for k in ("y2", "y10", "tips10")},
            "acm": round(float(rise["fitted_yield"]), 2),
            "acmExpected": round(float(rise["expected_short_rate"]), 2),
        },
        "near5": rows,
        "recessionRange": {k: [round(float(x), 2) for x in v] for k, v in ci.items()},
        "bondMiss": round(float(miss.mean()), 2),
        "bondMissMax": round(float(miss.max()), 2),
        "band": band_stats,
        "robust": robust,
        "rank": {k: round(v, 3) for k, v in rank.items()},
        "fciSize": {k: round(float(v), 3) for k, v in size.items()},
    }
    path = HERE / "most-important-number.json"
    path.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(f"\nwrote {path.name}, {path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
