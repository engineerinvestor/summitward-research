"""Does tracking error matter? Model figures and a small-value history.

Prints every Summitward-calculated figure quoted in
https://summitward.com/learn/does-tracking-error-matter and writes
output/results.json. Standard library only.

Part A, model. A stock portfolio R_p = beta*R_m + eps whose residual eps is
independent of the market, so its tracking error satisfies
TE^2 = (beta - 1)^2 sigma^2 + Var(eps). An investor holds a share w of wealth in
it and the rest in cash, and is assumed to have chosen w optimally for the
market alone, which implies a mean-variance risk aversion of

    gamma = ERP / (w * sigma^2)

where ERP is the equity premium and sigma the market's volatility. With
extra = TE^2 + 2(beta - 1) sigma^2, the added variance of the stock holdings,

    certainty-equivalent change = w*a - (gamma/2) * w^2 * extra   per year
    break-even return over market = (beta - 1)*ERP + (ERP/2) * (TE/sigma)^2

for an expected return a over the market. Writing a = (beta - 1)*ERP + alpha,
the change is w * (alpha - (ERP/2)(TE/sigma)^2): the hurdle beyond what the
beta earns is the same at every beta. Relative wealth against holding the
market in the same share: log edge e = w*a - w^2*extra/2 per year, log spread
w*TE*sqrt(T); percentiles exp(e*T + z*w*TE*sqrt(T)); chance of trailing
Phi(-e*sqrt(T)/(w*TE)).

Expected maximum relative drawdown with zero drift. Magdon-Ismail et al. (2004)
give E[D] = sqrt(pi/2) * s for a driftless Brownian motion with s = w*TE*sqrt(T),
in log terms. 1 - exp(-E[D]) overstates the expected simple drawdown, since
1 - exp(-x) is concave. By Levy's theorem the drawdown of a driftless Brownian
motion has the law of |W|, so the maximum drawdown is s*M with M = sup |W_t| on
[0, 1], whose distribution function is
    P(M < x) = (4/pi) * sum_k (-1)^k/(2k+1) * exp(-(2k+1)^2 pi^2 / (8 x^2)).
expected_simple_mdd(s) integrates E[1 - exp(-s M)] from it; the same series
gives E[M] = sqrt(pi/2) as a check.

Tracking errors for the largest 20, 100 and 300 stocks are read from Blitz,
Hanauer and Lohre (2026), Exhibit 1: about 4% at 100 and 2% at 300 are stated
in the text; about 8% at 20 is a reading of the chart. sigma = 15.29% is the
paper's volatility for its cap-weighted universe. ERP = 5% is an assumption.

Part B, history. Ken French's value-weighted US small-value portfolio
(SMALL HiBM in the 2x3 size/book-to-market sort) against the market
(Mkt-RF + RF), monthly, July 1926 to the latest month in the files, plus a
70% market / 30% small-value mix rebalanced monthly. Research portfolios carry
no fees, trading costs or taxes. Active returns are monthly log differences;
tracking error is their standard deviation (n - 1) times sqrt(12). Also
reported: the information ratio from arithmetic monthly active returns (the
usual convention) and from log returns; Treynor and Black's appraisal ratio,
CAPM alpha over residual volatility, from an OLS regression of monthly excess
returns on the market's; and the 120-month variance ratio of cumulative log
active returns (overlapping windows; 1 under independence).

The 70% VTI / 30% AVUV preset's beta of 1.07 comes from mix_beta.py.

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
# 70% VTI / 30% AVUV against VTI, Oct 2019 to Sep 2026 (mix_beta.py): tracking
# error 4.57% (quant-investing-factor-risk-models), beta 1.068 rounded.
MIX_TE = 0.046
MIX_BETA = 1.07


def sup_abs_bm_cdf(x: float) -> float:
    """P(sup_{0<=t<=1} |W_t| < x) for a standard Brownian motion."""
    if x < 0.1:
        return 0.0
    total = 0.0
    for k in range(60):
        j = 2 * k + 1
        total += (-1) ** k / j * math.exp(-j * j * math.pi**2 / (8 * x * x))
    return 4 / math.pi * total


def simpson(f, a: float, b: float, n: int = 2000) -> float:
    h = (b - a) / n
    acc = f(a) + f(b)
    for i in range(1, n):
        acc += (4 if i % 2 else 2) * f(a + i * h)
    return acc * h / 3


def expected_simple_mdd(s: float) -> float:
    """E[1 - exp(-s M)], M = sup|W| on [0, 1]: expected maximum drawdown in wealth
    terms of a driftless Brownian motion whose log spread over the horizon is s."""
    if s <= 0:
        return 0.0
    return simpson(lambda x: s * math.exp(-s * x) * (1 - sup_abs_bm_cdf(x)), 0.0, 12.0)


def model(
    w: float, te: float, a: float, years: float, erp=ERP, sigma=SIGMA, beta=1.0
) -> dict:
    te = max(te, abs(beta - 1) * sigma)  # TE cannot be below the beta part
    gamma = erp / (w * sigma * sigma)
    extra = te * te + 2 * (beta - 1) * sigma * sigma
    dce = w * a - 0.5 * gamma * w * w * extra
    breakeven = (beta - 1) * erp + 0.5 * erp * (te / sigma) ** 2
    edge = w * a - 0.5 * w * w * extra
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
        "beta": beta,
        "gamma": gamma,
        "beta_part": (beta - 1) * erp,
        "stock_vol": math.sqrt(sigma * sigma + extra),
        "ce_change": dce,
        "breakeven": breakeven,
        "median_growth_drag": -edge,
        "log_edge": edge,
        "p16": math.exp(edge * years - spread) - 1,
        "p50": math.exp(edge * years) - 1,
        "p84": math.exp(edge * years + spread) - 1,
        "p_trail": p_trail,
        "mdd_zero_edge_log": mdd_log,
        "mdd_zero_edge_log_in_wealth": 1 - math.exp(-mdd_log),
        "mdd_zero_edge_simple": expected_simple_mdd(spread),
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


def capm(port: list[float], bench: list[float], rf: list[float]) -> dict:
    """OLS of monthly portfolio excess returns on the benchmark's; annualized."""
    y = [p - r for p, r in zip(port, rf)]
    x = [b - r for b, r in zip(bench, rf)]
    n = len(y)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((v - mx) ** 2 for v in x)
    sxy = sum((u - mx) * (v - my) for u, v in zip(x, y))
    beta = sxy / sxx
    alpha_m = my - beta * mx
    resid = [v - alpha_m - beta * u for u, v in zip(x, y)]
    omega = math.sqrt(sum(e * e for e in resid) / (n - 2)) * math.sqrt(12)
    arith = [p - b for p, b in zip(port, bench)]
    arith_mean = sum(arith) / n * 12
    arith_te = stdev(arith) * math.sqrt(12)
    return {
        "beta": beta,
        "alpha": alpha_m * 12,
        "omega": omega,
        "appraisal_ratio": alpha_m * 12 / omega,
        "active_arith_per_year": arith_mean,
        "te_arith": arith_te,
        "information_ratio_arith": arith_mean / arith_te,
    }


