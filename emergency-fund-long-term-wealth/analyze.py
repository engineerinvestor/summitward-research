"""Numbers behind https://summitward.com/learn/emergency-fund-long-term-wealth.

The question: what does holding 0, 1, 3, 6 or 12 months of bills in cash cost and
protect over 10 to 30 years, when layoffs and surprise bills keep arriving?

Every household in a comparison starts with the same total wealth and lives through the
same returns, bills and layoffs. Only the cash target differs. Returns are monthly US
stock and one-month T-bill returns after inflation since July 1926, joined by a
stationary bootstrap (Politis and Romano 1994). Money is counted in months of essential
bills ($5,000 a month) and written out in today's dollars.

`robustness_checks` repeats the main $300,000 comparison with one assumption changed at
a time, including a run with no bills or layoffs at all.

Needs numpy. Takes about half a minute. Writes
output/emergency-fund-long-term-wealth.json, identical to the file the web page reads.

Usage: python3 analyze.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
RETURNS_PATH = HERE / "data" / "income-loss-returns.json"
OUT_PATH = HERE / "output" / "emergency-fund-long-term-wealth.json"
SEED = 20261227
N_BOOTSTRAP = 10_000
MEAN_BLOCK_MONTHS = 24.0
ROLLING_REPS = 20
CASH_TARGETS = (0, 1, 3, 6, 12)
MONTHLY_SPEND = 5_000.0
MONTHLY_SAVINGS = 0.25  # $1,250/mo on $5,000/mo essential spending
TAX_ON_SALE = 0.075  # 50% gain * 15% tax rate
BORROW_APR_REAL = (
    0.15  # Between Fed G.19 personal loan (~11.9% nom) and card (~22.4% nom)
)
# Lower-return case: Schwab's 2026 10-year forecast gap, large US stocks (5.9%) over
# cash (3.3%).
LOWER_STOCK_GAP = 0.026
GAIN_SHARE = 0.5
GAINS_TAX_RATE = 0.15
RESAMPLES = 300

# Robustness runs. Each uses its own random generator, so the main results don't move.
BLOCK_MONTHS = (12, 60, 120)
STOCK_GAPS = (0.0, 0.02, 0.04, 0.06, 0.08)
ROLLING_RESEEDS = 5
# Capital gains tax applies to gains before inflation, so a fixed dollar basis shrinks in
# real terms. CPI-U rose 3.0% a year from July 1926 to October 2026.
INFLATION = 0.03
# Yearly tax on a 2% dividend yield at 15%, and on 3.4% T-bill interest at 22%.
DIVIDEND_YIELD = 0.02
DIVIDEND_TAX_DRAG = 0.15 * DIVIDEND_YIELD
INTEREST_TAX_DRAG = 0.0075
# Pew's 2014 survey in November 2026 dollars (CPI-U 236.151 to 336.040): the largest shock
# in a year had a median of $2,000 ($2,800 now), and a quarter were $6,000 ($8,500) or more.
PEW_BILL_DOLLARS = (1_500.0, 2_800.0, 5_000.0, 9_000.0, 20_000.0)
PEW_BILL_SHARES = (0.45, 0.25, 0.123, 0.127, 0.05)


def load_returns() -> tuple[dict[str, Any], np.ndarray, np.ndarray]:
    raw = json.loads(RETURNS_PATH.read_text())
    stock = np.asarray(raw["stock"], dtype=np.float64)
    bill = np.asarray(raw["bill"], dtype=np.float64)
    return raw, stock, bill


def yyyymm(first: int, offset: int) -> int:
    """The month `offset` months after `first`, both as YYYYMM."""
    years, month = divmod(first % 100 - 1 + offset, 12)
    return (first // 100 + years) * 100 + month + 1


def shift_annual_return(rets: np.ndarray, annual_shift: float) -> np.ndarray:
    """Apply a multiplicative annual shift cleanly to monthly real returns."""
    monthly_factor = (1.0 + annual_shift) ** (1.0 / 12.0)
    return (1.0 + rets) * monthly_factor - 1.0


def geometric_annual(rets: np.ndarray) -> float:
    return float(np.prod(1.0 + rets) ** (12.0 / len(rets)) - 1.0)


def lower_return_shift(
    stock: np.ndarray, bill: np.ndarray, stock_gap: float = LOWER_STOCK_GAP
) -> float:
    """Annual shift that leaves stocks `stock_gap` above T-bills, compounded."""
    target = geometric_annual(bill) + stock_gap
    return (1.0 + target) / (1.0 + geometric_annual(stock)) - 1.0


def sample_stationary_bootstrap(
    rng: np.random.Generator,
    stock: np.ndarray,
    bill: np.ndarray,
    n_paths: int,
    horizon_months: int,
    mean_block: float = MEAN_BLOCK_MONTHS,
) -> tuple[np.ndarray, np.ndarray]:
    """Politis & Romano (1994) stationary bootstrap preserving crash sequences."""
    n_hist = len(stock)
    p_new = 1.0 / mean_block
    idx = np.empty((n_paths, horizon_months), dtype=np.int32)
    idx[:, 0] = rng.integers(0, n_hist, size=n_paths)
    draws = rng.random((n_paths, horizon_months - 1))
    fresh = rng.integers(0, n_hist, size=(n_paths, horizon_months - 1))
    for t in range(1, horizon_months):
        jump = draws[:, t - 1] < p_new
        idx[:, t] = np.where(jump, fresh[:, t - 1], (idx[:, t - 1] + 1) % n_hist)
    return stock[idx], bill[idx]


def simulate_shocks(
    rng: np.random.Generator,
    stock_rets: np.ndarray,
    annual_layoff_base: float = 0.05,
    crash_multiplier: float = 2.0,
    normal_dur_mean: float = 4.5,
    crash_dur_mean: float = 8.0,
    annual_expense_rate: float = 0.60,
    include_expenses: bool = True,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Generate paired (unemployed, expense_months, had_crash_layoff, drawdowns)."""
    n_paths, horizon = stock_rets.shape
    wealth_idx = np.cumprod(1.0 + stock_rets, axis=1)
    peak = np.maximum.accumulate(wealth_idx, axis=1)
    dd = wealth_idx / peak - 1.0
    in_crash = dd <= -0.20

    p_base = 1.0 - (1.0 - annual_layoff_base) ** (1.0 / 12.0)
    p_crash = 1.0 - (1.0 - min(0.50, annual_layoff_base * crash_multiplier)) ** (
        1.0 / 12.0
    )

    unemployed = np.zeros((n_paths, horizon), dtype=bool)
    had_crash_layoff = np.zeros(n_paths, dtype=bool)
    remaining = np.zeros(n_paths, dtype=np.int32)

    u_layoff = rng.random((n_paths, horizon))
    dur_norm = np.minimum(
        24, rng.geometric(1.0 / normal_dur_mean, size=(n_paths, horizon))
    )
    dur_crash = np.minimum(
        24, rng.geometric(1.0 / crash_dur_mean, size=(n_paths, horizon))
    )

    for t in range(horizon):
        currently_out = remaining > 0
        unemployed[:, t] = currently_out
        remaining = np.where(currently_out, remaining - 1, 0)

        employed = ~currently_out
        p_t = np.where(in_crash[:, t], p_crash, p_base)
        new_layoff = employed & (u_layoff[:, t] < p_t)
        if np.any(new_layoff):
            durs = np.where(in_crash[:, t], dur_crash[:, t], dur_norm[:, t])
            unemployed[:, t] |= new_layoff
            remaining = np.where(new_layoff, durs - 1, remaining)
            had_crash_layoff |= new_layoff & in_crash[:, t]

    expense = np.zeros((n_paths, horizon), dtype=np.float64)
    if include_expenses:
        p_exp = 1.0 - (1.0 - min(0.95, annual_expense_rate)) ** (1.0 / 12.0)
        hit = rng.random((n_paths, horizon)) < p_exp
        u_sz = rng.random((n_paths, horizon))
        # Pew-calibrated mixture: 65% $2k (0.4 mo), 28% $5k (1.0 mo), 7% $10k (2.0 mo)
        sz = np.where(u_sz < 0.65, 0.4, np.where(u_sz < 0.93, 1.0, 2.0))
        expense = np.where(hit, sz, 0.0)

    return unemployed, expense, had_crash_layoff, dd


