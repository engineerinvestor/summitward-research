"""Overnight vs. day-session returns for SPY (plus QQQ and IWM as a check).

Backs the Learn guide "Do Stocks Make All Their Money Overnight?" and its
explorer. For each trading day t:

    overnight  r_on = ln((Open_t + Div_t) / Close_{t-1})   dividends belong to
                                                           whoever held at the close
    day        r_id = ln(Close_t / Open_t)
    gap        d    = r_on - r_id

Buy-and-hold is r_on + r_id. Prices are Yahoo's unadjusted daily bars (split
adjusted, which leaves every ratio above unchanged); dividends come from
Yahoo's dividend events. T-bill returns are Kenneth French's monthly risk-free
rate, spread evenly over each month's trading days. The sample ends 2026-12-04, the last session before
exchange overnight trading began on 2026-12-06.

Writes overnight-returns.json next to this script: per-month sums only (no
raw prices), the same file the guide's explorer reads, enough to rebuild any
window's growth paths, mean gap and t-stat exactly. Prints every number the
guide quotes. Yahoo and Fama-French downloads are cached in the uncommitted
.cache/.

Usage:  python3 analyze.py [--refresh]      (needs numpy and pandas)
"""

import json
import math
import sys
import urllib.request
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
OUT = HERE / "overnight-returns.json"
END = date(2026, 12, 4)
TICKERS = ["SPY", "QQQ", "IWM"]
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15"
FF_URL = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
    "F-F_Research_Data_Factors_CSV.zip"
)


def fetch(ticker: str, refresh: bool) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{ticker}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())
    p2 = int(datetime(END.year, END.month, END.day, 23, tzinfo=UTC).timestamp())
    url = (
        f"https://query2.finance.yahoo.com/v8/finance/chart/{ticker}"
        f"?period1=0&period2={p2}&interval=1d&events=div%2Csplit"
    )
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read())
    path.write_text(json.dumps(payload))
    return payload


def load(ticker: str, refresh: bool) -> pd.DataFrame:
    res = fetch(ticker, refresh)["chart"]["result"][0]
    tz = res["meta"]["exchangeTimezoneName"]
    q = res["indicators"]["quote"][0]
    idx = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(tz)
    df = pd.DataFrame(
        {"open": q["open"], "close": q["close"]}, index=idx.normalize().date
    )
    df = df.dropna()
    df = df[df.index <= END]
    divs = res.get("events", {}).get("dividends", {})
    div = pd.Series(0.0, index=df.index)
    for ev in divs.values():
        d = (
            pd.Timestamp(ev["date"], unit="s", tz="UTC")
            .tz_convert(tz)
            .normalize()
            .date()
        )
        if d in div.index:
            div[d] += ev["amount"]
    df["div"] = div
    prev = df["close"].shift(1)
    df["on"] = np.log((df["open"] + df["div"]) / prev)
    df["on_px"] = np.log(df["open"] / prev)
    df["id"] = np.log(df["close"] / df["open"])
    df["flag"] = (df["open"] == prev) | (df["open"] == df["close"])
    df = df.iloc[1:].copy()
    df.index = pd.to_datetime(df.index)
    df["d"] = df["on"] - df["id"]
    df["d_px"] = df["on_px"] - df["id"]
    return df


def nw_t(x: np.ndarray, lags: int = 10) -> float:
    """Newey-West t-stat for the mean of x."""
    n = len(x)
    e = x - x.mean()
    s = e @ e / n
    for k in range(1, lags + 1):
        w = 1 - k / (lags + 1)
        s += 2 * w * (e[k:] @ e[:-k]) / n
    return x.mean() / math.sqrt(s / n)


