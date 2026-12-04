"""Reconstruct Vanguard's private-asset target-date projections.

Supports https://summitward.com/learn/private-equity-in-401k.

Standard library only. Inputs are typed in from:

- Vanguard, "Private assets in defined contribution plans: Benefits, risks,
  and implications," October 2025, Figure 3 and footnotes 7 and 10.
- Cambridge Associates, "US Private Equity: Index and Selected Benchmark
  Statistics," June 30, 2026, page 3: pooled horizon returns against three
  modified public market equivalents (mPMEs): the Russell 3000, the Russell
  2000 and MSCI World/ACWI (gross; MSCI World to 1987, ACWI from 1988).
- AQR, "2026 Capital Market Assumptions for Major Asset Classes," January
  2026: 5-to-10-year expected real compound returns (Exhibits 6, A1, A3, A4,
  A6). U.S. buyouts are net of fees and as of September 30, 2025; the public
  estimates are as of December 31, 2025. AQR's 2020 paper (Ilmanen, Chandra
  and McQuinn) put the forward edge at about 0.8 points; kept as background.
- Vanguard, "An optimistic but measured outlook for private equity," February
  17, 2026: VCMM median 10-year nominal returns as of October 31, 2025, net of
  fund fees, zero manager alpha (chart description on the page).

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
# mPME, and the published spread ("value-add") in basis points.
CAMBRIDGE = {
    "3y": (7.48, 20.31, -1282),
    "5y": (7.16, 12.95, -579),
    "10y": (15.01, 15.38, -36),
    "15y": (14.35, 14.12, 23),
    "20y": (12.88, 11.42, 147),
    "25y": (12.77, 10.48, 229),
}
# The other two mPMEs in the same table: (mPME return, published value-add bp).
CAMBRIDGE_OTHER = {
    "MSCI World/ACWI": {
        "10y": (13.86, 115),
        "15y": (11.27, 309),
        "20y": (9.50, 338),
        "25y": (9.37, 340),
    },
    "Russell 2000": {
        "10y": (12.20, 281),
        "15y": (11.06, 329),
        "20y": (9.60, 328),
        "25y": (9.60, 316),
    },
}

# AQR 2026 expected real returns, percent a year.
AQR_2026 = {
    "U.S. buyouts (net of fees)": 4.2,
    "U.S. large-cap equity": 3.9,
    "Global equity": 4.2,
    "U.S. small-cap equity": 5.1,
    "U.S. private credit": 2.6,
    "U.S. high yield": 2.7,
}
AQR_BUYOUT_BUILD = {"gross_real": 7.1, "all_in_fees": 3.5, "net_bottom_up": 3.6,
                    "top_down_zero_alpha": 4.8}  # fmt: skip
AQR_2020_EDGE = 0.8  # background only

# Vanguard VCMM medians, nominal, percent a year (approximate, as published).
VANGUARD_2026 = {"Buyout": 8.0, "U.S. equity": 4.0, "Global equity": 5.0}

# Figure 3 fee ranges, basis points (interquartile, institutional classes).
FIG3_FEES_BP = {"passive": (6, 16), "private_20": (30, 75)}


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
    out["cambridge_other_spread_pts"] = {}
    for index, rows in CAMBRIDGE_OTHER.items():
        out["cambridge_other_spread_pts"][index] = {}
        print(f"   vs {index}:")
        for h, (pme, bps) in rows.items():
            out["cambridge_other_spread_pts"][index][h] = bps / 100
            print(f"   {h:>4}: mPME {pme:5.2f}%  spread {bps / 100:+.2f}")
    r3k_25 = CAMBRIDGE["25y"][1]
    acwi_25, acwi_bps = CAMBRIDGE_OTHER["MSCI World/ACWI"]["25y"]
    r3k_bps = CAMBRIDGE["25y"][2]
    geo = r3k_25 - acwi_25
    print(
        f"   25y decomposition: PE vs ACWI {acwi_bps / 100:+.2f} = PE vs Russell 3000 "
        f"{r3k_bps / 100:+.2f} + Russell 3000 vs ACWI mPME {geo:+.2f}"
    )
    out["decomposition_25y"] = {
        "pe_vs_acwi": acwi_bps / 100,
        "pe_vs_r3000": r3k_bps / 100,
        "r3000_vs_acwi_mpme": round(geo, 2),
    }

    print("\n4b. Forward estimates")
    aqr_edge = (
        AQR_2026["U.S. buyouts (net of fees)"] - AQR_2026["U.S. large-cap equity"]
    )
    aqr_edge_g = AQR_2026["U.S. buyouts (net of fees)"] - AQR_2026["Global equity"]
    vg_edge = VANGUARD_2026["Buyout"] - VANGUARD_2026["U.S. equity"]
    vg_edge_g = VANGUARD_2026["Buyout"] - VANGUARD_2026["Global equity"]
    for k, v in AQR_2026.items():
        print(f"   AQR 2026 {k:<28}{v:4.1f}% real")
    print(f"   AQR buyout minus U.S. large cap: {aqr_edge:+.1f} points")
    print(f"   AQR buyout minus global equity: {aqr_edge_g:+.1f} points")
    for k, v in VANGUARD_2026.items():
        print(f"   Vanguard VCMM {k:<14}about {v:3.0f}% nominal")
    print(f"   Vanguard buyout minus U.S. equity: about {vg_edge:+.0f} points")
    print(f"   Vanguard buyout minus global equity: about {vg_edge_g:+.0f} points")
    out["forecasts"] = {
        "aqr_2026": AQR_2026,
        "aqr_buyout_build": AQR_BUYOUT_BUILD,
        "aqr_buyout_minus_us_large": round(aqr_edge, 2),
        "aqr_buyout_minus_global": round(aqr_edge_g, 2),
        "aqr_2020_edge": AQR_2020_EDGE,
        "vanguard_2026": VANGUARD_2026,
        "vanguard_buyout_minus_us_equity": vg_edge,
        "vanguard_buyout_minus_global_equity": vg_edge_g,
    }

    print("\n4c. Fee identity: Delta R = w * Delta r_gross - Delta f")
    gap = FIG3["private_20"]["ret"] - FIG3["passive"]["ret"]
    w = FIG3["private_20"]["private_share"]
    lo_f = (FIG3_FEES_BP["private_20"][0] - FIG3_FEES_BP["passive"][0]) / 10_000
    hi_f = (FIG3_FEES_BP["private_20"][1] - FIG3_FEES_BP["passive"][1]) / 10_000
    g_lo, g_hi = (gap + lo_f) / w, (gap + hi_f) / w
    print(
        f"   20% fund costs {lo_f:.2%} to {hi_f:.2%} more than passive; "
        f"sleeve edge before fees {g_lo:.2%} to {g_hi:.2%}"
    )
    out["fee_identity"] = {
        "fee_gap_pts": [round(100 * lo_f, 2), round(100 * hi_f, 2)],
        "gross_sleeve_edge_pts": [round(100 * g_lo, 2), round(100 * g_hi, 2)],
    }

    print("\n5. Change in the age-65 balance for Vanguard's modeled worker")
    print("   (public net return 6.9%; sleeve edge applied to the private share)")
    edges = {
        "Two points behind": -2.0,
        "Cambridge 10y vs Russell 3000": -0.36,
        "AQR 2026, buyouts vs global equity": 0.0,
        "AQR 2026, buyouts vs U.S. large cap": 0.3,
        "Cambridge 10y vs MSCI ACWI": 1.15,
        "Cambridge 25y vs Russell 3000": 2.29,
        "Cambridge 25y vs MSCI ACWI": 3.40,
        "Vanguard 2026 vs global equity (approx.)": 3.0,
        "Vanguard 2026 vs U.S. equity (approx.)": 4.0,
        "Vanguard 20% case (implied)": 4.5,
    }
    base = balance_at_retirement(0.069)
    table = {}
    print(f"   {'edge (pts)':<50}{'10% sleeve':>12}{'20% sleeve':>12}")
    for label, e in sorted(edges.items(), key=lambda kv: kv[1]):
        row = {}
        for w in (0.10, 0.20):
            bal = balance_at_retirement(0.069 + w * e / 100)
            row[f"{int(w * 100)}%"] = round(100 * (bal / base - 1), 1)
        table[label] = {"edge_pts": e, **row}
        print(
            f"   {label + f' ({e:+.2f})':<50}{row['10%']:>11.1f}%{row['20%']:>11.1f}%"
        )
    out["sensitivity_pct"] = table

    print("\n6. Illustrative stale-NAV transfer")
    # A fund reports $100: $80 public, $20 private. The private holdings would
    # sell for 10% below their reported value.
    reported, private_share, discount, exit_share = 100.0, 0.20, 0.10, 0.10
    true_value = reported * (1 - private_share) + reported * private_share * (
        1 - discount
    )
    paid = reported * exit_share
    owned = true_value * exit_share
    transfer = paid - owned
    remaining_true = true_value - paid
    print(
        f"   Fund reports ${reported:.0f} with {private_share:.0%} private, and the "
        f"private holdings would sell {discount:.0%} below reported value, so the "
        f"assets are worth ${true_value:.2f}. Leavers holding {exit_share:.0%} get "
        f"${paid:.2f} for a claim worth ${owned:.2f}; stayers' assets fall from "
        f"${true_value - owned:.2f} to ${remaining_true:.2f}, a "
        f"{transfer / (true_value - owned):.2%} loss."
    )
    out["stale_nav"] = {
        "paid": round(paid, 2),
        "owned": round(owned, 2),
        "transfer": round(transfer, 2),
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