def run_strategy(
    stock_rets: np.ndarray,
    bill_rets: np.ndarray,
    unemployed: np.ndarray,
    expense: np.ndarray,
    start_wealth: float,
    target_cash: float,
    monthly_savings: float = MONTHLY_SAVINGS,
    tax_on_sale: float = TAX_ON_SALE,
    borrow_apr_real: float = BORROW_APR_REAL,
    refill_mode: str = "savings",
    record_paths: bool = False,
    track_basis: bool = False,
    tax_at_end: bool = False,
    inflation: float = 0.0,
    taxed_dividends: float = 0.0,
) -> dict[str, np.ndarray]:
    """Run all paths vectorized in units of real months of essential spending.

    By default every sale costs `tax_on_sale`. With `track_basis`, each path carries an
    average cost basis instead (half of the opening stock is gain, new purchases come in
    at cost) and a sale costs GAINS_TAX_RATE times the gain share at that moment.
    `tax_at_end` also taxes the gain still unsold at the horizon. `inflation` shrinks the
    basis in real terms. `taxed_dividends` is the yearly yield reinvested after its own tax,
    which joins the basis so it isn't taxed again. All three need `track_basis`.
    """
    if (tax_at_end or inflation or taxed_dividends) and not track_basis:
        raise ValueError("tax_at_end, inflation and taxed_dividends need track_basis")
    if refill_mode not in ("savings", "sell_stock"):
        raise ValueError(f"Unknown refill_mode: {refill_mode}")

    n_paths, horizon = stock_rets.shape
    c0 = min(target_cash, start_wealth)
    e0 = max(0.0, start_wealth - c0)
    c = np.full(n_paths, c0, dtype=np.float64)
    e = np.full(n_paths, e0, dtype=np.float64)
    debt = np.zeros(n_paths, dtype=np.float64)
    ever_broke = np.zeros(n_paths, dtype=bool)
    broke_months = np.zeros(n_paths, dtype=np.int32)
    r_debt = (1.0 + borrow_apr_real) ** (1.0 / 12.0) - 1.0
    basis = e * (1.0 - GAIN_SHARE)

    def sale_tax() -> np.ndarray | float:
        if not track_basis:
            return tax_on_sale
        gain = 1.0 - basis / np.maximum(e, 1e-12)
        return GAINS_TAX_RATE * np.clip(gain, 0.0, 1.0)

    def keep_basis(sold: np.ndarray) -> np.ndarray:
        return basis * (1.0 - sold / np.maximum(e, 1e-12))

    history = (
        np.empty((n_paths, horizon + 1), dtype=np.float64) if record_paths else None
    )
    if history is not None:
        history[:, 0] = start_wealth

    for t in range(horizon):
        need = unemployed[:, t].astype(np.float64) + expense[:, t]
        save = np.where(unemployed[:, t], 0.0, monthly_savings)

        net_in = np.maximum(0.0, save - need)
        net_out = np.maximum(0.0, need - save)

        # Outflows: cash first, then taxable stock sale (with tax cost), then borrowing.
        from_cash = np.minimum(c, net_out)
        c -= from_cash
        rem = net_out - from_cash

        tax = sale_tax()
        gross_need = rem / (1.0 - tax)
        stock_sold = np.minimum(e, gross_need)
        basis = keep_basis(stock_sold)
        e -= stock_sold
        covered_by_stock = stock_sold * (1.0 - tax)
        shortfall = np.maximum(0.0, rem - covered_by_stock)
        hit_zero = shortfall > 1e-9
        debt += shortfall
        ever_broke |= hit_zero
        broke_months += hit_zero.astype(np.int32)

        # Inflows: pay emergency debt first, then rebuild cash up to target, then invest.
        pay_debt = np.minimum(debt, net_in)
        debt -= pay_debt
        rem_in = net_in - pay_debt

        cash_gap = np.maximum(0.0, target_cash - c)
        to_cash = np.minimum(cash_gap, rem_in)
        c += to_cash
        rem_in -= to_cash
        e += rem_in
        basis += rem_in

        # Optional aggressive policy: sell stocks immediately on reemployment to refill cash.
        if refill_mode == "sell_stock" and target_cash > 0:
            can_refill = (~unemployed[:, t]) & (debt <= 1e-9) & (c < target_cash)
            gap = np.where(can_refill, target_cash - c, 0.0)
            tax = sale_tax()
            gross_refill = gap / (1.0 - tax)
            sold_refill = np.minimum(e, gross_refill)
            basis = keep_basis(sold_refill)
            e -= sold_refill
            c += sold_refill * (1.0 - tax)

        # Sweep cash above target into stocks while employed.
        excess = np.where((~unemployed[:, t]) & (c > target_cash), c - target_cash, 0.0)
        c -= excess
        e += excess
        basis += excess

        basis = (basis + e * taxed_dividends / 12.0) / (1.0 + inflation) ** (1.0 / 12.0)
        e *= 1.0 + stock_rets[:, t]
        c *= 1.0 + bill_rets[:, t]
        debt *= 1.0 + r_debt

        if history is not None:
            history[:, t + 1] = e + c - debt

    if tax_at_end:
        e = e - GAINS_TAX_RATE * np.maximum(0.0, e - basis)

    out: dict[str, np.ndarray] = {
        "wealth": e + c - debt,
        "ever_broke": ever_broke,
        "broke_months": broke_months,
        "ending_debt": debt,
    }
    if history is not None:
        out["history"] = history
    return out