def load_rf(refresh: bool) -> pd.Series:
    """Monthly one-month T-bill return (Fama-French RF), decimal, by month."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / "ff_factors_monthly.zip"
    if refresh or not path.exists():
        req = urllib.request.Request(FF_URL, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as resp:
            path.write_bytes(resp.read())
    with zipfile.ZipFile(path) as z:
        text = z.read(z.namelist()[0]).decode("latin-1")
    rows = {}
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 5 and len(parts[0]) == 6 and parts[0].isdigit():
            per = pd.Period(f"{parts[0][:4]}-{parts[0][4:]}", "M")
            rows[per] = float(parts[4]) / 100
    return pd.Series(rows)


def daily_rf(df: pd.DataFrame, rf_m: pd.Series) -> pd.Series:
    """Log T-bill return per trading day; months past the file reuse the last."""
    per = df.index.to_period("M")
    missing = sorted({str(p) for p in per if p not in rf_m.index})
    if missing:
        print(
            f"  (T-bill months not yet in the French file, last value reused: {missing})"
        )
    rate = np.array([rf_m.get(p, rf_m.iloc[-1]) for p in per])
    days = pd.Series(per).map(pd.Series(per).value_counts()).to_numpy()
    return pd.Series(np.log1p(rate) / days, index=df.index)


def perf(lr: np.ndarray, rf: np.ndarray, yrs: float) -> tuple:
    """CAGR (years = months / 12), log-return vol, Sharpe vs T-bills, max drawdown."""
    simple, rf_s = np.expm1(lr), np.expm1(rf)
    ex = simple - rf_s
    sharpe = ex.mean() / ex.std(ddof=1) * math.sqrt(252)
    wealth = np.exp(np.cumsum(lr))
    dd = (wealth / np.maximum.accumulate(wealth) - 1).min()
    vol = lr.std(ddof=1) * math.sqrt(252)
    return math.exp(lr.sum() / yrs) - 1, vol, sharpe, dd


def stats(df: pd.DataFrame) -> dict:
    d = df["d"].to_numpy()
    n = len(d)
    on, idr = df["on"].sum(), df["id"].sum()
    return {
        "days": n,
        "on_growth": math.exp(on),
        "id_growth": math.exp(idr),
        "bh_growth": math.exp(on + idr),
        "on_px_growth": math.exp(df["on_px"].sum()),
        "bh_px_growth": math.exp(df["on_px"].sum() + idr),
        "on_share": on / (on + idr) if on + idr > 0 else float("nan"),
        "gap_bp": d.mean() * 1e4,
        "t_iid": d.mean() / (d.std(ddof=1) / math.sqrt(n)),
        "t_nw": nw_t(d),
        "sd_d": d.std(ddof=1),
        "vol_on": df["on"].std(ddof=1) * math.sqrt(252),
        "vol_id": df["id"].std(ddof=1) * math.sqrt(252),
        "vol_bh": (df["on"] + df["id"]).std(ddof=1) * math.sqrt(252),
        "var_share_on": df["on"].var() / (df["on"] + df["id"]).var(),
        "years": n / 252,
    }


WINDOWS = [
    ("1993-2026", "1993-01-01", "2026-12-31"),
    ("1993-1999", "1993-01-01", "1999-12-31"),
    ("2000-2009", "2000-01-01", "2009-12-31"),
    ("2010-2019", "2010-01-01", "2019-12-31"),
    ("2020-2026", "2020-01-01", "2026-12-31"),
    ("2000-2026", "2000-01-01", "2026-12-31"),
    ("2001-2026", "2001-01-01", "2026-12-31"),
    ("1996-2025", "1996-01-01", "2025-12-31"),
]


def table(df: pd.DataFrame, label: str) -> dict:
    print(f"\n== {label}  ({df.index[0].date()} to {df.index[-1].date()})")
    print(
        f"{'window':10} {'days':>5} {'ON $1':>7} {'DAY $1':>7} {'B&H $1':>7}"
        f" {'ONshr':>6} {'gap bp':>7} {'t iid':>6} {'t NW':>6}"
        f" {'volON':>6} {'volDAY':>6} {'varON':>6}"
    )
    out = {}
    for name, a, b in WINDOWS:
        sub = df.loc[a:b]
        if len(sub) < 250 or sub.index[0].year > int(name[:4]) + 1:
            continue
        s = stats(sub)
        out[name] = s
        print(
            f"{name:10} {s['days']:5d} {s['on_growth']:7.2f} {s['id_growth']:7.2f}"
            f" {s['bh_growth']:7.2f} {s['on_share']:6.0%} {s['gap_bp']:7.2f}"
            f" {s['t_iid']:6.2f} {s['t_nw']:6.2f} {s['vol_on']:6.1%}"
            f" {s['vol_id']:6.1%} {s['var_share_on']:6.0%}"
        )
    return out


def power(sd: float, delta: float, two_sample: bool = False) -> float:
    """Days needed for 80% power at 5% two-sided (iid normal approximation)."""
    n = ((1.959964 + 0.841621) * sd / delta) ** 2
    return 2 * n if two_sample else n


def monthly(df: pd.DataFrame) -> list:
    g = df.groupby(df.index.to_period("M"))
    rows = []
    for per, m in g:
        rows.append(
            [
                str(per),
                len(m),
                round(m["on"].sum(), 7),
                round(m["on_px"].sum(), 7),
                round(m["id"].sum(), 7),
                round((m["d"] ** 2).sum(), 9),
                round((m["d_px"] ** 2).sum(), 9),
            ]
        )
    return rows


def main() -> None:
    refresh = "--refresh" in sys.argv
    data = {t: load(t, refresh) for t in TICKERS}
    spy = data["SPY"]

    res = table(spy, "SPY total return (dividends in the overnight leg)")
    full = res["1993-2026"]
    print(
        f"\nSPY price-only 1993-2026: overnight ${full['on_px_growth']:.2f},"
        f" buy-and-hold ${full['bh_px_growth']:.2f}"
    )
    bespoke = spy.loc[:"2018-01-31"]
    print(
        "Bespoke check (price only, to 2018-01-31):"
        f" overnight {math.exp(bespoke['on_px'].sum()) - 1:+.1%},"
        f" day {math.exp(bespoke['id'].sum()) - 1:+.1%},"
        f" buy-and-hold {math.exp(bespoke['on_px'].sum() + bespoke['id'].sum()) - 1:+.1%}"
    )

    flags = spy["flag"]
    print(
        f"\nFlagged days (Open == prior Close or Open == Close): {int(flags.sum())},"
        f" {int(flags[spy.index.year < 2001].sum())} before 2001"
    )
    clean = stats(spy[~flags])
    print(
        f"Dropping them: gap {clean['gap_bp']:.2f} bp/day, t iid {clean['t_iid']:.2f},"
        f" t NW {clean['t_nw']:.2f}"
    )
    pxs = spy["d_px"].to_numpy()
    print(
        f"Price-only gap: {pxs.mean() * 1e4:.2f} bp/day,"
        f" t {pxs.mean() / (pxs.std(ddof=1) / math.sqrt(len(pxs))):.2f}"
    )

    mon = spy[spy.index.dayofweek == 0]
    rest = spy[spy.index.dayofweek != 0]
    print(
        f"\nMonday opens (weekend) mean overnight {mon['on'].mean() * 1e4:.2f} bp,"
        f" other nights {rest['on'].mean() * 1e4:.2f} bp"
    )
    m_on, r_on = mon["on"].to_numpy(), rest["on"].to_numpy()
    se_diff = math.sqrt(m_on.var(ddof=1) / len(m_on) + r_on.var(ddof=1) / len(r_on))
    print(
        f"  difference t (Welch) {(m_on.mean() - r_on.mean()) / se_diff:.2f};"
        f" variance ratio Monday/other {m_on.var(ddof=1) / r_on.var(ddof=1):.2f}"
    )

    print("\nOvernight-only vs buy-and-hold before costs (difference = -day leg):")
    for name in ["1993-2026", "1993-1999", "2000-2009", "2010-2019", "2020-2026"]:
        s = res[name]
        print(
            f"  {name}: overnight-only ${s['on_growth']:.2f} vs buy-and-hold"
            f" ${s['bh_growth']:.2f}; mean day leg"
            f" {spy.loc[name[:4] : name[5:]]['id'].mean() * 1e4:+.2f} bp/day"
        )
    print("\nCAGR and volatility (years = months / 12, as in the explorer):")
    for name in ["1993-2026", "2001-2026"]:
        sub = spy.loc[name[:4] : name[5:]]
        yrs = sub.index.to_period("M").nunique() / 12
        on, idr, n = sub["on"].sum(), sub["id"].sum(), len(sub)
        s = res[name]
        for c_bp in [0, 0.25, 1]:
            c = (on + n * math.log(1 - c_bp / 1e4)) / yrs
            print(
                f"  {name} overnight-only, {c_bp} bp round trip:"
                f" {math.exp(c) - 1:.2%} a year, vol {s['vol_on']:.1%}"
            )
        print(
            f"  {name} buy-and-hold: {math.exp((on + idr) / yrs) - 1:.2%} a year,"
            f" vol {s['vol_bh']:.1%}"
        )
    print("\nDividend convention (buy-and-hold, 1993-2026):")
    prev_close = (spy["open"] + spy["div"]) / np.exp(spy["on"])
    at_close = np.log((spy["close"] + spy["div"]) / prev_close).sum()
    at_open = (spy["on"] + spy["id"]).sum()
    print(
        f"  reinvested at the open (this decomposition) ${math.exp(at_open):.2f};"
        f" at the close ${math.exp(at_close):.2f};"
        f" difference {math.exp(at_open - at_close) - 1:+.2%}"
    )

    print(
        "\nIs the decline from the 1990s itself significant? (difference in mean gap)"
    )
    early = spy.loc["1993":"1999", "d"].to_numpy()
    for a in ["2000", "2001"]:
        late = spy.loc[a:"2026", "d"].to_numpy()
        diff = early.mean() - late.mean()
        se = math.hypot(
            early.std(ddof=1) / math.sqrt(len(early)),
            late.std(ddof=1) / math.sqrt(len(late)),
        )
        se_nw = math.hypot(early.mean() / nw_t(early), late.mean() / nw_t(late))
        print(
            f"  1993-1999 minus {a}-2026: {diff * 1e4:.2f} bp/day,"
            f" t iid {diff / se:.2f}, t NW {diff / se_nw:.2f}"
            " (break year chosen after seeing the data)"
        )
    late = spy.loc["2001":"2026", "d"].to_numpy()
    m, se = late.mean(), late.std(ddof=1) / math.sqrt(len(late))
    se_nw = m / nw_t(late)
    print(
        f"  2001-2026 gap 95% CI, x252 (log points a year):"
        f" {252 * (m - 1.96 * se):+.1%} to {252 * (m + 1.96 * se):+.1%} iid,"
        f" {252 * (m - 1.96 * se_nw):+.1%} to {252 * (m + 1.96 * se_nw):+.1%} NW;"
        f" point estimate {252 * m:+.1%}"
    )
    w = 2520
    roll_m = spy["d"].rolling(w).mean()
    roll_t = roll_m / (spy["d"].rolling(w).std() / math.sqrt(w))
    recent = spy.index.year >= 2010
    rm, rt = roll_m[recent], roll_t[recent]
    print(
        f"  rolling 10-year (2,520-day) windows ending 2010 or later: {len(rt)};"
        f" |t| > 1.96 in {int((rt.abs() > 1.96).sum())};"
        f" mean gap {rm.min() * 1e4:.2f} to {rm.max() * 1e4:.2f} bp/day"
    )

    print("\nAgainst T-bills: Sharpe ratios and a same-volatility SPY/T-bill mix")
    rf_m = load_rf(refresh)
    rf_all = daily_rf(spy, rf_m)
    for name in ["1993-2026", "2001-2026"]:
        sub = spy.loc[name[:4] : name[5:]]
        rf = rf_all.loc[sub.index].to_numpy()
        yrs = sub.index.to_period("M").nunique() / 12
        on, bh = sub["on"].to_numpy(), (sub["on"] + sub["id"]).to_numpy()
        wgt = on.std(ddof=1) / bh.std(ddof=1)
        for _ in range(5):  # match the mix's log-return volatility exactly
            mix = np.log1p(wgt * np.expm1(bh) + (1 - wgt) * np.expm1(rf))
            wgt *= on.std(ddof=1) / mix.std(ddof=1)
        mix = np.log1p(wgt * np.expm1(bh) + (1 - wgt) * np.expm1(rf))
        print(
            f"  {name}: T-bills {math.exp(rf.sum() / yrs) - 1:.2%} a year;"
            f" matching mix holds {wgt:.1%} SPY, rebalanced daily"
        )
        rows = [("buy-and-hold", bh), (f"SPY/T-bill mix {wgt:.0%}", mix)]
        for c_bp in [0, 0.25, 1]:
            rows.append((f"overnight-only {c_bp} bp", on + math.log(1 - c_bp / 1e4)))
        for label, lr in rows:
            cagr, vol, sh, dd = perf(lr, rf, yrs)
            print(
                f"    {label:24} {cagr:6.2%} a year, vol {vol:5.1%},"
                f" Sharpe {sh:5.2f}, max drawdown {dd:6.1%}"
            )
        be = 1 - math.exp((mix.sum() - on.sum()) / len(on))
        print(f"    overnight-only matches the mix at {be * 1e4:.2f} bp per round trip")
    for c_bp in [0.5, 1, 2, 5]:
        drag = math.exp(252 * math.log(1 - c_bp / 1e4)) - 1
        print(f"  round-trip cost {c_bp} bp x 252 = {drag:.2%} a year")

    sd_full = full["sd_d"]
    post = res["2001-2026"]
    print("\nStatistical power (one-sample test of the mean gap vs zero, 80%, 5%):")
    for label, sd, delta in [
        ("full-sample gap", sd_full, full["gap_bp"] / 1e4),
        ("2001-2026 gap", post["sd_d"], post["gap_bp"] / 1e4),
    ]:
        n = power(sd, delta)
        print(
            f"  {label}: sd {sd:.3%}, gap {delta * 1e4:.2f} bp -> {n:,.0f} days"
            f" = {n / 252:.0f} years"
        )
    se_post = post["sd_d"] / math.sqrt(post["days"])
    print(
        f"  2001-2026 mean gap standard error {se_post * 1e4:.2f} bp; a change of"
        f" {post['gap_bp']:.2f} bp needs SE <= {post['gap_bp'] / 2.8:.2f} bp for 80%"
        " power, so a before/after test cannot reach it at any post-period length"
    )
    n5 = power(post["sd_d"], 5 / 1e4)
    print(f"  a 5 bp gap at the 2001-2026 sd: {n5:,.0f} days = {n5 / 252:.1f} years")

    print("\nNightShares windows (first overnight = 2022-06-29 open):")
    for t, a, b in [
        ("SPY", "2022-06-29", "2023-05-31"),
        ("IWM", "2022-06-29", "2023-05-31"),
    ]:
        w = data[t].loc[a:b]
        print(
            f"  {t} {a}..{b}: overnight {math.exp(w['on'].sum()) - 1:+.2%},"
            f" day {math.exp(w['id'].sum()) - 1:+.2%},"
            f" buy-and-hold {math.exp(w['on'].sum() + w['id'].sum()) - 1:+.2%}"
        )

    for t in ["QQQ", "IWM"]:
        table(data[t], f"{t} total return")

    payload = {
        "_metadata": {
            "source": "Yahoo Finance daily bars (unadjusted open/close) and dividends",
            "ticker": "SPY",
            "start": str(spy.index[0].date()),
            "end": str(spy.index[-1].date()),
            "days": len(spy),
            "flagged_days": int(flags.sum()),
            "fields": [
                "month",
                "days",
                "sum_overnight_log_total",
                "sum_overnight_log_price",
                "sum_day_log",
                "sum_gap_sq_total",
                "sum_gap_sq_price",
            ],
            "generated": str(date.today()),
            "script": "overnight-stock-returns/analyze.py",
        },
        "months": monthly(spy),
    }
    OUT.write_text(json.dumps(payload, separators=(",", ":")) + "\n")
    print(f"\nWrote {OUT.name} ({len(payload['months'])} months)")


if __name__ == "__main__":
    main()
