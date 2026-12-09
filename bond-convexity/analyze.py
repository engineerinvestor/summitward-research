"""Numbers behind https://summitward.com/learn/bond-convexity.

Part A is pure bond math: exact repricing of fixed cash flows against the
duration and duration-plus-convexity approximations, the bullet-versus-barbell
example on a flat curve, and the equal-duration TLT versus GOVZ mix built from
iShares-published figures.

Part B reads the Federal Reserve's Gurkaynak-Sack-Wright fitted nominal
Treasury curve (feds200628.csv) and asks what convexity has been worth in
practice:

  * the shape of the long end of the latest curve;
  * a duration-matched barbell of zero-coupon bonds (2y and 18y) against a
    10y zero bullet, rebalanced at each year end, with each year's return gap
    split into roll-down, first-order curve moves and the convexity term;
  * the same test for other barbell pairs, sub-periods and monthly
    rebalancing.

Zero-coupon prices come from the published Nelson-Siegel-Svensson parameters
(continuously compounded yields), which allows fractional maturities. The
script checks the parameter-implied yields against the published SVENY
columns before using them.

Standard library only. The GSW file is downloaded once into .cache/
(uncommitted); pass --refresh to download it again.

    python3 analyze.py            # prints everything, writes bond-convexity.json
"""

from __future__ import annotations

import csv
import io
import json
import math
import statistics as st
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
GSW_URL = "https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv"
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120 Safari/537.36"
)
OUT_JSON = HERE / "bond-convexity.json"

# iShares product pages, read 2026-12-08 (fund pages and fact sheets). iShares
# does not state a scaling for convexity; the figures behave like textbook
# convexity divided by 100 (checked below for GOVZ).
ISHARES = {
    "asOf": "2026-12-08",
    "funds": [
        {"ticker": "SHY", "name": "iShares 1-3 Year Treasury Bond ETF", "duration": 1.82, "convexity": 0.05},
        {"ticker": "IEF", "name": "iShares 7-10 Year Treasury Bond ETF", "duration": 6.92, "convexity": 0.58},
        {"ticker": "AGG", "name": "iShares Core U.S. Aggregate Bond ETF", "duration": 5.70, "convexity": 0.48},
        {"ticker": "MBB", "name": "iShares MBS ETF", "duration": 5.73, "convexity": -0.14},
        {"ticker": "TLT", "name": "iShares 20+ Year Treasury Bond ETF", "duration": 14.88, "convexity": 3.13},
        {"ticker": "GOVZ", "name": "iShares 25+ Year Treasury STRIPS Bond ETF", "duration": 26.50, "convexity": 7.17},
    ],
}


# ---------------------------------------------------------------- Part A math


def cash_flows(coupon: float, years: float, freq: int = 1, face: float = 100.0):
    """(time in years, amount) for a fixed-coupon bond on a coupon date."""
    n = round(years * freq)
    c = coupon * face / freq
    return [(k / freq, c + (face if k == n else 0.0)) for k in range(1, n + 1)]


def price(cfs, y: float, freq: int = 1) -> float:
    return sum(a / (1 + y / freq) ** (t * freq) for t, a in cfs)


def metrics(cfs, y: float, freq: int = 1):
    """Price, Macaulay duration, modified duration, convexity (years^2)."""
    p = price(cfs, y, freq)
    disc = 1 + y / freq
    mac = sum(t * a / disc ** (t * freq) for t, a in cfs) / p
    mod = mac / disc
    conv = sum(a * (t * freq) * (t * freq + 1) / disc ** (t * freq + 2) for t, a in cfs)
    conv /= p * freq * freq
    return p, mac, mod, conv


def pct(x: float, d: int = 2) -> str:
    return f"{x * 100:+.{d}f}%"


