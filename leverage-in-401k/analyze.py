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
# one December distribution. Per-share distribution and the net asset value at
# the START of that fiscal year come from each fund's Financial Highlights
# ("Net asset value, beginning of period"); the dollar split between ordinary
# income (OI), long-term capital gain (LTCG) and return of capital (ROC) from
# the "tax character of distributions" note; the qualified share of ordinary
# income from the unaudited "Qualified dividend income" tax note. Sources:
# Tidal Trust II N-CSR for fiscal years ended 1/31/2024, 1/31/2025, 1/31/2026.
#
# Payouts are measured against the start-of-year NAV because the simulation
# below applies the payout rate to the balance at the start of each year.
#
# A fund's first fiscal period is partial (RSSB launched 12/4/2023, RSST
# 9/5/2023, RSSY 5/28/2024). Partial years are shown but left out of every
# average: RSSB's first payout came one month after launch.
#
# Tuple: (December of, $/share, start-of-year NAV, OI $, LTCG $, ROC $,
#         QDI share of OI, partial year?)
PAYOUTS = {
    "RSSB": [
        (2023, 0.13, 20.00, 219_987, 0, 0, 0.3474, True),
        (2024, 0.26, 21.09, 2_099_440, 331_949, 0, 0.6837, False),
        (2025, 0.98, 23.96, 10_446_709, 3_868_700, 0, 0.5719, False),
    ],
    "RSST": [
        (2023, 0.19, 20.00, 209_669, 129_293, 0, 0.5349, True),
        (2024, 0.02, 20.00, 0, 243_000, 0, 0.0, False),
        (2025, 0.32, 24.91, 915_484, 2_648_642, 0, 0.4414, False),
    ],
    # RSSY paid nothing in December 2024, its partial first year.
    "RSSY": [
        (2024, 0.00, 20.00, 0, 0, 0, 0.0, True),
        (2025, 0.39, 20.22, 1_943_392, 0, 1_394, 0.5595, False),
    ],
}

# Issuer estimates of the December 2026 income dividend, as of 10/31/2026
# (returnstackedetfs.com/distribution-schedules, read 2026-12-03), against the
# 1/31/2026 NAV that starts the fiscal year. The tax character is not known
# until year end; the estimate is treated as non-qualified ordinary income,
# which is the most it could cost.
ESTIMATES_2026 = {
    "RSSB": (0.2051, 28.83),
    "RSST": (1.8738, 29.55),
    "RSSY": (0.0421, 20.07),
}

# Comparison funds: the latest fiscal year, per share over start-of-year NAV.
# NTSX: WisdomTree Trust N-CSR, fiscal year ended 6/30/2026: $0.64 per share
# on a $50.02 start-of-year NAV (FY23-FY25: 1.35%, 1.35%, 1.34% on the same
# basis); distributions $14,967,400, all ordinary income, of which
# $12,441,518 designated as QDI.
# VT: Vanguard International Equity Index Funds N-CSR, fiscal year ended
# 10/31/2025, ETF shares: $2.335 per share on a $117.01 start-of-year NAV
# (FY2024: $2.217 on $90.39, 2.45%), no capital-gain distributions; Vanguard
# reports 74.78% of VT's 2025 dividends as qualified. The fund designates no
# foreign taxes paid, so no foreign tax credit passes through.
COMPARISON = {
    "NTSX": {"yield": 0.64 / 50.02, "q": 12_441_518 / 14_967_400, "lt": 0.0},
    "VT": {"yield": 2.335 / 117.01, "q": 0.7478, "lt": 0.0},
}

# Tax rate cases (federal only; state tax excluded).
#   24% ordinary bracket, 15% on qualified dividends and long-term gains.
#   37% bracket plus the 3.8% net investment income tax: 40.8% / 23.8%.
CASES = {"24% bracket": (0.24, 0.15), "37% + NIIT": (0.408, 0.238)}

# How extra return from a fund's futures would be taxed when paid out.
# RSSB and NTSX hold Treasury futures directly: Section 1256 marks them to
# market each year, 60% long-term and 40% short-term (paid as ordinary
# dividends). RSST and RSSY hold part of their futures in a Cayman subsidiary
# whose income is ordinary; counting all of it as ordinary is the high end.
EXTRA_ORDINARY_SHARE = {"RSSB": 0.4, "NTSX": 0.4, "RSST": 1.0, "RSSY": 1.0}

AMOUNT, RETURN, YEARS = 40_000, 0.07, 20
GAPS = (-0.01, -0.005, 0.0, 0.005, 0.01)

# The issuer's own backtest (RSSB presentation, January 2025, "Potential
# Benefits of Diversification"; Bloomberg indexes, monthly rebalancing,
# Dec 31, 2002 to Dec 31, 2024, gross of fees and taxes): a 100/100 of global
# stocks plus a 2/5/10/30-year Treasury futures ladder financed at 1-3 month
# T-bills returned 10.4% a year against 8.8% for global stocks. Net of RSSB's
# 0.39% expense ratio and VT's 0.06% (Vanguard, as of Feb 27, 2026):
ISSUER_BACKTEST_GAP_GROSS = 0.104 - 0.088
ISSUER_BACKTEST_GAP_NET = ISSUER_BACKTEST_GAP_GROSS - (0.0039 - 0.0006)


