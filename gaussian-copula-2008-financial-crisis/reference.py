"""Gaussian vs Student-t copula tail dependence and tranche losses.

Supports https://summitward.com/learn/gaussian-copula-2008-financial-crisis.

Every figure here is a model output from stated, hypothetical inputs. Nothing
is calibrated to a real CDO. The script writes output/reference.json, which
the guide quotes and which the site's TypeScript implementation
(web/src/lib/copula-math.ts) is tested against.

Needs numpy and scipy:

    pip install numpy scipy
    python3 reference.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy import integrate, stats

OUT = Path(__file__).resolve().parent / "output"


def gaussian_joint(q, rho):
    """C(q, q) for the Gaussian copula."""
    x = stats.norm.ppf(q)
    cov = [[1, rho], [rho, 1]]
    return float(stats.multivariate_normal(mean=[0, 0], cov=cov).cdf([x, x]))


def t_joint(q, rho, nu):
    """C(q, q) for the t copula, integrating over the chi-square mixing variable."""
    x = stats.t.ppf(q, nu)
    mvn = stats.multivariate_normal(mean=[0, 0], cov=[[1, rho], [rho, 1]])

    def f(w):
        s = x * np.sqrt(w / nu)
        return mvn.cdf([s, s]) * stats.chi2.pdf(w, nu)

    val, _ = integrate.quad(f, 0, 400, limit=400)
    return float(val)


def t_tail_dependence(rho, nu):
    return float(2 * stats.t.cdf(-np.sqrt((nu + 1) * (1 - rho) / (1 + rho)), nu + 1))


def _legendre(n, lo, hi):
    x, w = np.polynomial.legendre.leggauss(n)
    return (hi - lo) / 2 * x + (hi + lo) / 2, (hi - lo) / 2 * w


def tranche_losses(rho, copula, nu=4, n=100, pd=0.02, recovery=0.4, tranches=()):
    """Expected tranche principal loss for a finite pool, one-factor model.

    Gaussian: X_i = sqrt(rho) M + sqrt(1-rho) e_i, default if X_i <= Phi^-1(pd).
    t: the same latent variables divided by sqrt(W/nu), W ~ chi2(nu), default if
    below T_nu^-1(pd). Conditional on M (and W) defaults are binomial.

    M is integrated with 400 Gauss-Legendre nodes on [-10, 10]; W with 300
    Gauss-Legendre nodes over its CDF. Doubling both changes no senior-tranche
    value by more than 0.015% of itself. (An earlier 96-node Gauss-Hermite rule
    was off by up to 1% in the 20-100% tranche.)
    """
    ks = np.arange(n + 1)
    loss = ks / n * (1 - recovery)
    m_nodes, m_w = _legendre(400, -10.0, 10.0)
    m_w = m_w * stats.norm.pdf(m_nodes)

    def pk_given(threshold_scaled):
        pm = stats.norm.cdf(
            (threshold_scaled - np.sqrt(rho) * m_nodes) / np.sqrt(1 - rho)
        )
        pm = np.clip(pm, 1e-300, 1 - 1e-16)
        return (stats.binom.pmf(ks[None, :], n, pm[:, None]) * m_w[:, None]).sum(0)

    if copula == "gaussian":
        pk = pk_given(stats.norm.ppf(pd)) if rho > 0 else stats.binom.pmf(ks, n, pd)
    else:
        thr = stats.t.ppf(pd, nu)
        u, wu = _legendre(300, 0.0, 1.0)
        w = stats.chi2.ppf(u, nu)
        pk = sum(wi * pk_given(thr * np.sqrt(wv / nu)) for wv, wi in zip(w, wu))

    out = {"pool_expected_loss": float((pk * loss).sum())}
    for a, d in tranches:
        ell = np.clip(loss - a, 0, d - a) / (d - a)
        out[f"{a:g}-{d:g}"] = {
            "expected_loss": float((pk * ell).sum()),
            "prob_any_loss": float(pk[ell > 0].sum()),
        }
    return out


def main():
    OUT.mkdir(exist_ok=True)
    rho, nu = 0.5, 4
    res = {
        "inputs": {"rho": rho, "nu": nu},
        "kendall_tau": float(2 / np.pi * np.arcsin(rho)),
        "t_tail_dependence": t_tail_dependence(rho, nu),
        "joint_tails": [],
        "conditional_curve": [],
        "tranches": [],
    }
    for q in (0.05, 0.01, 0.001):
        g, t = gaussian_joint(q, rho), t_joint(q, rho, nu)
        res["joint_tails"].append(
            {
                "q": q,
                "gaussian": g,
                "t": t,
                "ratio": t / g,
                "gaussian_conditional": g / q,
                "t_conditional": t / q,
            }
        )
    for q in np.geomspace(1e-4, 0.2, 25):
        res["conditional_curve"].append(
            {
                "q": float(q),
                "gaussian": gaussian_joint(q, rho) / q,
                "t": t_joint(q, rho, nu) / q,
            }
        )
    tranches = [(0, 0.03), (0.03, 0.07), (0.07, 0.10), (0.10, 0.20), (0.20, 1.0)]
    for r in (0.1, 0.3, 0.5):
        for c in ("gaussian", "t"):
            res["tranches"].append(
                {"rho": r, "copula": c, "nu": nu if c == "t" else None}
                | tranche_losses(r, c, nu=nu, tranches=tranches)
            )
    res["tranche_inputs"] = {
        "loans": 100,
        "pd": 0.02,
        "recovery": 0.4,
        "tranches": tranches,
    }
    # The guide's two-borrower example: 2% default probabilities
    res["two_borrowers_pd_2pct"] = {
        "independent": 0.02 * 0.02,
        "gaussian_rho0.3": gaussian_joint(0.02, 0.3),
        "t_rho0.3_nu4": t_joint(0.02, 0.3, nu),
    }
    res["t_tail_dependence_rho0.3"] = t_tail_dependence(0.3, nu)
    for row in res["tranches"]:
        assert abs(row["pool_expected_loss"] - 0.012) < 5e-6, row
    # Independence check
    res["independence_check"] = {
        "gaussian_rho0_q0.1": gaussian_joint(0.1, 0.0),
        "expected": 0.01,
    }
    # t approaches Gaussian as nu grows
    res["t_large_nu_q0.01_rho0.5"] = {
        "nu_200": t_joint(0.01, rho, 200),
        "gaussian": gaussian_joint(0.01, rho),
    }
    (OUT / "reference.json").write_text(json.dumps(res, indent=2))
    for row in res["joint_tails"]:
        print(row)
    print("lambda", res["t_tail_dependence"])
    for row in res["tranches"]:
        print(
            row["rho"],
            row["copula"],
            round(row["pool_expected_loss"], 5),
            {
                k: round(v["expected_loss"], 6)
                for k, v in row.items()
                if isinstance(v, dict)
            },
        )
    print(res["independence_check"], res["t_large_nu_q0.01_rho0.5"])


if __name__ == "__main__":
    main()