def part_a(out: dict) -> None:
    print("== A1. 4% annual-coupon bonds priced at par (yield 4%), +/-100 bp")
    print("maturity  modDur   convex   yields -1pt   yields +1pt   2nd-order term")
    rows = []
    for T in (2, 5, 10, 20, 30):
        cf = cash_flows(0.04, T)
        p, mac, mod, c = metrics(cf, 0.04)
        dn = price(cf, 0.03) / p - 1
        up = price(cf, 0.05) / p - 1
        corr = 0.5 * c * 0.01**2
        rows.append({"years": T, "modDur": round(mod, 2), "convexity": round(c, 1),
                     "down100": round(dn * 100, 2), "up100": round(up * 100, 2),
                     "correctionPts": round(corr * 100, 3)})
        print(f"{T:>5}y   {mod:6.2f}  {c:7.1f}   {pct(dn):>10}    {pct(up):>10}    {corr * 100:.3f} pt")
    cf = cash_flows(0.0, 30)
    cf = [(30.0, 100.0)]
    p, mac, mod, c = metrics(cf, 0.04)
    dn = price(cf, 0.03) / p - 1
    up = price(cf, 0.05) / p - 1
    print(f"30y zero  {mod:6.2f}  {c:7.1f}   {pct(dn):>10}    {pct(up):>10}    {0.5 * c * 1e-4 * 100:.3f} pt")
    out["parBonds"] = rows
    out["zero30"] = {"modDur": round(mod, 2), "convexity": round(c, 1),
                     "down100": round(dn * 100, 2), "up100": round(up * 100, 2)}

    print("\n== A2. 30-year 4% bond: exact change vs approximations")
    cf = cash_flows(0.04, 30)
    p, mac, mod, c = metrics(cf, 0.04)
    err = []
    print("shock    duration only   dur + convexity   exact")
    for bp in (-300, -200, -100, -50, 50, 100, 200, 300):
        dy = bp / 1e4
        ex = price(cf, 0.04 + dy) / p - 1
        d1 = -mod * dy
        d2 = d1 + 0.5 * c * dy * dy
        err.append({"bp": bp, "duration": round(d1 * 100, 2), "durConv": round(d2 * 100, 2),
                    "exact": round(ex * 100, 2)})
        print(f"{bp:+5d}   {pct(d1):>12}   {pct(d2):>14}   {pct(ex):>8}")
    out["errors30"] = err

    print("\n== A3. 20-year 4% bond, semiannual coupons, +100 bp (the calculator default)")
    cf = cash_flows(0.04, 20, 2)
    p, mac, mod, c = metrics(cf, 0.04, 2)
    ex = price(cf, 0.05, 2) / p - 1
    print(f"Macaulay {mac:.2f}  modified {mod:.2f}  convexity {c:.2f}  exact {pct(ex)}  "
          f"duration {pct(-mod * 0.01)}  dur+conv {pct(-mod * 0.01 + 0.5 * c * 1e-4)}")
    out["semi20"] = {"macaulay": round(mac, 2), "modDur": round(mod, 2), "convexity": round(c, 2),
                     "exact": round(ex * 100, 2)}

    print("\n== A4. Materiality: yield move at which the convexity term reaches 0.5 pt")
    mat = []
    for C in (5, 25, 80, 240, 420, 860):
        thr = math.sqrt(2 * 0.005 / C)
        mat.append({"convexity": C, "thresholdBp": round(thr * 1e4)})
        print(f"convexity {C:>4}: {thr * 1e4:5.0f} bp")
    out["materiality"] = mat

    print("\n== A5. Bullet (10y zero) vs barbell (50% 2y zero + 50% 18y zero), flat 4% curve,")
    print("   continuously compounded, so a zero's duration is its maturity and its convexity the square")
    def zp(T, y):
        return math.exp(-y * T)
    cb = 10.0**2
    cbb = 0.5 * 2**2 + 0.5 * 18**2
    print(f"duration both 10; convexity bullet {cb:.0f}, barbell {cbb:.0f} (+{(cbb / cb - 1) * 100:.0f}%)")
    bb = []
    for bp in (-200, -100, -50, 50, 100, 200):
        dy = bp / 1e4
        b = zp(10, 0.04 + dy) / zp(10, 0.04) - 1
        r = 0.5 * (zp(2, 0.04 + dy) / zp(2, 0.04) - 1) + 0.5 * (zp(18, 0.04 + dy) / zp(18, 0.04) - 1)
        bb.append({"bp": bp, "bullet": round(b * 100, 2), "barbell": round(r * 100, 2),
                   "gap": round((r - b) * 100, 2)})
        print(f"{bp:+5d} bp  bullet {pct(b):>8}  barbell {pct(r):>8}  barbell ahead by {(r - b) * 100:+.2f} pt")
    only18 = 0.5 * (zp(18, 0.05) / zp(18, 0.04) - 1)
    up2 = 0.5 * (zp(2, 0.05) / zp(2, 0.04) - 1)
    print(f"Only the 18y yield rises 100 bp: barbell {pct(only18)}, bullet +0.00%")
    print(f"Only the 2y yield rises 100 bp: barbell {pct(up2)}, bullet +0.00%")
    out["barbellFlat"] = {"duration": 10, "convBullet": cb, "convBarbell": cbb, "shocks": bb,
                          "only18Up100": round(only18 * 100, 2), "only2Up100": round(up2 * 100, 2)}

    print("\n== A6. iShares figures and the equal-duration TLT vs GOVZ + T-bills mix")
    tlt = next(f for f in ISHARES["funds"] if f["ticker"] == "TLT")
    govz = next(f for f in ISHARES["funds"] if f["ticker"] == "GOVZ")
    # Scaling check: a single zero with GOVZ's modified duration at a 5% yield.
    T = govz["duration"] * 1.05
    c_zero = T * (T + 1) / 1.05**2
    print(f"zero with modified duration {govz['duration']} at 5%: textbook convexity {c_zero:.0f}; "
          f"iShares GOVZ reports {govz['convexity']} (x100 = {govz['convexity'] * 100:.0f})")
    w = tlt["duration"] / govz["duration"]
    c_mix = w * govz["convexity"] * 100
    c_tlt = tlt["convexity"] * 100
    print(f"GOVZ weight for TLT's duration: {w * 100:.1f}% (rest in T-bills, duration ~0)")
    print(f"convexity: TLT {c_tlt:.0f}, mix {c_mix:.0f} (+{(c_mix / c_tlt - 1) * 100:.0f}%)")
    for bp in (-100, 100):
        dy = bp / 1e4
        a = -tlt["duration"] * dy + 0.5 * c_tlt * dy * dy
        b = -tlt["duration"] * dy + 0.5 * c_mix * dy * dy
        print(f"{bp:+d} bp parallel, 2nd-order estimate: TLT {pct(a)}, mix {pct(b)}")
    out["ishares"] = ISHARES
    out["equalDuration"] = {"govzWeight": round(w * 100, 1), "convTLT": round(c_tlt),
                            "convMix": round(c_mix), "zeroCheck": round(c_zero)}


