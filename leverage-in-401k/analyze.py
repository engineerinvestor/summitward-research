"""Tax cost of return-stacked ETF distributions in a taxable account.

Supports https://summitward.com/learn/leverage-in-401k

Standard library only. Every input is typed in below with its source; see
README.md for the documents. Run: python3 analyze.py
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
# Return Stacked funds: fiscal years end January 31 and each fiscal year holds
# one December distribution. Per-share distribution and January 31 NAV come
# from each fund's Financial Highlights; the dollar split between ordinary
# income (OI), long-term capital gain (LTCG) and return of capital (ROC) from
# the "tax character of distributions" note; the qualified share of ordinary
# income from the unaudited "Qualified dividend income" tax note. Sources:
# Tidal Trust II N-CSR for fiscal years ended 1/31/2024, 1/31/2025, 1/31/2026.
#
# Tuple: (December of, $/share, Jan-31 NAV, OI $, LTCG $, ROC $, QDI share of OI)
PAYOUTS = {
    "RSSB": [
        (2023, 0.13, 21.09, 219_987, 0, 0, 0.3474),
        (2024, 0.26, 23.96, 2_099_440, 331_949, 0, 0.6837),
        (2025, 0.98, 28.83, 10_446_709, 3_868_700, 0, 0.5719),
    ],
    "RSST": [
        (2023, 0.19, 20.00, 209_669, 129_293, 0, 0.5349),
        (2024, 0.02, 24.91, 0, 243_000, 0, 0.0),
        (2025, 0.32, 29.55, 915_484, 2_648_642, 0, 0.4414),
    ],
    # RSSY launched May 28, 2024 and paid nothing in December 2024.
    "RSSY": [
        (2025, 0.39, 20.07, 1_943_392, 0, 1_394, 0.5595),
    ],
}

# Issuer estimates of the December 2026 income dividend, as of 10/31/2026,
# with the 10/31/2026 NAV (returnstackedetfs.com/distribution-schedules, read
# 2026-12-03). The tax character is not known until year end; the estimate is
# treated as non-qualified ordinary income, which is the most it could cost.
ESTIMATES_2026 = {
    "RSSB": (0.2051, 29.83),
    "RSST": (1.8738, 33.95),
    "RSSY": (0.0421, 26.39),
}

# Comparison funds: one representative year each.
# NTSX: WisdomTree Trust N-CSR, fiscal year ended 6/30/2026: distributions
# $14,967,400, all ordinary income, of which $12,441,518 designated as QDI;
# distributions were 1.08% of fiscal-year-end NAV (FY23-FY25: 1.21%, 1.14%,
# 1.18%; QDI for those years not checked).
# VT: Vanguard International Equity Index Funds N-CSR, fiscal year ended
# 10/31/2025: $2.335 per ETF share against a $140.44 year-end NAV, no
# capital-gain distributions; Vanguard reports 74.78% of VT's 2025 dividends
# as qualified.
COMPARISON = {
    "NTSX": {"yield": 0.0108, "q": 12_441_518 / 14_967_400, "lt": 0.0},
    "VT": {"yield": 2.335 / 140.44, "q": 0.7478, "lt": 0.0},
}

# Tax rate cases (federal only; state tax excluded).
#   A: 24% ordinary bracket, 15% on qualified dividends and long-term gains.
#   B: 37% bracket plus the 3.8% net investment income tax: 40.8% / 23.8%.
CASES = {"24% bracket": (0.24, 0.15), "37% + NIIT": (0.408, 0.238)}


def split(oi: float, ltcg: float, roc: float, qdi: float) -> tuple[float, float, float]:
    """Shares of a distribution that are non-qualified OI, qualified, LTCG."""
    total = oi + ltcg + roc
    return oi * (1 - qdi) / total, oi * qdi / total, ltcg / total


def tax_cost(y: float, n: float, q: float, lt: float, case: tuple[float, float]) -> float:
    ordinary, pref = case
    return y * (n * ordinary + (q + lt) * pref)


def main() -> None:
    print("Distributions as % of NAV, character, and tax cost as % of the position")
    print("(tax cost: 24% bracket / 37% + NIIT; federal only)\n")
    hdr = f"{'Fund':5} {'Year':9} {'Dist %':>7} {'NonQ OI':>8} {'QDI':>6} {'LTCG':>6} {'Tax A':>7} {'Tax B':>7}"
    print(hdr)
    print("-" * len(hdr))
    summary = {}
    for fund, rows in PAYOUTS.items():
        costs = {k: [] for k in CASES}
        yields = []
        for year, ps, nav, oi, ltcg, roc, qdi in rows:
            y = ps / nav
            n, q, lt = split(oi, ltcg, roc, qdi)
            ta, tb = (tax_cost(y, n, q, lt, c) for c in CASES.values())
            costs["24% bracket"].append(ta)
            costs["37% + NIIT"].append(tb)
            yields.append(y)
            print(f"{fund:5} {year:<9} {y:7.2%} {n:8.0%} {q:6.0%} {lt:6.0%} {ta:7.2%} {tb:7.2%}")
        ps, nav = ESTIMATES_2026[fund]
        y = ps / nav
        ta, tb = (tax_cost(y, 1.0, 0.0, 0.0, c) for c in CASES.values())
        costs["24% bracket"].append(ta)
        costs["37% + NIIT"].append(tb)
        yields.append(y)
        print(f"{fund:5} {'2026 est.':<9} {y:7.2%} {'100%*':>8} {'?':>6} {'?':>6} {ta:7.2%} {tb:7.2%}")
        summary[fund] = (yields, costs)
    for fund, c in COMPARISON.items():
        n = 1 - c["q"] - c["lt"]
        ta, tb = (tax_cost(c["yield"], n, c["q"], c["lt"], k) for k in CASES.values())
        print(f"{fund:5} {'1 yr':<9} {c['yield']:7.2%} {n:8.0%} {c['q']:6.0%} {c['lt']:6.0%} {ta:7.2%} {tb:7.2%}")
    print("\n* 2026 estimates treated as non-qualified ordinary income (upper bound).\n")

    print("Average per year over each fund's record including the 2026 estimate")
    for fund, (yields, costs) in summary.items():
        k = len(yields)
        print(
            f"  {fund}: {k} Decembers, avg distribution {sum(yields) / k:.2%},"
            f" avg tax {sum(costs['24% bracket']) / k:.2%} (24%)"
            f" / {sum(costs['37% + NIIT']) / k:.2%} (37% + NIIT),"
            f" worst year {max(costs['37% + NIIT']):.2%} (37% + NIIT)"
        )

    # Calculator presets: dollar-weighted character across the record, with
    # the 2026 estimate counted as non-qualified ordinary income.
    print("\nCalculator presets (avg yield; shares of distributions)")
    for fund, rows in PAYOUTS.items():
        ws = []
        for _year, ps, nav, oi, ltcg, roc, qdi in rows:
            ws.append((ps / nav, *split(oi, ltcg, roc, qdi)))
        ps, nav = ESTIMATES_2026[fund]
        ws.append((ps / nav, 1.0, 0.0, 0.0))
        ytot = sum(w[0] for w in ws)
        n = sum(w[0] * w[1] for w in ws) / ytot
        q = sum(w[0] * w[2] for w in ws) / ytot
        lt = sum(w[0] * w[3] for w in ws) / ytot
        print(f"  {fund}: yield {ytot / len(ws):.2%}, nonqualified {n:.1%}, qualified {q:.1%}, LTCG {lt:.1%}")
    for fund, c in COMPARISON.items():
        print(f"  {fund}: yield {c['yield']:.2%}, nonqualified {1 - c['q'] - c['lt']:.1%}, qualified {c['q']:.1%}, LTCG {c['lt']:.1%}")

    # Worked example: equal pre-tax total return, $40,000 for 20 years.
    print("\nWorked example: $40,000, 7% pre-tax total return, 20 years, taxable account")
    print("(distributions taxed yearly and reinvested; gains taxed at the end at the LTCG rate)")
    for case_name, case in CASES.items():
        results = {}
        presets = {}
        for fund, rows in PAYOUTS.items():
            ws = [(ps / nav, *split(oi, ltcg, roc, qdi)) for _y, ps, nav, oi, ltcg, roc, qdi in rows]
            ps, nav = ESTIMATES_2026[fund]
            ws.append((ps / nav, 1.0, 0.0, 0.0))
            ytot = sum(w[0] for w in ws)
            presets[fund] = (
                ytot / len(ws),
                sum(w[0] * w[1] for w in ws) / ytot,
                sum(w[0] * w[2] for w in ws) / ytot,
                sum(w[0] * w[3] for w in ws) / ytot,
            )
        for fund, c in COMPARISON.items():
            presets[fund] = (c["yield"], 1 - c["q"] - c["lt"], c["q"], c["lt"])
        for fund, (y, n, q, lt) in presets.items():
            # Round to the precision the guide's calculator stores (yield to
            # 0.01%, shares to 0.1%) so readers can reproduce these figures.
            y, n, lt = round(y, 4), round(n, 3), round(lt, 3)
            q = 1 - n - lt
            results[fund] = simulate_taxable(40_000, 0.07, y, n, q, lt, case, 20)
        sheltered = 40_000 * 1.07**20
        line = ", ".join(f"{f} ${v:,.0f}" for f, v in results.items())
        print(f"  {case_name}: sheltered ${sheltered:,.0f}; taxable: {line}")
        for f in ("RSSB", "RSST", "RSSY", "NTSX"):
            gap = results["VT"] - results[f]
            # Difference in annualized return on the combined $80,000, as the
            # guide's calculator reports it. Both arrangements hold the same sheltered value.
            a_total = sheltered + results["VT"]
            b_total = sheltered + results[f]
            base = 80_000
            bp = ((a_total / base) ** (1 / 20) - (b_total / base) ** (1 / 20)) * 10_000
            print(
                f"    VT in taxable instead of {f}: {gap:+,.0f} dollars"
                f" ({bp:+.1f} bp a year on the combined $80,000)"
            )


def simulate_taxable(start, r, y, n, q, lt, case, years, liquidate=True):
    ordinary, pref = case
    value = basis = start
    for _ in range(years):
        dist = value * y
        tax = dist * (n * ordinary + (q + lt) * pref)
        value = value * (1 + r - y) + dist - tax
        basis += dist - tax
    if liquidate:
        value -= max(value - basis, 0) * pref
    return value


if __name__ == "__main__":
    main()