def variance_ratio(active: list[float], q: int = 120) -> float:
    """Variance of overlapping q-month sums over q times the monthly variance."""
    cum = [0.0]
    for v in active:
        cum.append(cum[-1] + v)
    sums = [cum[i + q] - cum[i] for i in range(len(active) - q + 1)]
    m = sum(sums) / len(sums)
    var_q = sum((v - m) ** 2 for v in sums) / (len(sums) - 1)
    return var_q / (q * stdev(active) ** 2)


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
        "information_ratio_log": mean / te,
        "variance_ratio_120": variance_ratio(active),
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
        "expected_mdd_zero_drift_simple": expected_simple_mdd(te * math.sqrt(years)),
        "expected_mdd_zero_drift_log_in_wealth": 1
        - math.exp(-math.sqrt(math.pi / 2) * te * math.sqrt(years)),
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
    mdd_simple = expected_simple_mdd(s)
    print(
        f"fn4: E[max rel DD] = sqrt(pi/2) x 6% x sqrt(20) = {mdd:.3f} log "
        f"(1 - exp(-E) = {1 - math.exp(-mdd):.1%}); expected simple {mdd_simple:.1%}"
    )
    em = simpson(lambda x: 1 - sup_abs_bm_cdf(x), 0.0, 12.0)
    print(f"check: E[sup|W|] on [0,1] by series {em:.10f} vs sqrt(pi/2) {math.sqrt(math.pi / 2):.10f}")
    results["footnotes"] = {
        "fn3_total_vol": fn3,
        "fn4_log_sd": s,
        "fn4_wealth_low": math.exp(-s) - 1,
        "fn4_wealth_high": math.exp(s) - 1,
        "fn4_mdd_log": mdd,
        "fn4_mdd_log_in_wealth": 1 - math.exp(-mdd),
        "fn4_mdd_simple": mdd_simple,
    }

    print("\n== Calculator test vectors ==")
    vectors = [model(1.0, 0.04, 0.0, 20), model(0.6, 0.08, 0.0, 20), model(1.0, 0.06, 0.01, 20)]
    for v in vectors:
        print({k: round(x, 6) for k, x in v.items() if isinstance(x, float)})
    results["vectors"] = vectors
    print("Beta at 4.6% tracking error, 100% stocks, no expected return over the market:")
    beta_vectors = [model(1.0, MIX_TE, 0.0, 20, beta=b) for b in (0.9, 1.0, 1.1, 1.2)]
    for v in beta_vectors:
        print(
            f"  beta {v['beta']:.2f}: break-even {v['breakeven']:+.3%}/yr (beta part {v['beta_part']:+.3%}) "
            f"CE {v['ce_change']:+.3%}/yr"
        )
    mixv = model(1.0, MIX_TE, 0.0, 20, beta=MIX_BETA)
    print(
        f"70/30 VTI/AVUV preset (TE {MIX_TE:.1%}, beta {MIX_BETA}): break-even {mixv['breakeven']:.3%}/yr, "
        f"of which beta {mixv['beta_part']:.3%} and tracking error {mixv['breakeven'] - mixv['beta_part']:.3%}; "
        f"CE at 0.5% expected {model(1.0, MIX_TE, 0.005, 20, beta=MIX_BETA)['ce_change']:+.3%}/yr"
    )
    clamp = model(1.0, 0.01, 0.0, 20, beta=1.2)
    print(f"Clamp: beta 1.2 with 1% TE uses TE {clamp['te']:.4f} (|beta-1| x sigma)")
    results["beta_vectors"] = beta_vectors + [mixv, clamp]
    ir = 0.01 / 0.08
    print(f"Edge detection: a 1% edge at 8% TE is IR {ir:.3f}; (1.96/IR)^2 = {(1.96 / ir) ** 2:.0f} years")
    results["edge_detection_years"] = (1.96 / ir) ** 2

    print("\n== B. US small value vs. the market (Ken French, before costs) ==")
    ff = read_block(DATA / "F-F_Research_Data_Factors.csv", "Mkt-RF")
    six = read_block(DATA / "6_Portfolios_2x3.csv", "SMALL LoBM")
    months = sorted(set(ff) & set(six))
    mkt = [(ff[t][0] + ff[t][3]) / 100 for t in months]
    rf = [ff[t][3] / 100 for t in months]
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
        st["capm"] = capm(port[start:], mkt[start:], rf[start:])
        ms = months[start:]
        st["end_vs_2006_03"] = math.exp(st["rel_log_path"][-1] - level_at(st, ms, "200603")) - 1
        st["end_vs_2020_09"] = math.exp(st["rel_log_path"][-1] - level_at(st, ms, "202009")) - 1
        print(
            f"{label}: {st['first']}-{st['last']} TE {st['te']:.2%} active {st['active_log_per_year']:+.2%}/yr "
            f"IR(log) {st['information_ratio_log']:.2f} | worst rel DD {st['worst_rel_drawdown_simple']:.1%} "
            f"({st['worst_peak']} to {st['worst_trough']}) | longest below peak "
            f"{st['longest_below_peak_years']:.1f}y ({st['longest_below_peak_from']} to {st['longest_below_peak_to']}) | "
            f"end vs Mar 2006 {st['end_vs_2006_03']:+.1%}, vs Sep 2020 {st['end_vs_2020_09']:+.1%} | "
            f"10y windows trailing {st['share_10y_windows_trailing']:.1%} of {st['n_10y_windows']} | "
            f"zero-drift E[max rel DD] {st['expected_mdd_zero_drift_simple']:.1%} "
            f"(1 - exp(-E[log DD]) {st['expected_mdd_zero_drift_log_in_wealth']:.1%}) | "
            f"VR(120) {st['variance_ratio_120']:.2f}"
        )
        c = st["capm"]
        print(
            f"    arithmetic active {c['active_arith_per_year']:+.2%}/yr, TE {c['te_arith']:.2%}, "
            f"IR(arith) {c['information_ratio_arith']:.2f} | CAPM beta {c['beta']:.3f}, "
            f"alpha {c['alpha']:+.2%}/yr, residual vol {c['omega']:.2%}, alpha/omega {c['appraisal_ratio']:.2f}"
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