# ---------------------------------------------------------------- Part B data


def load_gsw(refresh: bool) -> list[dict]:
    CACHE.mkdir(exist_ok=True)
    path = CACHE / "feds200628.csv"
    if refresh or not path.exists():
        req = urllib.request.Request(GSW_URL, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r:
            path.write_bytes(r.read())
    lines = path.read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("Date"))
    return list(csv.DictReader(io.StringIO("\n".join(lines[start:]))))


def num(r: dict, k: str):
    v = r.get(k, "")
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def has_params(r: dict) -> bool:
    t1 = num(r, "TAU1")
    return t1 is not None and t1 > 0 and num(r, "BETA0") is not None


def zero_yield(r: dict, T: float) -> float:
    """Continuously compounded zero yield (decimal) from the NSS parameters."""
    b0, b1, b2 = num(r, "BETA0"), num(r, "BETA1"), num(r, "BETA2")
    t1 = num(r, "TAU1")
    b3, t2 = num(r, "BETA3"), num(r, "TAU2")
    a = T / t1
    v = b0 + b1 * (1 - math.exp(-a)) / a + b2 * ((1 - math.exp(-a)) / a - math.exp(-a))
    if b3 is not None and t2 is not None and t2 > 0:
        c = T / t2
        v += b3 * ((1 - math.exp(-c)) / c - math.exp(-c))
    return v / 100


def zprice(r: dict, T: float) -> float:
    return math.exp(-zero_yield(r, T) * T) if T > 0 else 1.0


def check_params(rows: list[dict]) -> None:
    worst = 0.0
    for r in rows[-2000:]:
        if not has_params(r):
            continue
        for T in (2, 10, 18, 30):
            pub = num(r, f"SVENY{T:02d}")
            if pub is not None:
                worst = max(worst, abs(zero_yield(r, T) * 100 - pub))
    print(f"parameter check: max |NSS yield - published SVENY| over the last 2,000 days = {worst:.4f} pt")
    assert worst < 0.005, "NSS reconstruction disagrees with published yields"