def split(oi: float, ltcg: float, roc: float, qdi: float) -> tuple[float, float, float]:
    """Shares of a distribution that are non-qualified OI, qualified, LTCG."""
    total = oi + ltcg + roc
    if total == 0:
        return 0.0, 0.0, 0.0
    return oi * (1 - qdi) / total, oi * qdi / total, ltcg / total


def tax_cost(y: float, n: float, q: float, lt: float, case: tuple[float, float]) -> float:
    ordinary, pref = case
    return y * (n * ordinary + (q + lt) * pref)


def full_year_records(fund: str) -> list[tuple[float, float, float, float]]:
    """(payout, nonqualified, qualified, LTCG) for each full year plus 2026."""
    ws = [
        (ps / nav, *split(oi, ltcg, roc, qdi))
        for _y, ps, nav, oi, ltcg, roc, qdi, partial in PAYOUTS[fund]
        if not partial
    ]
    ps, nav = ESTIMATES_2026[fund]
    ws.append((ps / nav, 1.0, 0.0, 0.0))
    return ws


def preset(fund: str) -> tuple[float, float, float, float]:
    """Average full-year payout and dollar-weighted character, rounded to the
    precision the guide's calculator stores (payout to 0.01%, shares to 0.1%)
    so readers can reproduce these figures."""
    if fund in COMPARISON:
        c = COMPARISON[fund]
        y, n, lt = c["yield"], 1 - c["q"] - c["lt"], c["lt"]
    else:
        ws = full_year_records(fund)
        tot = sum(w[0] for w in ws)
        y = tot / len(ws)
        n = sum(w[0] * w[1] for w in ws) / tot
        lt = sum(w[0] * w[3] for w in ws) / tot
    y, n, lt = round(y, 4), round(n, 3), round(lt, 3)
    return y, n, 1 - n - lt, lt


def simulate_taxable(start, r, y, n, q, lt, case, years, sell=True):
    """Distributions taxed yearly and the rest reinvested (raising basis);
    with sell=True the remaining gain is taxed at the long-term rate at the
    end. sell=False is the never-sell case (step-up at death or a gift)."""
    ordinary, pref = case
    value = basis = start
    for _ in range(years):
        dist = value * y
        tax = dist * (n * ordinary + (q + lt) * pref)
        value = value * (1 + r - y) + dist - tax
        basis += dist - tax
    if sell:
        value -= max(value - basis, 0) * pref
    return value


def compare(fund, case, gap=0.0, sell=True, stacked=None):
    """A: stacked fund in a Roth 401(k), VT in taxable. B: the reverse.

    gap is the stacked fund's return minus VT's. Extra return from futures is
    paid out each year, so a positive gap is added to the payout with the
    character in EXTRA_ORDINARY_SHARE; a negative gap leaves the payout as it
    is (fund-level losses stay inside the fund as carryforwards).
    Returns (A - B, bp a year on the combined holdings, 401(k) value to the
    stacked fund, 401(k) value to VT)."""
    y, n, q, lt = stacked or preset(fund)
    extra = max(gap, 0.0)
    if extra:
        xo = EXTRA_ORDINARY_SHARE[fund]
        ys = y + extra
        n, q, lt = (y * n + extra * xo) / ys, y * q / ys, (y * lt + extra * (1 - xo)) / ys
        y = ys
    vy, vn, vq, vlt = preset("VT")
    sh_s = AMOUNT * (1 + RETURN + gap) ** YEARS
    sh_i = AMOUNT * (1 + RETURN) ** YEARS
    tx_s = simulate_taxable(AMOUNT, RETURN + gap, y, n, q, lt, case, YEARS, sell)
    tx_i = simulate_taxable(AMOUNT, RETURN, vy, vn, vq, vlt, case, YEARS, sell)
    a, b = sh_s + tx_i, sh_i + tx_s
    base = 2 * AMOUNT
    bp = ((a / base) ** (1 / YEARS) - (b / base) ** (1 / YEARS)) * 10_000
    return a - b, bp, sh_s - tx_s, sh_i - tx_i