def round100(months: float) -> int:
    return int(round(months * MONTHLY_SPEND / 100.0) * 100)


def p5_gain_ranges(wealths: list[np.ndarray]) -> list[list[int] | None]:
    """95% ranges for each row's 5th-percentile gain over row 0, resampling paired paths."""
    rng = np.random.default_rng(SEED)
    stacked = np.stack(wealths)
    n_paths = stacked.shape[1]
    gains = np.empty((RESAMPLES, len(wealths)))
    for i in range(RESAMPLES):
        p5 = np.percentile(stacked[:, rng.integers(0, n_paths, n_paths)], 5, axis=1)
        gains[i] = p5 - p5[0]
    lo, hi = np.percentile(gains, [2.5, 97.5], axis=0)
    return [
        None if k == 0 else [round100(float(lo[k])), round100(float(hi[k]))]
        for k in range(len(wealths))
    ]


def summarize_grid(
    stock_rets: np.ndarray,
    bill_rets: np.ndarray,
    unemployed: np.ndarray,
    expense: np.ndarray,
    had_crash_layoff: np.ndarray,
    start_wealth: float,
    independent_paths: bool = True,
    targets: tuple[int, ...] = CASH_TARGETS,
    **options: Any,
) -> dict[str, Any]:
    """Outcomes for each cash target on the same paths. `options` go to `run_strategy`."""

    def run(cash: int) -> dict[str, np.ndarray]:
        return run_strategy(
            stock_rets,
            bill_rets,
            unemployed,
            expense,
            start_wealth,
            float(cash),
            **options,
        )

    had_layoff = unemployed.any(axis=1)
    res0 = run(0)
    w0 = res0["wealth"]
    worst10 = w0 <= np.percentile(w0, 10)
    worst5 = w0 <= np.percentile(w0, 5)

    rows: list[dict[str, Any]] = []
    wealths: list[np.ndarray] = []
    for cash in targets:
        res = res0 if cash == 0 else run(cash)
        w = res["wealth"]
        wealths.append(w)
        p25, p10, p5, p1 = np.percentile(w, [25, 10, 5, 1])
        med = float(np.median(w))
        mean = float(np.mean(w))
        cvar5 = float(w[w <= p5].mean())
        diff = w - w0
        broke = res["ever_broke"]
        avg_broke_mo = (
            float(res["broke_months"][broke].mean()) if np.any(broke) else 0.0
        )

        rows.append(
            {
                "cashMonths": cash,
                "mean": round(mean, 2),
                "median": round(med, 2),
                "p25": round(float(p25), 2),
                "p10": round(float(p10), 2),
                "p5": round(float(p5), 2),
                "p1": round(float(p1), 2),
                "cvar5": round(cvar5, 2),
                "meanDollars": round100(mean),
                "medianDollars": round100(med),
                "p25Dollars": round100(float(p25)),
                "p10Dollars": round100(float(p10)),
                "p5Dollars": round100(float(p5)),
                "p1Dollars": round100(float(p1)),
                "cvar5Dollars": round100(cvar5),
                "brokePct": round(float(broke.mean()), 4),
                "avgBrokeMonths": round(avg_broke_mo, 1),
                "beat0Pct": round(float((diff > 1e-6).mean()), 4),
                "pairedMedDiff": round(float(np.median(diff)), 2),
                "pairedMedDiffDollars": round100(float(np.median(diff))),
                "pairedLayoffDiffDollars": (
                    round100(float(np.median(diff[had_layoff])))
                    if np.any(had_layoff)
                    else 0
                ),
                "pairedCrashLayoffDiffDollars": (
                    round100(float(np.median(diff[had_crash_layoff])))
                    if np.any(had_crash_layoff)
                    else 0
                ),
                "pairedWorst10DiffDollars": round100(float(np.median(diff[worst10]))),
                "pairedWorst5DiffDollars": round100(float(np.median(diff[worst5]))),
            }
        )

    # Rolling windows overlap and share shocks, so resampling them would understate error.
    ranges = p5_gain_ranges(wealths) if independent_paths else [None] * len(rows)
    for row, span in zip(rows, ranges, strict=True):
        row["p5GainDollars"] = row["p5Dollars"] - rows[0]["p5Dollars"]
        row["p5GainRange"] = span

    return {
        "startMonths": int(start_wealth),
        "startDollars": int(round(start_wealth * MONTHLY_SPEND)),
        "paths": int(len(stock_rets)),
        "hadLayoffPct": round(float(had_layoff.mean()), 4),
        "hadCrashLayoffPct": round(float(had_crash_layoff.mean()), 4),
        "rows": rows,
    }