def curve_today(rows: list[dict], out: dict) -> dict:
    last = rows[-1]
    print(f"\n== B1. Latest fitted curve, {last['Date']}")
    zs = {T: round(zero_yield(last, T) * 100, 5) for T in range(1, 31)}
    fw = {T: num(last, f"SVENF{T:02d}") for T in (10, 20, 25, 30)}
    print("zero yields (cc, %): " + ", ".join(f"{T}y {zs[T]:.2f}" for T in (1, 2, 5, 10, 18, 20, 25, 30)))
    print("instantaneous forwards (%): " + ", ".join(f"{T}y {v:.2f}" for T, v in fw.items()))
    # How often has the 25y forward sat below the 20y forward?
    since = [r for r in rows if r["Date"] >= "2007-01-01" and num(r, "SVENF25") is not None]
    below = sum(num(r, "SVENF25") < num(r, "SVENF20") for r in since)
    print(f"days since 2007 with the 25y forward below the 20y forward: {below} of {len(since)} "
          f"({below / len(since) * 100:.1f}%)")
    out["curve"] = {"date": last["Date"], "zeroYields": zs, "forwards": fw,
                    "f25BelowF20Share2007": round(below / len(since) * 100, 1)}
    return last


def year_ends(rows: list[dict]) -> dict[str, dict]:
    ye: dict[str, dict] = {}
    for r in rows:
        if has_params(r):
            ye[r["Date"][:4]] = r
    return ye


def month_ends(rows: list[dict]) -> dict[str, dict]:
    me: dict[str, dict] = {}
    for r in rows:
        if has_params(r):
            me[r["Date"][:7]] = r
    return me


def leg(r0: dict, r1: dict, T: float, h: float):
    """Holding-period return on a T-year zero held for h years, split into
    roll-down (log, curve unchanged), the first-order yield move (log), and
    the second-order term that turns their sum into a simple return."""
    rem = T - h
    if rem <= 1e-9:  # matures at the end of the holding period
        return math.exp(zero_yield(r0, T) * T) - 1, zero_yield(r0, T) * T, 0.0, 0.0
    roll = zero_yield(r0, T) * T - zero_yield(r0, rem) * rem
    first = -rem * (zero_yield(r1, rem) - zero_yield(r0, rem))
    total = math.exp(roll + first) - 1
    return total, roll, first, 0.5 * first * first


def backtest(snaps: dict[str, dict], s: float, l: float, b: float = 10.0, h: float = 1.0):
    w = (l - b) / (l - s)  # cc durations equal maturities, so this matches duration
    keys = sorted(snaps)
    out = []
    for k0, k1 in zip(keys, keys[1:]):
        r0, r1 = snaps[k0], snaps[k1]
        B = leg(r0, r1, b, h)
        S = leg(r0, r1, s, h)
        L = leg(r0, r1, l, h)
        bar = [w * x + (1 - w) * y for x, y in zip(S, L)]
        gap = [x - y for x, y in zip(bar, B)]
        dys = {T: (zero_yield(r1, T) - zero_yield(r0, T)) * 1e4 for T in (s, b, l)}
        out.append({"start": r0["Date"], "end": r1["Date"], "label": k1, "bullet": B[0],
                    "barbell": bar[0], "gap": gap[0], "roll": gap[1], "first": gap[2],
                    "conv": gap[3], "dy": dys})
    return out


def summarize(res: list[dict], lo: str, hi: str, per_year: float = 1.0) -> dict:
    sel = [x for x in res if lo <= x["label"][:4] <= hi]
    g = [x["gap"] for x in sel]
    n = len(g)
    mean = st.mean(g)
    t = mean / (st.stdev(g) / math.sqrt(n)) if n > 2 else float("nan")
    return {
        "from": lo, "to": hi, "n": n,
        "gapBp": round(mean * per_year * 1e4),
        "rollBp": round(st.mean(x["roll"] for x in sel) * per_year * 1e4),
        "firstBp": round(st.mean(x["first"] for x in sel) * per_year * 1e4),
        "convBp": round(st.mean(x["conv"] for x in sel) * per_year * 1e4),
        "wins": sum(v > 0 for v in g),
        "t": round(t, 2),
        "sdBp": round(st.stdev(g) * math.sqrt(per_year) * 1e4),
    }