def main() -> None:
    print("Distributions as % of start-of-year NAV, character, and tax cost as % of")
    print("the position (24% bracket / 37% + NIIT; federal only)\n")
    hdr = f"{'Fund':5} {'Year':12} {'Dist %':>7} {'NonQ OI':>8} {'QDI':>6} {'LTCG':>6} {'Tax A':>7} {'Tax B':>7}"
    print(hdr)
    print("-" * len(hdr))
    for fund, rows in PAYOUTS.items():
        for year, ps, nav, oi, ltcg, roc, qdi, partial in rows:
            y = ps / nav
            n, q, lt = split(oi, ltcg, roc, qdi)
            ta, tb = (tax_cost(y, n, q, lt, c) for c in CASES.values())
            label = f"{year}{' partial' if partial else ''}"
            print(f"{fund:5} {label:12} {y:7.2%} {n:8.0%} {q:6.0%} {lt:6.0%} {ta:7.2%} {tb:7.2%}")
        ps, nav = ESTIMATES_2026[fund]
        y = ps / nav
        ta, tb = (tax_cost(y, 1.0, 0.0, 0.0, c) for c in CASES.values())
        print(f"{fund:5} {'2026 est.':12} {y:7.2%} {'100%*':>8} {'?':>6} {'?':>6} {ta:7.2%} {tb:7.2%}")
    for fund, c in COMPARISON.items():
        n = 1 - c["q"] - c["lt"]
        ta, tb = (tax_cost(c["yield"], n, c["q"], c["lt"], k) for k in CASES.values())
        print(f"{fund:5} {'1 yr':12} {c['yield']:7.2%} {n:8.0%} {c['q']:6.0%} {c['lt']:6.0%} {ta:7.2%} {tb:7.2%}")
    print("\n* 2026 estimates treated as non-qualified ordinary income (upper bound).\n")

    print("Average per full year (partial first years excluded; 2026 estimate included)")
    for fund in PAYOUTS:
        ws = full_year_records(fund)
        k = len(ws)
        costs = {name: [tax_cost(*w, case) for w in ws] for name, case in CASES.items()}
        print(
            f"  {fund}: {k} full years, avg distribution {sum(w[0] for w in ws) / k:.2%},"
            f" avg tax {sum(costs['24% bracket']) / k:.2%} (24%)"
            f" / {sum(costs['37% + NIIT']) / k:.2%} (37% + NIIT),"
            f" worst year {max(costs['37% + NIIT']):.2%} (37% + NIIT)"
        )

    print("\nCalculator presets (avg payout; shares of distributions)")
    for fund in [*PAYOUTS, *COMPARISON]:
        y, n, q, lt = preset(fund)
        print(f"  {fund}: payout {y:.2%}, nonqualified {n:.1%}, qualified {q:.1%}, LTCG {lt:.1%}")

    print(
        f"\nWorked example: ${AMOUNT:,} in each fund, {RETURN:.0%} pre-tax return for both,"
        f" {YEARS} years. A = stacked fund in a Roth 401(k) and VT in taxable; B = reverse."
    )
    for case_name, case in CASES.items():
        print(f"  {case_name}:")
        for fund in ("RSSB", "RSST", "RSSY", "NTSX"):
            gap, bp, val_s, val_i = compare(fund, case)
            hold, hold_bp, _, _ = compare(fund, case, sell=False)
            print(
                f"    {fund}: A - B {gap:+,.0f} ({bp:+.1f} bp a year on the combined"
                f" ${2 * AMOUNT:,}); 401(k) worth ${val_s:,.0f} to {fund} vs ${val_i:,.0f}"
                f" to VT; never sell: {hold:+,.0f} ({hold_bp:+.1f} bp)"
            )

    print("\nIf the stacked fund earns more or less than VT (gap per year; positive")
    print("gaps are paid out as extra distributions). A - B, selling at the end:")
    for fund in ("RSSB", "RSST", "RSSY", "NTSX"):
        for case_name, case in CASES.items():
            cells = []
            for g in GAPS:
                gap, bp, _, _ = compare(fund, case, gap=g)
                cells.append(f"{g:+.1%}: {gap:+,.0f} ({bp:+.1f} bp)")
            print(f"  {fund} {case_name:12} " + "; ".join(cells))

    print(
        "\nRSSB at the issuer backtest's gap to global stocks"
        f" ({ISSUER_BACKTEST_GAP_GROSS:.2%} gross, {ISSUER_BACKTEST_GAP_NET:.2%} net"
        " of the expense-ratio difference), A - B:"
    )
    for case_name, case in CASES.items():
        cells = []
        for label, g in (("net", ISSUER_BACKTEST_GAP_NET), ("gross", ISSUER_BACKTEST_GAP_GROSS)):
            gap, bp, _, _ = compare("RSSB", case, gap=g)
            hold, hold_bp, _, _ = compare("RSSB", case, gap=g, sell=False)
            cells.append(f"{label} {gap:+,.0f} ({bp:+.1f} bp; never sell {hold:+,.0f})")
        print(f"  {case_name:12} " + "; ".join(cells))

    # One year repeated: RSSB's December 2025 payout with that year's character.
    _y, ps, nav, oi, ltcg, roc, qdi, _p = PAYOUTS["RSSB"][2]
    n, q, lt = split(oi, ltcg, roc, qdi)
    rssb25 = (round(ps / nav, 4), round(n, 3), 1 - round(n, 3) - round(lt, 3), round(lt, 3))
    print(
        f"\nRSSB's 2025 payout ({rssb25[0]:.2%}, {q + lt:.1%} taxed at preferential rates)"
        " repeated every year, equal returns:"
    )
    for case_name, case in CASES.items():
        gap, bp, _, _ = compare("RSSB", case, stacked=rssb25)
        print(f"  {case_name}: A - B {gap:+,.0f} ({bp:+.1f} bp)")


if __name__ == "__main__":
    main()