def cash_effect(grid: dict[str, Any], cash_months: int = 6) -> dict[str, Any]:
    """What a cash target changed against no cash, in dollars, from a `summarize_grid`."""
    none = grid["rows"][0]
    row = next(r for r in grid["rows"] if r["cashMonths"] == cash_months)

    def change(key: str) -> int:
        return int(row[key] - none[key])

    return {
        "typical": row["pairedMedDiffDollars"],
        "p1": change("p1Dollars"),
        "p5": row["p5GainDollars"],
        "p5Range": row["p5GainRange"],
        "p10": change("p10Dollars"),
        "p25": change("p25Dollars"),
        "worst5Average": change("cvar5Dollars"),
    }


def downturn_layoff_effect(
    stock_rets: np.ndarray,
    bill_rets: np.ndarray,
    unemployed: np.ndarray,
    expense: np.ndarray,
    drawdowns: np.ndarray,
    start_wealth: float,
    min_months: int = 6,
) -> dict[str, Any]:
    """Six months of cash vs. none when a path's first long downturn layoff ends.

    The layoff starts with stocks 20% or more below their peak and lasts `min_months` or more.
    """
    h0, h6 = (
        run_strategy(
            stock_rets,
            bill_rets,
            unemployed,
            expense,
            start_wealth,
            cash,
            record_paths=True,
        )["history"]
        for cash in (0.0, 6.0)
    )
    horizon = unemployed.shape[1]
    before = np.pad(unemployed, ((0, 0), (1, 0)))[:, :-1]
    starts = unemployed & ~before & (drawdowns <= -0.20)
    at_end, at_horizon = [], []
    for i in np.flatnonzero(starts.any(axis=1)):
        for start in np.flatnonzero(starts[i]):
            back = np.flatnonzero(~unemployed[i, start:])
            end = start + int(back[0]) if len(back) else horizon
            if end - start >= min_months:
                at_end.append(h6[i, end] - h0[i, end])
                at_horizon.append(h6[i, -1] - h0[i, -1])
                break
    return {
        "paths": len(at_end),
        "whenPayReturns": round100(float(np.median(at_end))),
        "aheadWhenPayReturns": round(float(np.mean(np.array(at_end) > 0)), 4),
        "atHorizon": round100(float(np.median(at_horizon))),
    }


