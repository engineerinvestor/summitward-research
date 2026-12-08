"""Does tracking error matter? Model figures and a small-value history.

Prints every Summitward-calculated figure quoted in
https://summitward.com/learn/does-tracking-error-matter and writes
output/results.json. Standard library only.

Part A, model. A stock portfolio with beta 1 whose difference from the market
is independent, zero-mean noise with annual standard deviation TE (its
tracking error). An investor holds a share w of wealth in it and the rest in
cash, and is assumed to have chosen w optimally for the market alone, which
implies a mean-variance risk aversion of

    gamma = ERP / (w * sigma^2)

where ERP is the equity premium and sigma the market's volatility. Then

    certainty-equivalent change = w*a - (gamma/2) * (w*TE)^2   per year
    break-even return over market = (gamma/2) * w * TE^2 = (ERP/2) * (TE/sigma)^2

for an expected return a over the market. Relative wealth against holding the
market in the same share: log edge e = w*a - (w*TE)^2/2 per year, log spread
w*TE*sqrt(T); percentiles exp(e*T + z*w*TE*sqrt(T)); chance of trailing
Phi(-e*sqrt(T)/(w*TE)); expected maximum relative drawdown with zero drift
sqrt(pi/2)*w*TE*sqrt(T) (Magdon-Ismail et al. 2004), in log terms, also shown
as a simple percentage.

Tracking errors for the largest 20, 100 and 300 stocks are read from Blitz,
Hanauer and Lohre (2026), Exhibit 1: about 4% at 100 and 2% at 300 are stated
in the text; about 8% at 20 is a reading of the chart. sigma = 15.29% is the
paper's volatility for its cap-weighted universe. ERP = 5% is an assumption.

Part B, history. Ken French's value-weighted US small-value portfolio
(SMALL HiBM in the 2x3 size/book-to-market sort) against the market
(Mkt-RF + RF), monthly, July 1926 to the latest month in the files, plus a
70% market / 30% small-value mix rebalanced monthly. Research portfolios carry
no fees, trading costs or taxes. Active returns are monthly log differences;
tracking error is their standard deviation (n - 1) times sqrt(12).

    python3 analyze.py > output/output.txt
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import NormalDist, stdev

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
PHI = NormalDist().cdf

ERP = 0.05
SIGMA = 0.1529
HORIZON = 20
BLITZ_TE = {20: 0.08, 100: 0.04, 300: 0.02}


def model(w: float, te: float, a: float, years: float, erp=ERP, sigma=SIGMA) -> dict:
    gamma = erp / (w * sigma * sigma)
    dce = w * a - 0.5 * gamma * (w * te) ** 2
    breakeven = 0.5 * gamma * w * te * te
    edge = w * a - 0.5 * (w * te) ** 2
    spread = w * te * math.sqrt(years)
    if te > 0:
        p_trail = PHI(-edge * math.sqrt(years) / (w * te))
    else:
        p_trail = 0.0 if edge >= 0 else 1.0
    mdd_log = math.sqrt(math.pi / 2) * spread
    return {
        "w": w,
        "te": te,
        "a": a,
        "years": years,
        "gamma": gamma,
        "ce_change": dce,
        "breakeven": breakeven,
        "median_growth_drag": -edge,
        "log_edge": edge,
        "p16": math.exp(edge * years - spread) - 1,
        "p50": math.exp(edge * years) - 1,
        "p84": math.exp(edge * years + spread) - 1,
        "p_trail": p_trail,
        "mdd_zero_edge_log": mdd_log,
        "mdd_zero_edge_simple": 1 - math.exp(-mdd_log),
    }


def read_block(path: Path, first_col: str) -> dict[str, list[float]]:
    """First monthly block whose header row starts with ',<first_col>'."""
    out: dict[str, list[float]] = {}
    started = False
    with path.open() as f:
        for line in f:
            cells = [c.strip() for c in line.rstrip("\n").split(",")]
            if not started:
                if len(cells) > 1 and cells[0] == "" and cells[1] == first_col:
                    started = True
                continue
            if len(cells[0]) == 6 and cells[0].isdigit():
                out[cells[0]] = [float(x) for x in cells[1:]]
            else:
                break
    return out


def relative_stats(port: list[float], bench: list[float], months: list[str]) -> dict:
    active = [math.log1p(p) - math.log1p(b) for p, b in zip(port, bench)]
    te = stdev(active) * math.sqrt(12)
    mean = sum(active) / len(active) * 12
    rel = []
    level = 0.0
    for x in active:
        level += x
        rel.append(level)
    peak, peak_i = 0.0, -1
    worst, worst_peak_i, worst_i = 0.0, -1, 0
    run, best_run, run_start, best_span = 0, 0, 0, (0, 0)
    for i, r in enumerate(rel):
        if r >= peak:
            peak, peak_i = r, i
            run = 0
        else:
            if run == 0:
                run_start = i
            run += 1
            if run > best_run:
                best_run, best_span = run, (run_start, i)
            if peak - r > worst:
                worst, worst_peak_i, worst_i = peak - r, peak_i, i
    n = len(active)
    years = n / 12
    windows = [rel[i + 119] - (rel[i - 1] if i > 0 else 0.0) for i in range(n - 119)]
    return {
        "first": months[0],
        "last": months[-1],
        "months": n,
        "te": te,
        "active_log_per_year": mean,
        "information_ratio": mean / te,
        "worst_rel_drawdown_simple": 1 - math.exp(-worst),
        "worst_rel_drawdown_log": worst,
        "worst_peak": months[worst_peak_i] if worst_peak_i >= 0 else "start",
        "worst_trough": months[worst_i],
        "longest_below_peak_years": best_run / 12,
        "longest_below_peak_from": months[best_span[0]],
        "longest_below_peak_to": months[best_span[1]],
        "below_peak_at_end": rel[-1] < peak,
        "end_vs_peak_simple": math.exp(rel[-1] - peak) - 1,
        "peak_month": months[peak_i] if peak_i >= 0 else "start",
        "share_10y_windows_trailing": sum(1 for x in windows if x < 0) / len(windows),
        "n_10y_windows": len(windows),
        "expected_mdd_zero_drift_simple": 1 - math.exp(-math.sqrt(math.pi / 2) * te * math.sqrt(years)),
        "rel_log_path": rel,
    }


def drawdown_episodes(rel: list[float], months: list[str], top: int = 3) -> list[dict]:
    """Deepest relative drawdowns: peak, trough, and the month the peak was regained."""
    eps = []
    peak, peak_i, trough, trough_i = 0.0, -1, 0.0, None
    for i, r in enumerate(rel):
        if r >= peak:
            if trough_i is not None:
                eps.append((peak - trough, peak_i, trough_i, months[i]))
            peak, peak_i, trough, trough_i = r, i, r, None
        elif r < trough:
            trough, trough_i = r, i
    if trough_i is not None:
        eps.append((peak - trough, peak_i, trough_i, "not regained"))
    eps.sort(reverse=True)
    return [
        {
            "depth_simple": 1 - math.exp(-d),
            "peak": months[pi] if pi >= 0 else "start",
            "trough": months[ti],
            "regained": rec,
        }
        for d, pi, ti, rec in eps[:top]
    ]


def level_at(stats: dict, months: list[str], month: str) -> float:
    return stats["rel_log_path"][months.index(month)]


def main() -> None:
    results: dict = {"assumptions": {"erp": ERP, "sigma": SIGMA, "horizon": HORIZON}}

    print("== A. Cost of leftover stock-specific risk (model) ==")
    print(f"ERP {ERP:.0%}, market vol {SIGMA:.2%}, horizon {HORIZON} years, expected edge 0")
    rows = []
    for n, te in BLITZ_TE.items():
        for w in (1.0, 0.6):
            m = model(w, te, 0.0, HORIZON)
            m["stocks"] = n
            rows.append(m)
            print(
                f"{n:>3} stocks TE {te:.0%} w {w:.0%}: gamma {m['gamma']:.2f}  CE {m['ce_change']:+.3%}/yr  "
                f"break-even {m['breakeven']:.3%}/yr  median drag {m['median_growth_drag']:.3%}/yr  "
                f"20y band {m['p16']:+.1%}/{m['p84']:+.1%}  P(trail) {m['p_trail']:.1%}  "
                f"E[max rel DD] {m['mdd_zero_edge_simple']:.1%}"
            )
    results["cost_table"] = rows
    total_vol = math.sqrt(SIGMA**2 + 0.04**2)
    print(f"Total volatility with 4% TE: {total_vol:.2%} vs {SIGMA:.2%}")
    results["total_vol_4pct_te"] = total_vol

    print("\n== Paper footnotes 3 and 4 ==")
    fn3 = math.sqrt(0.15**2 + 0.06**2)
    s = 0.06 * math.sqrt(20)
    mdd = math.sqrt(math.pi / 2) * s
    print(f"fn3: 15% market + 6% TE -> {fn3:.2%} total volatility")
    print(f"fn4: 6% TE x sqrt(20) = {s:.4f} log; wealth {math.exp(-s) - 1:+.1%} / {math.exp(s) - 1:+.1%}")
    print(f"fn4: E[max rel DD] = sqrt(pi/2) x 6% x sqrt(20) = {mdd:.3f} log = {1 - math.exp(-mdd):.1%} simple")
    results["footnotes"] = {
        "fn3_total_vol": fn3,
        "fn4_log_sd": s,
        "fn4_wealth_low": math.exp(-s) - 1,
        "fn4_wealth_high": math.exp(s) - 1,
        "fn4_mdd_log": mdd,
        "fn4_mdd_simple": 1 - math.exp(-mdd),
    }

    print("\n== Calculator test vectors ==")
    vectors = [model(1.0, 0.04, 0.0, 20), model(0.6, 0.08, 0.0, 20), model(1.0, 0.06, 0.01, 20)]
    for v in vectors:
        print({k: round(x, 6) for k, x in v.items() if isinstance(x, float)})
    results["vectors"] = vectors

    print("\n== B. US small value vs. the market (Ken French, before costs) ==")
    ff = read_block(DATA / "F-F_Research_Data_Factors.csv", "Mkt-RF")
    six = read_block(DATA / "6_Portfolios_2x3.csv", "SMALL LoBM")
    months = sorted(set(ff) & set(six))
    mkt = [(ff[t][0] + ff[t][3]) / 100 for t in months]
    sv = [six[t][2] / 100 for t in months]
    mix = [0.7 * m + 0.3 * v for m, v in zip(mkt, sv)]
    k90 = months.index("199001")
    history = {}
    for label, port, start in [
        ("small_value_full", sv, 0),
        ("mix_70_30_full", mix, 0),
        ("small_value_1990", sv, k90),
        ("mix_70_30_1990", mix, k90),
    ]:
        st = relative_stats(port[start:], mkt[start:], months[start:])
        ms = months[start:]
        st["end_vs_2006_03"] = math.exp(st["rel_log_path"][-1] - level_at(st, ms, "200603")) - 1
        st["end_vs_2020_09"] = math.exp(st["rel_log_path"][-1] - level_at(st, ms, "202009")) - 1
        print(
            f"{label}: {st['first']}-{st['last']} TE {st['te']:.2%} active {st['active_log_per_year']:+.2%}/yr "
            f"IR {st['information_ratio']:.2f} | worst rel DD {st['worst_rel_drawdown_simple']:.1%} "
            f"({st['worst_peak']} to {st['worst_trough']}) | longest below peak "
            f"{st['longest_below_peak_years']:.1f}y ({st['longest_below_peak_from']} to {st['longest_below_peak_to']}) | "
            f"end vs Mar 2006 {st['end_vs_2006_03']:+.1%}, vs Sep 2020 {st['end_vs_2020_09']:+.1%} | "
            f"10y windows trailing {st['share_10y_windows_trailing']:.1%} of {st['n_10y_windows']} | "
            f"zero-drift E[max rel DD] {st['expected_mdd_zero_drift_simple']:.1%}"
        )
        st["deepest_episodes"] = drawdown_episodes(st["rel_log_path"], ms)
        for e in st["deepest_episodes"]:
            print(
                f"    rel DD {e['depth_simple']:.1%}: peak {e['peak']}, trough {e['trough']}, "
                f"regained {e['regained']}"
            )
        path = st.pop("rel_log_path")
        history[label] = st
        if start == 0:
            history[label + "_path"] = path
    # Quarter-end relative wealth for the guide's chart (wealth of portfolio / market).
    chart = []
    sv_path, mix_path = history.pop("small_value_full_path"), history.pop("mix_70_30_full_path")
    for i, t in enumerate(months):
        if t[4:] in ("03", "06", "09", "12") or i == len(months) - 1:
            chart.append({"m": f"{t[:4]}-{t[4:]}", "sv": round(math.exp(sv_path[i]), 4), "mix": round(math.exp(mix_path[i]), 4)})
    results["history"] = history
    results["chart"] = chart
    print(f"chart points: {len(chart)} ({chart[0]['m']} to {chart[-1]['m']})")

    out = HERE / "output"
    out.mkdir(exist_ok=True)
    (out / "results.json").write_text(json.dumps(results, indent=1) + "\n")
    print("\nwrote output/results.json")


if __name__ == "__main__":
    main()
