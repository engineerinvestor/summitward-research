"""VT versus VTI + VXUS in a taxable account: what the foreign tax credit is
worth after the gross-up, and when selling VT to switch pays.

Standard library only. Prints every figure the guide quotes and writes
vt_ftc.json next to this file.

    python3 vt_ftc.py

The model, per dollar of a VT-sized position (rates as decimals):

    foreign tax passed through   F = w * y * f
    net value of the credit        = F * (u - t_g)
    fee gap                        = e_VT - [(1 - w) e_VTI + w e_VXUS]
    yearly edge of the pair    edge = net credit + fee gap

w international share, y VXUS cash dividend yield, f foreign tax as a share of
cash dividends (Vanguard's "Column 3"), u share of the credit usable this year,
t_g tax rate on the extra dividend income the gross-up adds (26 CFR 1.853-2:
the shareholder reports the foreign tax as income, then claims it).

Selling a position worth V with basis B now, versus keeping it, with growth g
for both and tax rate t on gains (now and, unless stepped up, at the end):

    keep(n) = V (1+g)^n - T [V (1+g)^n - B]
    sell:  start with S = V - t (V - B), basis S; each year the position grows
           by g + fee gap, and the year's net credit (credit x value at the
           start of the year) is cash reinvested at full basis
    sell(n) = P_n - T (P_n - basis_n)
    T = t, or 0 for a step-up at death or a gift to charity

The fee gap raises the pair's growth, so it is unrealized gain; the credit is a
smaller tax bill, so it adds basis. This file steps year by year; the site's
TypeScript uses the closed form, and the shared test cases check both.

New money buys the pair in both cases, so it drops out. Mirrors
web/src/lib/vt-switch-math.ts on summitward.com; the cases at the bottom are
the same ones that file's tests pin.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- data
# Expense ratios: summary prospectuses dated Feb 27, 2026 (VT sp3141, VXUS
# sp3369) and Apr 28, 2026 (VTI sp970). VT and VXUS were cut on Feb 3, 2025.
EXPENSE = {"VT": 0.0006, "VTI": 0.0003, "VXUS": 0.0005}
EXPENSE_BEFORE_FEB_2025 = {"VT": 0.0007, "VTI": 0.0003, "VXUS": 0.0008}

# VT U.S. weight, % of fund, Nov 30, 2026 (Vanguard advisor product page).
# The Sept 30, 2026 fact sheet gives 62.4% of common stock.
VT_US_WEIGHT = 0.6294

# VXUS distributions per share by pay month (Vanguard distribution history)
# and the Dec 17, 2026 close.
VXUS_DIVS = {
    2025: [0.1909, 0.4851, 0.3597, 1.3631],
    2026: [0.0795, 0.3861, 0.1562, 1.5292],  # Dec 2026 ex-date Dec 18, 2026
}
VXUS_CLOSE_2026_12_17 = 78.53

# VXUS foreign tax as a share of cash dividends, by tax year (Vanguard's
# "Foreign tax credit information for eligible Vanguard funds", Column 3:
# "multiplying the percentage ... by Ordinary Cash Dividends paid by the
# Fund"). 2015, 2017, 2018 and 2020 come from the older per-share format
# (factor x cash income dividend). 2016 and 2019 not found.
VXUS_FOREIGN_TAX = {
    2015: 0.06454,
    2017: 0.06512,
    2018: 0.08039,
    2020: 0.09345,
    2021: 0.0594,
    2022: 0.0852,
    2023: 0.0680,
    2024: 0.0748,
    2025: 0.0711,
}
# Same supplements: foreign-source income and qualified foreign dividends,
# each as % of Box 1a (which includes the gross-up).
VXUS_FOREIGN_SOURCE = {2021: 0.90342852, 2022: 1.0, 2023: 0.907670, 2024: 0.886575, 2025: 0.819551}
VXUS_QUALIFIED_FOREIGN = {2021: 0.64499842, 2022: 0.736311, 2023: 0.588536, 2024: 0.611496, 2025: 0.584599}

# VT (Vanguard Total World Stock Index Fund), fiscal years ending Oct 31:
# foreign taxes designated to shareholders in the "Special [year] tax
# information (unaudited)" section of each annual report (EDGAR CIK 857489),
# and U.S. weight from the report's "Market Diversification (% of equity
# exposure)" table. None designated for FY2019, FY2020, FY2022-FY2025. FY2021:
# the annual report designates $32.3 million, but Vanguard's tax-year 2021
# credit table does not list VT; left unresolved.
VT_HISTORY = [
    # (fiscal year, foreign taxes designated in $, U.S. weight)
    (2008, 18_000, 0.458),
    (2009, 495_000, 0.406),
    (2010, 2_110_000, 0.404),
    (2011, 1_571_000, 0.432),
    (2012, 1_939_000, 0.465),
    (2013, 3_038_000, 0.481),
    (2014, 4_173_000, 0.512),
    (2015, 5_886_000, 0.531),
    (2016, 8_103_000, 0.526),
    (2017, 11_763_000, 0.520),
    (2018, 18_504_000, 0.551),
]
# FY2021 annual report (accession 0001104659-21-154154) designates this much,
# at a 59.1% U.S. weight (net assets); kept out of VT_HISTORY until reconciled.
VT_FY2021_REPORTED = 32_300_000


# ---------------------------------------------------------------- model
def annual_edge(w, y, f, u, tg, e_vt, e_vti, e_vxus):
    foreign_tax = w * y * f
    net_credit = foreign_tax * (u - tg)
    fee_gap = e_vt - ((1 - w) * e_vti + w * e_vxus)
    return {
        "foreign_tax": foreign_tax,
        "net_credit": net_credit,
        "fee_gap": fee_gap,
        "total": net_credit + fee_gap,
    }


def relative_growth_to_reach(us_now: float, us_target: float) -> float:
    """U.S. growth / non-U.S. growth that moves the U.S. weight to us_target."""
    return (us_target / (1 - us_target)) / (us_now / (1 - us_now))


def switch_point(V, B, t, g, credit, fee_gap, terminal_tax, n):
    T = t if terminal_tax else 0.0
    kv = V * (1 + g) ** n
    keep = kv - T * (kv - B)
    pos = basis = V - t * (V - B)
    for _ in range(n):
        cash = credit * pos
        pos = pos * (1 + g + fee_gap) + cash
        basis += cash
    sell = pos - T * (pos - basis)
    return keep, sell


def break_even_year(V, B, t, g, credit, fee_gap, terminal_tax, max_years=100):
    for n in range(1, max_years + 1):
        keep, sell = switch_point(V, B, t, g, credit, fee_gap, terminal_tax, n)
        if sell - keep >= -1e-9:
            return n
    return None


# ---------------------------------------------------------------- figures
def main() -> None:
    out: dict = {}
    w = 1 - VT_US_WEIGHT
    divs_2026 = sum(VXUS_DIVS[2026])
    y = divs_2026 / VXUS_CLOSE_2026_12_17
    f = VXUS_FOREIGN_TAX[2025]
    print(f"VXUS 2025 distributions ${sum(VXUS_DIVS[2025]):.4f}, 2026 ${divs_2026:.4f}")
    print(f"Trailing yield on the Dec 17, 2026 close: {y:.4%}")
    print(f"International share of VT (Nov 30, 2026): {w:.2%}")

    recent = [VXUS_FOREIGN_TAX[k] for k in range(2021, 2026)]
    print(f"VXUS foreign tax / cash dividends 2021-2025: min {min(recent):.2%}, "
          f"max {max(recent):.2%}, mean {sum(recent) / len(recent):.2%}")

    # Worked example per $100 of VXUS cash dividends.
    tg = 0.20
    box7 = 100 * f
    print("\nPer $100 of VXUS cash dividends, 2025 rate, 20% tax on the gross-up:")
    print(f"  Box 1a ${100 + box7:.2f}, Box 7 ${box7:.2f}, extra tax ${tg * box7:.2f}, "
          f"net ${box7 * (1 - tg):.2f}")
    out["worked_example"] = {"box7": box7, "extra_tax": tg * box7, "net": box7 * (1 - tg)}

    base = annual_edge(w, y, f, 1.0, tg, EXPENSE["VT"], EXPENSE["VTI"], EXPENSE["VXUS"])
    print("\nYearly edge of VTI + VXUS at VT's weights, per $100,000 in taxable:")
    for k, v in base.items():
        print(f"  {k:12s} {v * 1e4:5.2f} bp  ${v * 1e5:7.2f}")
    out["base"] = {"inputs": {"w": w, "y": y, "f": f, "tg": tg}, **base}

    print("\nSensitivity (total edge, bp):")
    grid = {}
    for tg_ in (0.0, 0.15, 0.20, 0.25, 0.30, 0.40):
        row = []
        for f_ in (min(recent), f, max(recent)):
            row.append(annual_edge(w, y, f_, 1.0, tg_, *EXPENSE.values())["total"] * 1e4)
        grid[tg_] = row
        print(f"  t_g {tg_:4.0%}: f {min(recent):.2%} {row[0]:5.2f}   "
              f"f {f:.2%} {row[1]:5.2f}   f {max(recent):.2%} {row[2]:5.2f}")
    out["sensitivity_bp"] = {str(k): v for k, v in grid.items()}

    no_credit = annual_edge(w, y, f, 0.0, 0.0, *EXPENSE.values())
    print(f"  No usable credit and no tax on the gross-up: {no_credit['total'] * 1e4:.2f} bp")

    # Share of the credit used this year (Form 1116 limit, small federal tax).
    # Unused credit carries back one year and forward ten, so these understate
    # its eventual value. Below about 20% use the gross-up tax exceeds the
    # credit used, but a taxpayer that limited usually owes little tax on the
    # gross-up either; the fee gap is the floor in that case.
    print("\nShare of the credit used this year, 20% tax on the gross-up (bp):")
    usage = {}
    for u in (1.0, 0.75, 0.5):
        usage[u] = annual_edge(w, y, f, u, tg, *EXPENSE.values())["total"] * 1e4
        print(f"  {u:4.0%} used: {usage[u]:5.2f}")
    print(f"  no credit and no gross-up tax (fees only): {no_credit['total'] * 1e4:.2f}")
    out["credit_use_bp"] = {str(k): v for k, v in usage.items()}

    # Dollar figures at sizes the guide quotes.
    print("\nDollars a year:")
    for size in (100_000, 500_000, 1_000_000):
        print(f"  ${size:>9,}: credit ${base['net_credit'] * size:7.0f}  "
              f"fees ${base['fee_gap'] * size:6.0f}  total ${base['total'] * size:7.0f}")
    # CNBC (Dhanraj): $500k, 60/40, 2.6% yield, 7.11% -> gross credit.
    print(f"  Dhanraj check, 200k x 2.6% x 7.11% = ${200_000 * 0.026 * 0.0711:.0f}")

    # Same arithmetic before the Feb 2025 fee cuts, for context.
    old = annual_edge(w, y, f, 1.0, tg, *EXPENSE_BEFORE_FEB_2025.values())
    print(f"\nWith pre-Feb-2025 fees the fee gap was {old['fee_gap'] * 1e4:.2f} bp")

    # Break-even table.
    g, t = 0.06, 0.15
    credit, fee = base["net_credit"], base["fee_gap"]
    edge = base["total"]
    print(f"\nBreak-even years, sell now vs keep (credit {credit * 1e4:.2f} bp + "
          f"fees {fee * 1e4:.2f} bp, growth {g:.0%}, gains rate {t:.0%}):")
    table = []
    for gain in (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.50):
        V = 1_000_000
        B = V * (1 - gain)
        later = break_even_year(V, B, t, g, credit, fee, True)
        never = break_even_year(V, B, t, g, credit, fee, False)
        simple = t * gain / edge
        table.append({"gain": gain, "taxed_later": later, "step_up": never,
                      "tax_over_edge": simple})
        print(f"  gain {gain:4.0%}: tax {t * gain:5.2%} of value, "
              f"tax/edge {simple:5.1f} yrs, taxed later {later}, step-up {never}")
    out["break_even"] = table
    print("  Largest gain (whole %) that breaks even within 10 years, taxed later:")
    for t_ in (0.15, 0.188, 0.238):
        best = max(k for k in range(0, 101)
                   if (be := break_even_year(1e6, 1e6 * (1 - k / 100), t_, g,
                                             credit, fee, True)) is not None
                   and be <= 10)
        print(f"    gains rate {t_:.1%}: {best}%")
        out[f"max_gain_10yr_at_{t_}"] = best

    # How far U.S. stocks would have to lag for VT to qualify again.
    last_yes = VT_HISTORY[-1]
    # 52.4%: half the fund in foreign corporations if, as in fiscal 2018,
    # foreign-incorporated companies in the U.S. sleeve are about 2.4% of net
    # assets. VT's U.S. weight was 54.6% (FY2018, passed through) and 54.7%
    # (FY2019, did not) on the schedule-of-investments basis, so no weight is
    # a reliable trigger; these are the statute's 50% line only.
    for target in (0.524, 0.50):
        r = relative_growth_to_reach(VT_US_WEIGHT, target)
        print(f"\nU.S. weight {VT_US_WEIGHT:.2%} -> {target:.1%}: U.S. growth must be "
              f"{r:.3f} x non-U.S. growth ({1 - r:.0%} behind)")
        out[f"relative_growth_to_{target}"] = r
    print(f"VT last designated foreign taxes without conflict in FY{last_yes[0]} "
          f"(${last_yes[1]:,}) at a {last_yes[2]:.1%} U.S. weight")
    print(f"FY2021 unresolved: annual report designates ${VT_FY2021_REPORTED:,}, "
          "but Vanguard's tax-year 2021 credit table does not list VT")
    out["vt_history"] = VT_HISTORY
    out["vt_fy2021_unresolved"] = {"annual_report_designation": VT_FY2021_REPORTED,
                                   "in_vanguard_ty2021_table": False}

    # Cases pinned by vt-switch-math.test.ts.
    ex = annual_edge(0.376, 0.025, 0.0711, 1, 0.2, 0.0006, 0.0003, 0.0005)
    assert math.isclose(ex["total"], 0.000759472, rel_tol=1e-9)
    case = (1e6, 7.5e5, 0.15, 0.07, 0.0005, 0.00025)
    print("\nTest cases for vt-switch-math.test.ts:")
    print("  25% gain, step-up:", break_even_year(*case, False))
    print("  25% gain, taxed later:", break_even_year(*case, True))
    print("  5% gain, step-up:", break_even_year(1e6, 9.5e5, *case[2:], False))
    print("  5% gain, taxed later:", break_even_year(1e6, 9.5e5, *case[2:], True))
    print("  year 20, taxed later: keep %.2f sell %.2f" % switch_point(*case, True, 20))
    print("  fees only, year 20: keep %.2f sell %.2f"
          % switch_point(1e6, 7.5e5, 0.15, 0.07, 0.0, 0.00075, True, 20))
    assert break_even_year(*case, False) == 55
    assert break_even_year(*case, True) == 52
    assert break_even_year(1e6, 9.5e5, *case[2:], False) == 11
    assert break_even_year(1e6, 9.5e5, *case[2:], True) == 1
    keep, sell = switch_point(*case, True, 20)
    assert math.isclose(keep, 3_401_731.79, abs_tol=0.01)
    assert math.isclose(sell, 3_357_922.66, abs_tol=0.01)
    print("  match vt-switch-math.test.ts")

    (HERE / "vt_ftc.json").write_text(json.dumps(out, indent=2) + "\n")
    print("Wrote vt_ftc.json")


if __name__ == "__main__":
    main()