def robustness_checks(
    stock: np.ndarray,
    bill: np.ndarray,
    main: tuple[np.ndarray, ...],
    windows: tuple[np.ndarray, ...],
    baseline: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """How six months of cash vs. none on $300,000 changes when an assumption does.

    `main` holds the 20-year returns, T-bills, layoffs, bills, downturn-layoff flags and
    drawdowns behind the published results. `windows` holds the real 20-year windows.
    """
    sr, br, unemployed, expense, crash, drawdowns = main
    window_sr, window_br = windows
    shift = lower_return_shift(stock, bill)
    regimes = {"lower": shift_annual_return(sr, shift), "historical": sr}
    calm = np.zeros_like(unemployed)
    no_bills = np.zeros_like(expense)

    def grid(
        rets: np.ndarray,
        bills: np.ndarray = br,
        out_of_work: np.ndarray = unemployed,
        spending: np.ndarray = expense,
        flags: np.ndarray = crash,
        **options: Any,
    ) -> dict[str, Any]:
        return summarize_grid(
            rets,
            bills,
            out_of_work,
            spending,
            flags,
            60.0,
            targets=(0, 1, 6),
            **options,
        )

    rng = np.random.default_rng(SEED + 1)
    sizes = np.array(PEW_BILL_DOLLARS) / MONTHLY_SPEND
    draws = rng.choice(sizes, size=expense.shape, p=PEW_BILL_SHARES)
    pew_bills = np.where(expense > 0, draws, 0.0)
    largest = pew_bills.reshape(len(pew_bills), -1, 12).max(axis=2) * MONTHLY_SPEND
    largest = largest[largest > 0]

    blocks: dict[str, dict[str, Any]] = {}
    for months in BLOCK_MONTHS:
        rng = np.random.default_rng(SEED)
        s, b = sample_stationary_bootstrap(
            rng, stock, bill, N_BOOTSTRAP, sr.shape[1], float(months)
        )
        u, x, flags, _ = simulate_shocks(rng, s)
        blocks[str(months)] = {
            "lower": cash_effect(grid(shift_annual_return(s, shift), b, u, x, flags)),
            "historical": cash_effect(grid(s, b, u, x, flags)),
        }

    premiums = {
        str(round(gap * 100)): cash_effect(
            grid(shift_annual_return(sr, lower_return_shift(stock, bill, gap)))
        )
        for gap in STOCK_GAPS
    }

    rng = np.random.default_rng(SEED + 2)
    reseeds, lower_windows = [], None
    for _ in range(ROLLING_RESEEDS):
        u, x, flags, _ = simulate_shocks(rng, window_sr)
        run = grid(window_sr, window_br, u, x, flags, independent_paths=False)
        reseeds.append(cash_effect(run)["p5"])
        if lower_windows is None:
            lower_windows = cash_effect(
                grid(
                    shift_annual_return(window_sr, shift),
                    window_br,
                    u,
                    x,
                    flags,
                    independent_paths=False,
                )
            )
    each_window = slice(None, None, ROLLING_REPS)
    window_calm = np.zeros(window_sr[each_window].shape)

    taxed = {"track_basis": True, "tax_at_end": True, "inflation": INFLATION}
    at_end = {name: grid(rets, **taxed) for name, rets in regimes.items()}
    return {
        "published": {
            name: cash_effect(baseline[name]["60"])
            for name in ("lower", "historical", "rolling")
        },
        "noEmergencies": {
            **{
                name: cash_effect(grid(rets, br, calm, no_bills, calm.any(axis=1)))
                for name, rets in regimes.items()
            },
            "rolling": cash_effect(
                grid(
                    window_sr[each_window],
                    window_br[each_window],
                    window_calm.astype(bool),
                    window_calm,
                    window_calm.any(axis=1),
                    independent_paths=False,
                )
            ),
        },
        "pewBills": {
            "medianLargest": round(float(np.median(largest))),
            "share8500OrMore": round(float(np.mean(largest >= 8_500)), 4),
            **{
                name: cash_effect(grid(rets, spending=pew_bills))
                for name, rets in regimes.items()
            },
        },
        "taxAtEnd": {
            name: {"one": cash_effect(g, 1), "six": cash_effect(g)}
            for name, g in at_end.items()
        },
        "yearlyTax": {
            name: cash_effect(
                grid(
                    shift_annual_return(rets, -DIVIDEND_TAX_DRAG),
                    shift_annual_return(br, -INTEREST_TAX_DRAG),
                    taxed_dividends=DIVIDEND_YIELD - DIVIDEND_TAX_DRAG,
                    **taxed,
                )
            )
            for name, rets in regimes.items()
        },
        "blockMonths": blocks,
        "premiums": premiums,
        "rollingLower": lower_windows,
        "rollingReseedPoorGains": reseeds,
        "downturnLayoff": {
            name: downturn_layoff_effect(rets, br, unemployed, expense, drawdowns, 60.0)
            for name, rets in regimes.items()
        },
    }


def select_paired_trajectory(
    stock_rets: np.ndarray,
    bill_rets: np.ndarray,
    unemployed: np.ndarray,
    expense: np.ndarray,
    dd: np.ndarray,
    start_wealth: float = 24.0,
) -> dict[str, Any]:
    """Pick an illustrative 20-year path: cash leads after an early crash, then trails.

    This is a selected example, not a typical path. The counts returned with it let
    the guide say so: early crash layoffs, those where cash led by $8,000, those where
    cash was still ahead at the end, and those that also passed the size limits below.
    """
    h0 = run_strategy(
        stock_rets, bill_rets, unemployed, expense, start_wealth, 0.0, record_paths=True
    )["history"]
    h3 = run_strategy(
        stock_rets, bill_rets, unemployed, expense, start_wealth, 3.0, record_paths=True
    )["history"]
    h6 = run_strategy(
        stock_rets, bill_rets, unemployed, expense, start_wealth, 6.0, record_paths=True
    )["history"]

    # Look for a path with an early bear-market layoff (months 12..84, duration >= 6),
    # positive cash cushion at the trough (6mo ahead of 0mo by >= $8k), no debt ruin,
    # and realistic recovery where 0mo finishes ahead at year 20.
    best_idx = -1
    best_score = -1e18
    searched = min(2000, len(stock_rets))
    crash_layoffs = led = led_to_end = matched = 0
    for i in range(searched):
        early_unemp = unemployed[i, 12:84]
        if early_unemp.sum() < 6:
            continue
        early_crash_lo = early_unemp & (dd[i, 12:84] <= -0.25)
        if early_crash_lo.sum() < 4:
            continue
        crash_layoffs += 1
        diff_early = h6[i, 12:96] - h0[i, 12:96]
        max_lead = float(diff_early.max())
        end_diff = float(h6[i, -1] - h0[i, -1])
        if max_lead >= 1.6:
            led += 1
            led_to_end += end_diff > 0
        min_w0 = float(h0[i].min())
        end_w0 = float(h0[i, -1])
        if (
            max_lead < 1.6
            or end_diff > -5.0
            or end_diff < -25.0
            or min_w0 < 2.0
            or end_w0 < 100.0
            or end_w0 > 260.0
        ):
            continue
        matched += 1
        # Prefer a clean, legible advantage near +$12k to +$20k at trough and -$45k to -$85k at end
        score = -abs(max_lead * MONTHLY_SPEND - 16_000) - 0.3 * abs(
            end_diff * MONTHLY_SPEND + 65_000
        )
        if score > best_score:
            best_score = score
            best_idx = i

    if best_idx < 0:
        raise RuntimeError("No representative paired trajectory matched filter")

    # Find the main early layoff window for shading in the chart.
    layoff_months = np.where(unemployed[best_idx, :96])[0]
    first_lo_start = int(layoff_months[0])
    # Extend contiguously from first crash-layoff spell
    crash_months = np.where(unemployed[best_idx, :96] & (dd[best_idx, :96] <= -0.20))[0]
    anchor = int(crash_months[0]) if len(crash_months) else first_lo_start
    s_lo = anchor
    while s_lo > 0 and unemployed[best_idx, s_lo - 1]:
        s_lo -= 1
    e_lo = anchor
    while e_lo + 1 < unemployed.shape[1] and unemployed[best_idx, e_lo + 1]:
        e_lo += 1

    diff_series = h6[best_idx] - h0[best_idx]
    peak_adv_m = int(np.argmax(diff_series[:120]))

    points = []
    for m in range(0, stock_rets.shape[1] + 1, 3):
        in_lo = bool(unemployed[best_idx, max(0, m - 1)]) if m > 0 else False
        dd_pct = round(float(dd[best_idx, max(0, m - 1)] * 100), 1) if m > 0 else 0.0
        points.append(
            {
                "month": m,
                "year": round(m / 12.0, 2),
                "cash0": round100(float(h0[best_idx, m])),
                "cash3": round100(float(h3[best_idx, m])),
                "cash6": round100(float(h6[best_idx, m])),
                "inLayoff": in_lo,
                "drawdownPct": dd_pct,
            }
        )

    return {
        "pathIndex": int(best_idx),
        "pathsSearched": searched,
        "pathsEarlyCrashLayoff": crash_layoffs,
        "pathsCashLed": led,
        "pathsCashLedToEnd": int(led_to_end),
        "pathsMatched": matched,
        "startDollars": int(round(start_wealth * MONTHLY_SPEND)),
        "layoffStartYear": round(s_lo / 12.0, 2),
        "layoffEndYear": round((e_lo + 1) / 12.0, 2),
        "layoffDurationMonths": int(e_lo - s_lo + 1),
        "totalLayoffMonths": int(unemployed[best_idx].sum()),
        "troughLeadYear": round(peak_adv_m / 12.0, 2),
        "troughLeadDollars": round100(float(diff_series[peak_adv_m])),
        "troughCash0Dollars": round100(float(h0[best_idx, peak_adv_m])),
        "troughCash6Dollars": round100(float(h6[best_idx, peak_adv_m])),
        "endCash0Dollars": round100(float(h0[best_idx, -1])),
        "endCash3Dollars": round100(float(h3[best_idx, -1])),
        "endCash6Dollars": round100(float(h6[best_idx, -1])),
        "endDiffDollars": round100(float(diff_series[-1])),
        "points": points,
    }


def build_dataset() -> dict[str, Any]:
    raw, stock, bill = load_returns()
    n_hist = len(stock)
    stock_geom = geometric_annual(stock)
    bill_geom = geometric_annual(bill)
    shift = lower_return_shift(stock, bill)
    stock_low_geom = geometric_annual(shift_annual_return(stock, shift))

    rng = np.random.default_rng(SEED)

    # 1. Core 20-year bootstrap return & shock paths (shared across wealth & refill tests)
    sr20, br20 = sample_stationary_bootstrap(rng, stock, bill, N_BOOTSTRAP, 240)
    sr20_low = shift_annual_return(sr20, shift)
    unemp20, exp20, crash20, dd20 = simulate_shocks(rng, sr20)

    # 2. Rolling 20-year historical windows (965 windows x 20 shock draws = 19,300 paths)
    n_win20 = n_hist - 240 + 1
    hist_sr20 = np.repeat(
        np.array([stock[i : i + 240] for i in range(n_win20)]), ROLLING_REPS, axis=0
    )
    hist_br20 = np.repeat(
        np.array([bill[i : i + 240] for i in range(n_win20)]), ROLLING_REPS, axis=0
    )
    unemp_roll, exp_roll, crash_roll, _ = simulate_shocks(rng, hist_sr20)
    annual20 = np.prod(1.0 + hist_sr20[::ROLLING_REPS], axis=1) ** (1.0 / 20.0) - 1.0
    simulated20 = np.prod(1.0 + sr20, axis=1) ** (1.0 / 20.0) - 1.0

    baseline20yr: dict[str, dict[str, Any]] = {
        "historical": {},
        "lower": {},
        "rolling": {},
    }
    for sw in (12, 24, 60, 120):
        key = str(sw)
        baseline20yr["historical"][key] = summarize_grid(
            sr20, br20, unemp20, exp20, crash20, float(sw)
        )
        baseline20yr["lower"][key] = summarize_grid(
            sr20_low, br20, unemp20, exp20, crash20, float(sw)
        )
        baseline20yr["rolling"][key] = summarize_grid(
            hist_sr20,
            hist_br20,
            unemp_roll,
            exp_roll,
            crash_roll,
            float(sw),
            independent_paths=False,
        )

    # 3. 10-year and 30-year horizons (reuse 20-year directly for clean consistency)
    sr10, br10 = sample_stationary_bootstrap(rng, stock, bill, N_BOOTSTRAP, 120)
    sr10_low = shift_annual_return(sr10, shift)
    unemp10, exp10, crash10, _ = simulate_shocks(rng, sr10)

    sr30, br30 = sample_stationary_bootstrap(rng, stock, bill, N_BOOTSTRAP, 360)
    sr30_low = shift_annual_return(sr30, shift)
    unemp30, exp30, crash30, _ = simulate_shocks(rng, sr30)

    horizons: dict[str, dict[str, dict[str, Any]]] = {
        "10": {"historical": {}, "lower": {}},
        "20": {
            "historical": {
                "24": baseline20yr["historical"]["24"],
                "60": baseline20yr["historical"]["60"],
            },
            "lower": {
                "24": baseline20yr["lower"]["24"],
                "60": baseline20yr["lower"]["60"],
            },
        },
        "30": {"historical": {}, "lower": {}},
    }
    for sw in (24, 60):
        key = str(sw)
        horizons["10"]["historical"][key] = summarize_grid(
            sr10, br10, unemp10, exp10, crash10, float(sw)
        )
        horizons["10"]["lower"][key] = summarize_grid(
            sr10_low, br10, unemp10, exp10, crash10, float(sw)
        )
        horizons["30"]["historical"][key] = summarize_grid(
            sr30, br30, unemp30, exp30, crash30, float(sw)
        )
        horizons["30"]["lower"][key] = summarize_grid(
            sr30_low, br30, unemp30, exp30, crash30, float(sw)
        )

    # 4. Refill rule: from new savings vs. by selling stock, with and without the sale tax.
    regimes = {"historical": sr20, "lower": sr20_low}

    def refill_pair(sw: int, tax: float) -> dict[str, dict[str, Any]]:
        return {
            name: {
                mode: summarize_grid(
                    rets,
                    br20,
                    unemp20,
                    exp20,
                    crash20,
                    float(sw),
                    tax_on_sale=tax,
                    refill_mode=mode,
                )
                for mode in ("savings", "sell_stock")
            }
            for name, rets in regimes.items()
        }

    refill_comparison = {str(sw): refill_pair(sw, TAX_ON_SALE) for sw in (24, 60)}
    refill_no_tax = {str(sw): refill_pair(sw, 0.0) for sw in (24, 60)}

    # 5. Sensitivity analyses (career risk, low savings, liquidation tax, borrowing APR)
    unemp_hi, exp_hi, crash_hi, _ = simulate_shocks(
        rng, sr20, annual_layoff_base=0.08, crash_multiplier=4.0
    )
    unemp_lo, exp_lo, crash_lo, _ = simulate_shocks(
        rng, sr20, annual_layoff_base=0.02, crash_multiplier=1.5
    )

    sensitivity = {
        "highBeta": {
            str(sw): summarize_grid(sr20, br20, unemp_hi, exp_hi, crash_hi, float(sw))
            for sw in (12, 24, 60)
        },
        "lowRisk": {
            str(sw): summarize_grid(sr20, br20, unemp_lo, exp_lo, crash_lo, float(sw))
            for sw in (24, 60)
        },
        "lowSavings": {
            str(sw): summarize_grid(
                sr20, br20, unemp20, exp20, crash20, float(sw), monthly_savings=0.05
            )
            for sw in (12, 24)
        },
        "taxRates": {
            name: {
                "0": refill_no_tax["60"][name]["savings"],
                "7.5": baseline20yr[name]["60"],
                "15": summarize_grid(
                    rets, br20, unemp20, exp20, crash20, 60.0, tax_on_sale=0.15
                ),
            }
            for name, rets in regimes.items()
        },
        "trackedBasis": {
            name: summarize_grid(
                rets,
                br20,
                unemp20,
                exp20,
                crash20,
                60.0,
                track_basis=True,
                inflation=INFLATION,
            )
            for name, rets in regimes.items()
        },
        "borrowRates": {
            "0": summarize_grid(
                sr20, br20, unemp20, exp20, crash20, 12.0, borrow_apr_real=0.0
            ),
            "15": baseline20yr["historical"]["12"],
            "19": summarize_grid(
                sr20, br20, unemp20, exp20, crash20, 12.0, borrow_apr_real=0.19
            ),
        },
    }

    # 6. Representative paired household trajectory ($120k start, 20 years)
    trajectory = select_paired_trajectory(sr20, br20, unemp20, exp20, dd20, 24.0)

    # 7. The same comparison with one assumption changed at a time.
    robustness = robustness_checks(
        stock,
        bill,
        (sr20, br20, unemp20, exp20, crash20, dd20),
        (hist_sr20, hist_br20),
        baseline20yr,
    )

    return {
        "meta": {
            "first": raw["first"],
            "last": raw["last"],
            "months": n_hist,
            "stockRealGeomAnnual": round(stock_geom, 4),
            "billRealGeomAnnual": round(bill_geom, 4),
            "historicalErpAnnual": round(stock_geom - bill_geom, 4),
            "lowerShiftAnnual": round(shift, 6),
            "lowerStockRealGeomAnnual": round(stock_low_geom, 4),
            "lowerErpAnnual": round(stock_low_geom - bill_geom, 4),
            "seed": SEED,
            "bootstrapPaths": N_BOOTSTRAP,
            "rollingWindows20yr": n_win20,
            "rollingPaths20yr": n_win20 * ROLLING_REPS,
            "worst20yrRealAnnual": round(float(annual20.min()), 4),
            "worst20yrStart": yyyymm(raw["first"], int(annual20.argmin())),
            "poor20yrRealAnnual": round(float(np.quantile(annual20, 0.05)), 4),
            "simulatedPoor20yrRealAnnual": round(
                float(np.quantile(simulated20, 0.05)), 4
            ),
            "simulatedBelowWorst20yr": round(
                float(np.mean(simulated20 < annual20.min())), 4
            ),
            "meanBlockMonths": int(MEAN_BLOCK_MONTHS),
            "monthlySpendBaseline": int(MONTHLY_SPEND),
            "monthlySavingsBaseline": int(MONTHLY_SAVINGS * MONTHLY_SPEND),
            "taxOnSaleBaseline": TAX_ON_SALE,
            "borrowAprRealBaseline": BORROW_APR_REAL,
            "resamples": RESAMPLES,
            "basisInflation": INFLATION,
            "shareOfMonthsUnemployed": round(float(unemp20.mean()), 4),
            "meanMonthlyExpenseDollars": round(float(exp20.mean()) * MONTHLY_SPEND),
            "lowSavingsMonthlyDollars": round(0.05 * MONTHLY_SPEND),
            "lowSavingsNetMonthlyDollars": round(
                float(0.05 * (1.0 - unemp20.mean()) - exp20.mean() - unemp20.mean())
                * MONTHLY_SPEND
            ),
        },
        "baseline20yr": baseline20yr,
        "horizons": horizons,
        "refillComparison": refill_comparison,
        "refillNoTax": refill_no_tax,
        "sensitivity": sensitivity,
        "pairedTrajectory": trajectory,
        "robustness": robustness,
    }


def main() -> None:
    dataset = build_dataset()
    OUT_PATH.write_text(json.dumps(dataset, indent=2) + "\n")
    m = dataset["meta"]
    print(
        f"Wrote {OUT_PATH.relative_to(HERE)} "
        f"({OUT_PATH.stat().st_size // 1024} KB) | "
        f"hist ERP={m['historicalErpAnnual'] * 100:.2f}%, "
        f"lower ERP={m['lowerErpAnnual'] * 100:.2f}%"
    )


if __name__ == "__main__":
    main()
