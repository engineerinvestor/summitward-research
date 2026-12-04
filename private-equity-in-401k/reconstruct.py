"""Reconstruct Vanguard's private-asset target-date projections.

Supports https://summitward.com/learn/private-equity-in-401k.

Standard library only. Inputs are typed in from:

- Vanguard, "Private assets in defined contribution plans: Benefits, risks,
  and implications," October 2025, Figure 3 and footnotes 7 and 10.
- Cambridge Associates, "US Private Equity: Index and Selected Benchmark
  Statistics," June 30, 2026, pooled horizon returns against the Russell 3000
  modified public market equivalent (mPME).
- AQR (Ilmanen, Chandra and McQuinn, Journal of Alternative Investments,
  Winter 2020), forward-looking net-of-fee edge of U.S. private equity over
  public equity, about 0.8 percentage points.

Run: python3 reconstruct.py   (writes results.json next to this file)
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Vanguard's modeled worker (footnote 10): starts saving at 25 with $52,000 of
# earnings, retires at 65, saving rate rises from 8.8% to 12%. Earnings grow
# with the SSA average wage index; we use a constant rate instead.
START_PAY = 52_000.0
YEARS = 40
RATE_START = 0.088
RATE_END = 0.12
WAGE_GROWTH = 0.03  # our assumption; reproduces Figure 3 within 1%

# Figure 3: median projected annual return net of fees, and published balance.
FIG3 = {
    "passive": {"ret": 0.069, "balance": 1_487_000, "private_share": 0.0},
    "active": {"ret": 0.071, "balance": 1_541_000, "private_share": 0.0},
    "private_10": {"ret": 0.074, "balance": 1_649_000, "private_share": 0.10},
    "private_20": {"ret": 0.078, "balance": 1_812_000, "private_share": 0.20},
}

# Cambridge Associates, June 30, 2026: PE pooled horizon return, Russell 3000
# mPME, and the published spread in basis points.
CAMBRIDGE = {
    "3y": (7.48, 20.31, -1282),
    "5y": (7.16, 12.95, -579),
    "10y": (15.01, 15.38, -36),
    "15y": (14.35, 14.12, 23),
    "20y": (12.88, 11.42, 147),
    "25y": (12.77, 10.48, 229),
}
AQR_FORWARD_EDGE = 0.8  # percentage points, net of fees


def saving_rate(year: int, years: int = YEARS) -> float:
    """Linear ramp from RATE_START in year 0 to RATE_END in the last year."""
    if years <= 1:
        return RATE_START
    return RATE_START + (RATE_END - RATE_START) * year / (years - 1)


def balance_at_retirement(
    ret: float,
    years: int = YEARS,
    wage_growth: float = WAGE_GROWTH,
    start_pay: float = START_PAY,
) -> float:
    """Year-end contributions, constant net return."""
    bal = 0.0
    for t in range(years):
        pay = start_pay * (1 + wage_growth) ** t
        bal = bal * (1 + ret) + pay * saving_rate(t, years)
    return bal


def main() -> None:
    out: dict = {"assumptions": {"wage_growth": WAGE_GROWTH, "years": YEARS}}

    print("1. Figure 3 reproduced with constant returns and 3% wage growth")
    print(f"   {'case':<11}{'return':>8}{'Vanguard':>12}{'model':>12}{'error':>8}")
    fig3 = {}
    for name, row in FIG3.items():
        model = balance_at_retirement(row["ret"])
        err = model / row["balance"] - 1
        fig3[name] = {
            "return": row["ret"],
            "vanguard_balance": row["balance"],
            "model_balance": round(model),
            "error_pct": round(100 * err, 2),
        }
        print(
            f"   {name:<11}{row['ret']:>8.1%}{row['balance']:>12,}"
            f"{model:>12,.0f}{err:>8.2%}"
        )
    out["figure3"] = fig3

    gain_pub = FIG3["private_20"]["balance"] / FIG3["passive"]["balance"] - 1
    gain_act = FIG3["private_20"]["balance"] / FIG3["active"]["balance"] - 1
    print(
        f"   Published gain of the 20% case: {gain_pub:.1%} vs passive, "
        f"{gain_act:.1%} vs active"
    )

    print("\n2. Wage-growth sensitivity of the 20%-private gain over passive")
    wage_sens = {}
    for g in (0.02, 0.03, 0.04):
        p = balance_at_retirement(0.069, wage_growth=g)
        q = balance_at_retirement(0.078, wage_growth=g)
        wage_sens[f"{g:.0%}"] = round(100 * (q / p - 1), 1)
        print(f"   wage growth {g:.0%}: +{q / p - 1:.1%}")
    out["wage_growth_sensitivity_pct"] = wage_sens

    print("\n3. Sleeve edge implied by Figure 3 (footnote 7: the private sleeve")
    print("   sits inside an otherwise all-passive glide path)")
    implied = {}
    for name in ("private_10", "private_20"):
        w = FIG3[name]["private_share"]
        gap = FIG3[name]["ret"] - FIG3["passive"]["ret"]
        # Returns are published to 0.1 point, so the gap is +/- 0.1 point.
        lo, hi = (gap - 0.001) / w, (gap + 0.001) / w
        implied[name] = {
            "portfolio_gap_pts": round(100 * gap, 2),
            "sleeve_edge_pts": round(100 * gap / w, 2),
            "rounding_range_pts": [round(100 * lo, 2), round(100 * hi, 2)],
        }
        print(
            f"   {name}: portfolio gap {gap:.1%} / weight {w:.0%} = "
            f"{gap / w:.1%} a year (rounding range {lo:.1%} to {hi:.1%})"
        )
    out["implied_sleeve_edge"] = implied

    print(
        "\n4. Cambridge Associates spreads (PE minus Russell 3000 mPME), June 30, 2026"
    )
    out["cambridge_spread_pts"] = {}
    for h, (pe, pme, bps) in CAMBRIDGE.items():
        out["cambridge_spread_pts"][h] = bps / 100
        print(f"   {h:>4}: PE {pe:5.2f}%  mPME {pme:5.2f}%  spread {bps / 100:+.2f}")

    print("\n5. Change in the age-65 balance for Vanguard's modeled worker")
    print("   (public net return 6.9%; sleeve edge applied to the private share)")
    edges = {
        "Cambridge 10-year spread": -0.36,
        "Zero edge": 0.0,
        "AQR forward estimate": AQR_FORWARD_EDGE,
        "Cambridge 20-year spread": 1.47,
        "Cambridge 25-year spread": 2.29,
        "Vanguard 20% case (implied)": 4.5,
        "Two points behind": -2.0,
    }
    base = balance_at_retirement(0.069)
    table = {}
    print(f"   {'edge (pts)':<32}{'10% sleeve':>12}{'20% sleeve':>12}")
    for label, e in sorted(edges.items(), key=lambda kv: kv[1]):
        row = {}
        for w in (0.10, 0.20):
            bal = balance_at_retirement(0.069 + w * e / 100)
            row[f"{int(w * 100)}%"] = round(100 * (bal / base - 1), 1)
        table[label] = {"edge_pts": e, **row}
        print(
            f"   {label + f' ({e:+.2f})':<32}{row['10%']:>11.1f}%{row['20%']:>11.1f}%"
        )
    out["sensitivity_pct"] = table

    print("\n6. Illustrative stale-NAV transfer")
    reported, true_value, exit_share = 100.0, 95.0, 0.10
    paid = reported * exit_share
    owned = true_value * exit_share
    transfer = paid - owned
    remaining_true = true_value - paid
    print(
        f"   Fund reports ${reported:.0f}, assets worth ${true_value:.0f}. "
        f"Leavers holding {exit_share:.0%} get ${paid:.2f} for a claim worth "
        f"${owned:.2f}; stayers' assets fall from ${true_value - owned:.2f} to "
        f"${remaining_true:.2f}, a {transfer / (true_value - owned):.2%} loss."
    )
    out["stale_nav"] = {
        "paid": paid,
        "owned": owned,
        "transfer": transfer,
        "stayer_loss_pct": round(100 * transfer / (true_value - owned), 2),
    }

    print("\n7. AR(1) appraisal smoothing, iid true returns")
    smooth = {}
    for theta in (0.25, 0.5, 0.75):
        vol_ratio = ((1 - theta) / (1 + theta)) ** 0.5
        smooth[str(theta)] = {
            "vol_ratio": round(vol_ratio, 3),
            "beta_ratio": round(1 - theta, 3),
        }
        print(
            f"   theta {theta:.2f}: reported volatility {vol_ratio:.0%} of true, "
            f"same-period beta {1 - theta:.0%} of true"
        )
    out["smoothing"] = smooth

    (HERE / "results.json").write_text(json.dumps(out, indent=2) + "\n")
    print("\nWrote results.json")


if __name__ == "__main__":
    main()
