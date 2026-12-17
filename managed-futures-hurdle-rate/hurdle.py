"""Closed-form hurdle rates for adding a diversifier by stacking or carving out.

Model (mean-variance utility with a tracking-error penalty):

    U(P) = mu_P - (g/2) * var_P - (l/2) * TE_P^2,   TE_P^2 = Var(R_P - R_B)

The benchmark B has excess return mu_B = S_B * s_B and volatility s_B. Risk
aversion is g = m * mu_B / s_B^2, so m = 1 makes the benchmark the investor's
preferred risk level, m < 1 means the investor would hold more risk if they
could (a leverage constraint binds), and m > 1 means the benchmark is riskier
than the investor wants. The tracking-error penalty is l = q * g.

A sleeve of size x of diversifier A (excess return mu_A, vol s_A, correlation
rho with B) is added two ways:

    stack:     R = R_B + x * R_A          (benchmark kept, A financed on top)
    carve-out: R = (1 - x) R_B + x R_A    (A replaces part of the benchmark)

All returns are annual excess returns over cash, net of the costs of each
implementation. Standard library only. Run: python3 hurdle.py
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent


@dataclass
class Inputs:
    s_b: float = 0.50  # benchmark Sharpe ratio
    vol_b: float = 0.10  # benchmark volatility
    vol_a: float = 0.10  # diversifier volatility
    rho: float = 0.0  # correlation of diversifier with benchmark
    x: float = 0.20  # sleeve size, fraction of portfolio
    q: float = 1.0  # tracking-error penalty relative to absolute risk penalty
    m: float = 1.0  # risk aversion relative to the level that makes B optimal

    @property
    def mu_b(self) -> float:
        return self.s_b * self.vol_b

    @property
    def gamma(self) -> float:
        return self.m * self.mu_b / self.vol_b**2

    @property
    def lam(self) -> float:
        return self.q * self.gamma


def swap_var(i: Inputs) -> float:
    """Variance of R_A - R_B (the carve-out's tracking error per unit x)."""
    return i.vol_b**2 + i.vol_a**2 - 2 * i.rho * i.vol_b * i.vol_a


def du_stack(i: Inputs, mu_a: float) -> float:
    g, lam, x = i.gamma, i.lam, i.x
    return (
        x * mu_a - g * x * i.rho * i.vol_b * i.vol_a - (g + lam) / 2 * x**2 * i.vol_a**2
    )


def du_carve(i: Inputs, mu_a: float) -> float:
    g, lam, x = i.gamma, i.lam, i.x
    dvar = (
        (x**2 - 2 * x) * i.vol_b**2
        + x**2 * i.vol_a**2
        + 2 * x * (1 - x) * i.rho * i.vol_b * i.vol_a
    )
    return x * (mu_a - i.mu_b) - g / 2 * dvar - lam / 2 * x**2 * swap_var(i)


def hurdle_stack(i: Inputs) -> float:
    """Net Sharpe ratio of A at which the stack leaves utility unchanged."""
    return du_root(lambda mu: du_stack(i, mu)) / i.vol_a


def hurdle_carve(i: Inputs) -> float:
    return du_root(lambda mu: du_carve(i, mu)) / i.vol_a


def du_root(f) -> float:
    """Both utilities are linear in mu_a: solve f(mu) = 0 from two points."""
    f0, f1 = f(0.0), f(1.0)
    return -f0 / (f1 - f0)


def carve_sharpe_to_match_stack(i: Inputs, s_a_stack: float) -> float:
    target = du_stack(i, s_a_stack * i.vol_a)
    f0, f1 = du_carve(i, 0.0), du_carve(i, 1.0)
    return (target - f0) / (f1 - f0) / i.vol_a


def optimal_stack(i: Inputs, mu_a: float) -> float:
    g, lam = i.gamma, i.lam
    x = (mu_a - g * i.rho * i.vol_b * i.vol_a) / ((g + lam) * i.vol_a**2)
    return max(0.0, x)


def optimal_carve(i: Inputs, mu_a: float) -> float:
    """Carve-out size that maximizes du_carve, clipped to [0, 1]."""
    g, lam = i.gamma, i.lam
    x = (mu_a - i.mu_b + g * (i.vol_b**2 - i.rho * i.vol_b * i.vol_a)) / (
        (g + lam) * swap_var(i)
    )
    return min(1.0, max(0.0, x))


def best_sizes(i: Inputs, mu_a: float, stack_extra: float = 0.0) -> dict:
    """Stack and carve-out each at its own best size, and their utility changes."""
    xs = optimal_stack(i, mu_a - stack_extra)
    xc = optimal_carve(i, mu_a)
    du_s = du_stack(Inputs(**{**asdict(i), "x": xs}), mu_a - stack_extra)
    du_c = du_carve(Inputs(**{**asdict(i), "x": xc}), mu_a)
    return {"x_stack": xs, "x_carve": xc, "du_stack": du_s, "du_carve": du_c}


def break_cost_at_best(i: Inputs, mu_a: float) -> float:
    """Stacking cost at which the two best-sized implementations tie (m = 1).

    At m = 1 the carve-out numerator equals the stack's before cost, N, and the
    stack wins while N - c > N * sigma_A / sqrt(V), i.e. c < N (1 - sigma_A / sqrt(V)).
    """
    n = mu_a - i.gamma * i.rho * i.vol_b * i.vol_a
    return n * (1 - i.vol_a / math.sqrt(swap_var(i)))


def stack_minus_carve(i: Inputs, stack_extra: float = 0.0) -> float:
    """Utility of stack minus carve-out (independent of mu_a).

    The first term is zero when the benchmark is the investor's preferred risk
    (m = 1); stack_extra is the yearly cost per sleeve dollar of stacking.
    """
    return (
        i.x * (1 - i.m) * i.mu_b
        - i.x * stack_extra
        + (i.gamma + i.lam) / 2 * i.x**2 * i.vol_b * (i.vol_b - 2 * i.rho * i.vol_a)
    )


def rho_break(i: Inputs, stack_extra: float = 0.0) -> float:
    """Correlation below which stacking beats carving out, whatever mu_a is."""
    g, lam = i.gamma, i.lam
    return (
        i.vol_b + 2 * ((1 - i.m) * i.mu_b - stack_extra) / ((g + lam) * i.x * i.vol_b)
    ) / (2 * i.vol_a)


def portfolio(i: Inputs, mu_a: float) -> dict:
    x, sb, sa, r = i.x, i.vol_b, i.vol_a, i.rho
    var_s = sb**2 + x**2 * sa**2 + 2 * x * r * sb * sa
    var_c = (1 - x) ** 2 * sb**2 + x**2 * sa**2 + 2 * x * (1 - x) * r * sb * sa
    mu_s = i.mu_b + x * mu_a
    mu_c = (1 - x) * i.mu_b + x * mu_a
    return {
        "stack": {
            "mu": mu_s,
            "vol": math.sqrt(var_s),
            "sharpe": mu_s / math.sqrt(var_s),
            "te": x * sa,
            "du": du_stack(i, mu_a),
        },
        "carve": {
            "mu": mu_c,
            "vol": math.sqrt(var_c),
            "sharpe": mu_c / math.sqrt(var_c),
            "te": x * math.sqrt(swap_var(i)),
            "du": du_carve(i, mu_a),
        },
    }


def sharpe_se(s: float, years: float) -> float:
    """Lo (2002) IID standard error of an annualized Sharpe ratio s estimated
    from monthly returns over `years` years.

    Lo's per-period formula is sqrt((1 + s_m^2 / 2) / n) for n observations of
    a per-period Sharpe ratio s_m. With s_m = s / sqrt(12) and n = 12 * years,
    scaling by sqrt(12) gives sqrt((1 + s^2 / 24) / years). The annual-data
    version, sqrt((1 + s^2 / 2) / years), overstates the error for monthly data.
    """
    return math.sqrt((1 + s**2 / 24) / years)


def years_to_separate(
    s_hi: float, s_lo: float, z: float = 1.96, z_power: float = 0.0
) -> float:
    """Years of data for a true s_hi to test above s_lo at the 5% level.

    z_power 0 gives even odds (50% power); 0.8416 gives 80% power.
    """
    return (z + z_power) ** 2 * (1 + s_hi**2 / 24) / (s_hi - s_lo) ** 2


# Calculator presets. mu_a is the trend return over cash after a standalone
# fund's fee; stack_extra is the added yearly cost per sleeve dollar of getting
# it through a stacked fund instead (0.25%: RSST's 0.99% fee minus a 0.85%
# standalone fund and the 0.03% index fund it replaces, plus about 0.15% of
# financing on the stacked fund's equity futures). Realized presets use
# live_funds.py output against the global 60/40, rounded as shown.
PRESETS = {
    "argument": dict(
        s_b=0.50, vol_b=0.10, vol_a=0.10, rho=0.0, mu_a=0.05, stack_extra=0.0
    ),
    # s_b 0.33: the 60/40 Sharpe ratio when stocks and bonds each have 0.30
    # (live_funds.json issuer_6040, VT and BND volatilities and correlation).
    "issuer_forward": dict(
        s_b=0.33, vol_b=0.10, vol_a=0.10, rho=0.0, mu_a=0.03, stack_extra=0.0025
    ),
    "aqmix_2010_2026": dict(
        s_b=0.65, vol_b=0.095, vol_a=0.099, rho=-0.23, mu_a=0.0337, stack_extra=0.0025
    ),
    "aqmix_2010_2021": dict(
        s_b=0.89, vol_b=0.089, vol_a=0.090, rho=-0.03, mu_a=0.0060, stack_extra=0.0025
    ),
    "asfyx_2010_2026": dict(
        s_b=0.67, vol_b=0.094, vol_a=0.123, rho=-0.02, mu_a=0.0300, stack_extra=0.0025
    ),
}


def preset_result(p: dict, x: float = 0.20, q: float = 1.0, m: float = 1.0) -> dict:
    i = Inputs(
        s_b=p["s_b"], vol_b=p["vol_b"], vol_a=p["vol_a"], rho=p["rho"], x=x, q=q, m=m
    )
    e = p["stack_extra"]
    mu = p["mu_a"]
    return {
        "hurdle_stack": hurdle_stack(i) + e / i.vol_a,
        "hurdle_carve": hurdle_carve(i),
        "du_stack": du_stack(i, mu - e),
        "du_carve": du_carve(i, mu),
        "x_star": optimal_stack(i, mu - e),
        "s_a": mu / i.vol_a,
    }


def pct(v: float) -> str:
    return f"{v * 100:+.2f}%"


def main() -> None:
    out: dict = {}
    base = Inputs()
    p = portfolio(base, 0.05)
    out["baseline"] = {
        "inputs": asdict(base),
        "hurdle_stack": hurdle_stack(base),
        "hurdle_carve": hurdle_carve(base),
        "carve_to_match_stack_0_50": carve_sharpe_to_match_stack(base, 0.50),
        "portfolio_at_sharpe_0_50": p,
        "stack_minus_carve": stack_minus_carve(base),
        "split_abs_part": base.gamma / 2 * base.x**2 * base.vol_b**2,
        "split_te_part": base.lam / 2 * base.x**2 * base.vol_b**2,
    }
    print("Baseline (S_B 0.50, equal 10% vols, rho 0, x 20%, q 1, m 1)")
    print(f"  stack hurdle            {hurdle_stack(base):.3f}")
    print(f"  carve-out hurdle        {hurdle_carve(base):.3f}")
    print(
        f"  carve Sharpe to match a 0.50 stack {carve_sharpe_to_match_stack(base, 0.5):.3f}"
    )
    for k in ("stack", "carve"):
        r = p[k]
        print(
            f"  {k:5s} at S_A 0.50: mu {r['mu'] * 100:.2f}% vol {r['vol'] * 100:.2f}% "
            f"Sharpe {r['sharpe']:.3f} TE {r['te'] * 100:.2f}% dU {pct(r['du'])}"
        )
    print(
        f"  stack minus carve {pct(stack_minus_carve(base))}: absolute-risk part "
        f"{pct(out['baseline']['split_abs_part'])}, tracking-error part "
        f"{pct(out['baseline']['split_te_part'])}"
    )

    print("\nStack minus carve-out does not depend on mu_A (baseline):")
    for mu in (0.0, 0.01, 0.03, 0.05, 0.08):
        print(
            f"  mu_A {mu * 100:.0f}%: stack {pct(du_stack(base, mu))} "
            f"carve {pct(du_carve(base, mu))}"
        )

    print("\nRisk level m (gamma relative to the benchmark-optimal level):")
    out["m_sweep"] = []
    for m in (0.5, 0.75, 1.0, 1.5, 2.0):
        i = Inputs(m=m)
        first = i.x * (i.mu_b - i.gamma * i.vol_b**2)
        row = {
            "m": m,
            "hurdle_stack": hurdle_stack(i),
            "hurdle_carve": hurdle_carve(i),
            "carve_first_order_cost": first,
            "stack_minus_carve_at_0_50": du_stack(i, 0.05) - du_carve(i, 0.05),
            "du_stack_at_0_50": du_stack(i, 0.05),
            "du_carve_at_0_50": du_carve(i, 0.05),
            "rho_break": rho_break(i),
        }
        out["m_sweep"].append(row)
        print(
            f"  m {m:.2f}: stack {row['hurdle_stack']:.3f} carve {row['hurdle_carve']:.3f} "
            f"first-order carve cost {pct(first)} stack-carve {pct(row['stack_minus_carve_at_0_50'])} "
            f"(stack {pct(row['du_stack_at_0_50'])}, carve {pct(row['du_carve_at_0_50'])}) "
            f"rho break {row['rho_break']:+.3f}"
        )

    print("\nStack minus carve-out with a 0.25% stacking cost (m 1):")
    out["cost_gap"] = []
    for rho in (0.0, -0.2):
        for x in (0.05, 0.10, 0.15, 0.20):
            i = Inputs(x=x, rho=rho)
            row = {
                "rho": rho,
                "x": x,
                "gap": stack_minus_carve(i, 0.0025),
                "rho_break": rho_break(i, 0.0025),
            }
            out["cost_gap"].append(row)
            print(
                f"  rho {rho:+.1f} x {x * 100:.0f}%: stack-carve {pct(row['gap'])}, "
                f"rho break {row['rho_break']:+.3f}"
            )

    print("\nMeasured correlation (-0.2), baseline otherwise:")
    i = Inputs(rho=-0.2)
    out["rho_minus_0_2"] = {
        "hurdle_stack": hurdle_stack(i),
        "hurdle_carve": hurdle_carve(i),
        "x_star_at_0_25": optimal_stack(i, 0.025),
        "x_star_at_0_25_costed": optimal_stack(i, 0.025 - 0.0025),
    }
    print(
        f"  stack {hurdle_stack(i):.3f} carve {hurdle_carve(i):.3f} x* at 0.25 "
        f"{optimal_stack(i, 0.025) * 100:.1f}% (after 0.25% cost {optimal_stack(i, 0.0225) * 100:.1f}%)"
    )
    i = Inputs()
    out["x_star_at_0_25"] = optimal_stack(i, 0.025)
    print(f"  zero correlation: x* at 0.25 {optimal_stack(i, 0.025) * 100:.1f}%")

    print("\nCorrelation sweep (baseline otherwise):")
    out["rho_sweep"] = []
    for rho in (-0.5, -0.3, 0.0, 0.3, 0.5, 0.7):
        i = Inputs(rho=rho)
        row = {"rho": rho, "stack": hurdle_stack(i), "carve": hurdle_carve(i)}
        out["rho_sweep"].append(row)
        print(f"  rho {rho:+.1f}: stack {row['stack']:+.3f} carve {row['carve']:+.3f}")
    print(
        f"  stacking wins when rho < s_B/(2 s_A) = {base.vol_b / (2 * base.vol_a):.2f}"
    )

    print("\nSleeve size sweep:")
    out["x_sweep"] = []
    for x in (0.05, 0.10, 0.20, 0.30, 0.40):
        i = Inputs(x=x)
        row = {"x": x, "stack": hurdle_stack(i), "carve": hurdle_carve(i)}
        out["x_sweep"].append(row)
        print(f"  x {x:.2f}: stack {row['stack']:.3f} carve {row['carve']:.3f}")

    print("\nTracking-error aversion q:")
    out["q_sweep"] = []
    for q in (0.0, 0.5, 1.0, 2.0, 4.0):
        i = Inputs(q=q)
        row = {"q": q, "stack": hurdle_stack(i), "carve": hurdle_carve(i)}
        out["q_sweep"].append(row)
        print(f"  q {q:.1f}: stack {row['stack']:.3f} carve {row['carve']:.3f}")

    print("\nVolatility ratio k = s_A/s_B (s_B 10%):")
    out["k_sweep"] = []
    for k in (0.5, 1.0, 1.5, 2.0):
        i = Inputs(vol_a=0.10 * k)
        row = {"k": k, "stack": hurdle_stack(i), "carve": hurdle_carve(i)}
        out["k_sweep"].append(row)
        print(f"  k {k:.1f}: stack {row['stack']:.3f} carve {row['carve']:.3f}")

    print("\nOptimal stack size x* (baseline):")
    out["x_star"] = []
    for s_a in (0.0, 0.10, 0.20, 0.30, 0.50):
        xs = optimal_stack(base, s_a * base.vol_a)
        out["x_star"].append({"s_a": s_a, "x_star": xs})
        print(f"  S_A {s_a:.2f}: x* {xs * 100:.0f}%")

    print("\nBest stack size by trend Sharpe and correlation, 0.25% stacking cost:")
    out["x_star_scenarios"] = []
    for s_a in (0.0, 0.10, 0.20, 0.30, 0.50):
        row = {"s_a": s_a}
        for rho in (0.0, -0.2):
            i = Inputs(rho=rho)
            row[f"rho_{rho:+.1f}"] = optimal_stack(i, s_a * i.vol_a - 0.0025)
        out["x_star_scenarios"].append(row)
        print(
            f"  S_A {s_a:.2f}: rho 0 {row['rho_+0.0'] * 100:4.1f}%  "
            f"rho -0.2 {row['rho_-0.2'] * 100:4.1f}%"
        )

    print("\nStack hurdle by stacking cost (baseline, x 20%):")
    out["cost_hurdle"] = []
    for c in (0.0, 0.0025, 0.005, 0.01):
        h = hurdle_stack(base) + c / base.vol_a
        out["cost_hurdle"].append({"cost": c, "hurdle_stack": h})
        print(f"  cost {c * 100:.2f}%: stack needs {h:.3f}")

    print("\nEach implementation at its own best size (baseline otherwise):")
    out["best_sizes"] = []
    for s_a, c in (
        (0.25, 0.0),
        (0.25, 0.0025),
        (0.25, 0.005),
        (0.25, 0.01),
        (0.50, 0.0),
    ):
        r = best_sizes(base, s_a * base.vol_a, c)
        r.update(s_a=s_a, cost=c)
        r["winner"] = "stack" if r["du_stack"] >= r["du_carve"] else "carve"
        out["best_sizes"].append(r)
        print(
            f"  S_A {s_a:.2f} cost {c * 100:.2f}%: stack {r['x_stack'] * 100:4.1f}% "
            f"({pct(r['du_stack'])}), carve-out {r['x_carve'] * 100:4.1f}% "
            f"({pct(r['du_carve'])}) -> {r['winner']}"
        )
    bc = break_cost_at_best(base, 0.025)
    out["break_cost_at_best_s_a_0_25"] = bc
    out["break_cost_share_of_mu"] = bc / 0.025
    print(
        f"  tie at a stacking cost of {bc * 100:.2f}% for S_A 0.25 "
        f"({bc / 0.025 * 100:.0f}% of the trend's expected return)"
    )

    s_6040 = json.loads((HERE / "live_funds.json").read_text())["issuer_6040"][
        "sharpe_6040"
    ]
    issuer = Inputs(s_b=round(s_6040, 2))
    out["issuer_forward"] = {
        "s_b": issuer.s_b,
        "hurdle_stack": hurdle_stack(issuer),
        "hurdle_carve": hurdle_carve(issuer),
        "x_star_at_0_30": optimal_stack(issuer, 0.30 * issuer.vol_a),
        "x_star_at_0_30_costed": optimal_stack(issuer, 0.30 * issuer.vol_a - 0.0025),
    }
    print(
        f"\nIssuer forward assumptions (stocks, bonds and trend each Sharpe 0.30; 60/40 "
        f"Sharpe {issuer.s_b:.2f}; equal 10% vols): stack hurdle "
        f"{hurdle_stack(issuer):.3f}, carve {hurdle_carve(issuer):.3f}, x* at 0.30 "
        f"{optimal_stack(issuer, 0.03) * 100:.1f}% (after 0.25% cost "
        f"{optimal_stack(issuer, 0.0275) * 100:.1f}%)"
    )

    print(
        "\nSharpe-ratio sampling error (Lo 2002, IID monthly data), true Sharpe 0.50:"
    )
    out["sharpe_se"] = []
    for yrs in (5, 10, 17, 20, 50, 100):
        se = sharpe_se(0.5, yrs)
        out["sharpe_se"].append(
            {"years": yrs, "se": se, "lo": 0.5 - 1.96 * se, "hi": 0.5 + 1.96 * se}
        )
        print(
            f"  {yrs:3d} years: SE {se:.3f}, 95% band {0.5 - 1.96 * se:+.2f} to {0.5 + 1.96 * se:+.2f}"
        )
    sep = years_to_separate(0.30, 0.10)
    out["years_to_separate_0_30_from_0_10"] = sep
    out["separation"] = {}
    for hi, lo in ((0.30, 0.10), (0.10, 0.0)):
        for lab, zp in (("even_odds", 0.0), ("power_80", 0.8416)):
            yrs = years_to_separate(hi, lo, z_power=zp)
            out["separation"][f"{hi:.2f}_vs_{lo:.2f}_{lab}"] = yrs
            print(
                f"  years for a true {hi:.2f} to test above {lo:.2f} at 5%, {lab}: {yrs:.0f}"
            )

    # Decomposition check: correlation decides whether a low Sharpe passes.
    # Sharpe ratios and correlations from decompose.json Part A (gross,
    # Feb 2008 to Nov 2026), rounded to two decimals as quoted in the guide.
    dj = json.loads((HERE / "decompose.json").read_text())["part_a"]["variants"]
    out["decompose_check"] = {}
    print(
        "\nDecomposition variants through the stack hurdle (S_B 0.50, x 20%, equal vols):"
    )
    for name, key in (
        ("passive_long", "1_passive"),
        ("trend_sign", "3_trend_sign"),
        ("trend_volscaled", "4_trend_volscaled"),
    ):
        s_a, rho = round(dj[key]["sharpe"], 2), round(dj[key]["corr_6040"], 2)
        h = hurdle_stack(Inputs(rho=rho))
        out["decompose_check"][name] = {"s_a": s_a, "rho": rho, "hurdle_stack": h}
        print(
            f"  {name:16s} Sharpe {s_a:.2f} corr {rho:+.2f} needs {h:+.3f} -> {'passes' if s_a > h else 'fails'}"
        )

    print("\nCalculator presets (x 20%, q 1, m 1):")
    out["presets"] = {}
    for name, p in PRESETS.items():
        r = preset_result(p)
        out["presets"][name] = {"inputs": p, **r}
        print(
            f"  {name:16s} S_A {r['s_a']:.3f} stack hurdle {r['hurdle_stack']:.4f} carve "
            f"{r['hurdle_carve']:.4f} dU stack {pct(r['du_stack'])} carve {pct(r['du_carve'])} "
            f"x* {r['x_star'] * 100:.1f}%"
        )

    (HERE / "hurdle.json").write_text(json.dumps(out, indent=2))
    print("\nWrote hurdle.json")


if __name__ == "__main__":
    main()