def part_b(out: dict, refresh: bool) -> None:
    rows = load_gsw(refresh)
    print(f"\nGSW rows {len(rows)}: {rows[0]['Date']} to {rows[-1]['Date']}")
    for T in (10, 18, 30):
        first = next(r["Date"] for r in rows if num(r, f"SVENY{T:02d}") is not None)
        print(f"SVENY{T:02d} first published {first}")
    check_params(rows)
    curve_today(rows, out)
    last = rows[-1]

    ye = year_ends(rows)
    print("\n== B2. 10y zero bullet vs 50/50 2y + 18y zero barbell, rebalanced each year end")
    print("(holding year = the year the position is held; 2026 runs to "
          f"{last['Date']}; the 18y point is published from 1981-07)")
    res = backtest(ye, 2, 18)
    res = [x for x in res if x["label"] >= "1982"]
    print("year   bullet   barbell    gap    roll   first   conv    dy2  dy10  dy18")
    for x in res:
        dy = x["dy"]
        print(f"{x['label']}  {pct(x['bullet']):>8} {pct(x['barbell']):>8}  {x['gap'] * 100:+5.2f}  "
              f"{x['roll'] * 100:+5.2f}  {x['first'] * 100:+5.2f}  {x['conv'] * 100:+5.2f}  "
              f"{dy[2]:+5.0f} {dy[10]:+5.0f} {dy[18]:+5.0f}")
    windows = [("1982", "2026"), ("1982", "1989"), ("1990", "2026"), ("2008", "2026")]
    print("\nwindow      n  gap bp/yr  roll  first  conv  barbell won   t   sd")
    summ = []
    for lo, hi in windows:
        s = summarize(res, lo, hi)
        summ.append(s)
        print(f"{lo}-{hi}  {s['n']:>3}  {s['gapBp']:+6d}    {s['rollBp']:+5d} {s['firstBp']:+5d} "
              f"{s['convBp']:+5d}   {s['wins']:>2} of {s['n']:<3} {s['t']:+.2f} {s['sdBp']:>4}")

    print("\n== B3. Robustness: other barbell pairs around the same 10y bullet")
    rob = []
    for s_, l_ in ((1, 19), (2, 18), (3, 17), (5, 15)):
        r_ = [x for x in backtest(ye, s_, l_) if x["label"] >= "1982"]
        for lo, hi in windows:
            s = summarize(r_, lo, hi)
            rob.append({"pair": f"{s_}/{l_}", **s})
            print(f"{s_}/{l_}  {lo}-{hi}: gap {s['gapBp']:+5d} bp/yr, convexity {s['convBp']:+4d}, "
                  f"roll {s['rollBp']:+5d}, barbell won {s['wins']} of {s['n']}")
    print("\nmonthly rebalancing, 2/18 (annualized):")
    me = month_ends(rows)
    rm = [x for x in backtest(me, 2, 18, h=1 / 12) if x["label"] >= "1982-01"]
    mon = []
    for lo, hi in windows:
        s = summarize(rm, lo, hi, per_year=12)
        mon.append(s)
        print(f"{lo}-{hi}: gap {s['gapBp']:+5d} bp/yr, roll {s['rollBp']:+5d}, convexity {s['convBp']:+4d}, "
              f"months won {s['wins']} of {s['n']}")

    print("\n== B4. Realized volatility of zero yields (monthly changes, annualized, bp)")
    vols = {}
    keys = sorted(me)
    for lo, hi in (("1982", "2026"), ("1990", "2026"), ("2016", "2026")):
        sel = [me[k] for k in keys if lo <= k[:4] <= hi]
        line = {}
        for T in (2, 10, 18, 30):
            ys = [zero_yield(r, T) for r in sel]
            d = [b - a for a, b in zip(ys, ys[1:])]
            line[T] = round(st.pstdev(d) * math.sqrt(12) * 1e4)
        vols[f"{lo}-{hi}"] = line
        print(f"{lo}-{hi}: " + ", ".join(f"{T}y {v}" for T, v in line.items()))

    print(f"\n== B5. Latest curve ({last['Date']}): one-year roll-down vs convexity value, 2/18 vs 10")
    def roll1(T):
        return zero_yield(last, T) * T - zero_yield(last, T - 1) * (T - 1)
    give = roll1(10) - (0.5 * roll1(2) + 0.5 * roll1(18))
    dC = 0.5 * (2**2 + 18**2) - 10**2  # cc zero convexity = T^2
    be = math.sqrt(2 * give / dC) if give > 0 else float("nan")
    print(f"one-year roll-down: bullet {roll1(10) * 100:.2f}%, barbell {(0.5 * roll1(2) + 0.5 * roll1(18)) * 100:.2f}%, "
          f"give-up {give * 1e4:.0f} bp")
    print(f"convexity gap (cc units) {dC:.0f}; break-even yield volatility {be * 1e4:.0f} bp/yr")
    for sig in (60, 80, 100):
        print(f"  at {sig} bp/yr, barbell's convexity value 0.5*dC*sigma^2 = {0.5 * dC * (sig / 1e4) ** 2 * 1e4:.0f} bp")

    print("\n== B6. Did the starting roll-down give-up predict the year's gap? (2/18 vs 10, year ends)")
    keys = sorted(ye)
    pairs = []
    for x in res:
        r0 = next(ye[k] for k in keys if ye[k]["Date"] == x["start"])
        def r1y(T, r=r0):
            return zero_yield(r, T) * T - zero_yield(r, T - 1) * (T - 1)
        g0 = r1y(10) - (0.5 * r1y(2) + 0.5 * r1y(18))
        pairs.append((g0, x["gap"], x["label"]))
    med = st.median(p[0] for p in pairs)
    lo_ = [p[1] for p in pairs if p[0] <= med]
    hi_ = [p[1] for p in pairs if p[0] > med]
    gx = [p[0] for p in pairs]
    gy = [p[1] for p in pairs]
    mx, my = st.mean(gx), st.mean(gy)
    corr = sum((a - mx) * (b - my) for a, b in zip(gx, gy)) / math.sqrt(
        sum((a - mx) ** 2 for a in gx) * sum((b - my) ** 2 for b in gy))
    print(f"median starting give-up {med * 1e4:.0f} bp; years at or below it: mean gap {st.mean(lo_) * 1e4:+.0f} bp "
          f"(won {sum(v > 0 for v in lo_)} of {len(lo_)}); above it: {st.mean(hi_) * 1e4:+.0f} bp "
          f"(won {sum(v > 0 for v in hi_)} of {len(hi_)}); correlation {corr:+.2f}")
    print("starting give-up by year (bp): " + ", ".join(f"{p[2]} {p[0] * 1e4:.0f}" for p in pairs[-8:]))
    out["signal"] = {"medianGiveUpBp": round(med * 1e4), "lowGapBp": round(st.mean(lo_) * 1e4),
                     "highGapBp": round(st.mean(hi_) * 1e4), "lowWins": sum(v > 0 for v in lo_),
                     "lowN": len(lo_), "highWins": sum(v > 0 for v in hi_), "highN": len(hi_),
                     "corr": round(corr, 2)}

    def pick(label):
        return next(x for x in res if x["label"] == label)
    out["backtest"] = {
        "pair": "2/18 vs 10", "rebalance": "year end", "sampleEnd": last["Date"],
        "years": [{"year": x["label"], "bullet": round(x["bullet"] * 100, 2),
                   "barbell": round(x["barbell"] * 100, 2), "gap": round(x["gap"] * 100, 2),
                   "roll": round(x["roll"] * 100, 2), "first": round(x["first"] * 100, 2),
                   "conv": round(x["conv"] * 100, 2),
                   "dy2": round(x["dy"][2]), "dy10": round(x["dy"][10]), "dy18": round(x["dy"][18])}
                  for x in res],
        "summary": summ, "robustness": rob, "monthly": mon,
    }
    out["vols"] = vols
    out["rollVsConvexity"] = {"date": last["Date"], "giveUpBp": round(give * 1e4),
                              "dC": dC, "breakEvenVolBp": round(be * 1e4)}
    out["presets"] = {y: {"dy2": round(pick(y)["dy"][2]), "dy10": round(pick(y)["dy"][10]),
                          "dy18": round(pick(y)["dy"][18])} for y in ("2022", "2025")}


def main() -> None:
    refresh = "--refresh" in sys.argv
    out: dict = {"source": "Federal Reserve GSW nominal yield curve (feds200628.csv); iShares product pages"}
    part_a(out)
    part_b(out, refresh)
    OUT_JSON.write_text(json.dumps(out, indent=1) + "\n")
    print(f"\nwrote {OUT_JSON.name}")


if __name__ == "__main__":
    main()
