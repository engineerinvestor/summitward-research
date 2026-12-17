"""Break-even credit card yield by FICO band, against a fixed APR cap.

Inputs are Table 2 of Drechsler, Jung, Peng, Supera and Zhou, "Credit Card
Banking" (NY Fed Staff Report 1143, revised Aug 2026): lifetime income and
cost rates as a percent of average daily balance (ADB) for accounts
originated 2015-2017 and followed to Dec 2023. Panel A covers borrowers
(accounts in the months they revolve), Panel B active transactors (months they
pay in full) and Panel C all users together.

Revolvers only (Panel A). The yield a lender needs from interest (and, unless
fees count toward the cap, from fees) to cover its costs and earn a required
return is

    needed = funding + charge_offs * loss_multiplier + opex * (1 - opex_cut)
             - (interchange - rewards * rewards_kept)
             - fees * (1 - fee_share_in_cap)
             + required_return [+ the band's default-risk premium]

fee_share_in_cap is 0 when every fee sits on top of the capped APR, 1 when
every fee must fit inside it, and FINANCE_CHARGE_FEE_SHARE for the reading
closest to S.381, which counts finance charges (balance-transfer and
cash-advance fees under Regulation Z) but not late or annual fees.

Pay-in-full accounts counted (Panel C). A bank that judges a band as a whole
can use the income from its pay-in-full months to carry its revolving months.
With w the borrowers' share of the band's balances, interest is earned only on
the borrower share, so the yield needed on revolving balances is

    needed = (funding + C.charge_offs * loss_multiplier + C.opex * (1 - opex_cut)
              - (C.interchange - C.rewards * rewards_kept)
              - C.fees * (1 - fee_share_in_cap) + required_return) / w
             [+ the band's default-risk premium, which applies to borrowers]

Funding is charged on all balances, pay-in-full balances included. w comes
from interchange, which both panels report: C = w * A + (1 - w) * B. Charge-
offs give the same w within 0.005 (transactors have none).

A band "clears" a cap when needed <= cap. This is an accounting screen on
published averages, not a forecast: it holds the borrower mix, spending and
each band's loss pattern fixed, and the paper's effective APR counts 0% promo
months, so a capped APR would collect somewhat less than the cap.

Usage: python breakeven.py [funding_rate_pct]
"""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import asdict, dataclass, replace
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"
CAPS = (10.0, 15.0, 18.0)

# CFPB, The Consumer Credit Card Market (Dec 2025), p.5: cardholders paid
# $31.3B in fees in 2024, $17.0B of them late fees; fees other than late and
# annual fees, led by balance-transfer fees, were $5.6B. The finance-charge fees
# are at most that $5.6B, so this share is an upper bound, applied evenly to
# every band because the paper does not split fees by type.
FINANCE_CHARGE_FEE_SHARE = round(5.6 / 31.3, 3)

# The quarters the paper's accounts were followed, for scaling losses.
SAMPLE_QUARTERS = ("2015Q1", "2023Q4")


def _rows(name: str) -> list[dict]:
    with (DATA / name).open() as f:
        rows = list(csv.DictReader(line for line in f if not line.startswith("#")))
    return [r for r in rows if r["fico_bin"].isdigit()]


@dataclass(frozen=True)
class Band:
    fico: int
    adb_share: float
    spread_over_ffr: float
    net_charge_off: float
    interchange: float
    rewards: float
    fees: float
    opex: float
    roa: float
    default_risk_premium: float
    # Panel C (all users) for the same band, and the borrowers' balance share.
    all_net_charge_off: float = 0.0
    all_interchange: float = 0.0
    all_rewards: float = 0.0
    all_fees: float = 0.0
    all_opex: float = 0.0
    borrower_weight: float = 1.0


def load_bands() -> list[Band]:
    a = _rows("sr1143_table2_borrowers.csv")
    b = {int(r["fico_bin"]): r for r in _rows("sr1143_table2_transactors.csv")}
    c = {int(r["fico_bin"]): r for r in _rows("sr1143_table2_all_users.csv")}
    bands = []
    for r in a:
        fico = int(r["fico_bin"])
        x_a = float(r["interchange"])
        x_b = float(b[fico]["interchange"])
        x_c = float(c[fico]["interchange"])
        w = round((x_b - x_c) / (x_b - x_a), 3)
        bands.append(
            Band(
                fico=fico,
                **{k: float(v) for k, v in r.items() if k != "fico_bin"},
                all_net_charge_off=float(c[fico]["net_charge_off"]),
                all_interchange=x_c,
                all_rewards=float(c[fico]["rewards"]),
                all_fees=float(c[fico]["fees"]),
                all_opex=float(c[fico]["opex"]),
                borrower_weight=w,
            )
        )
    assert abs(sum(x.adb_share for x in bands) - 100.0) < 0.1, (
        "ADB shares must sum to 100"
    )
    for x in bands:  # transactors have no charge-offs, so C = w * A for them
        w_co = x.all_net_charge_off / x.net_charge_off
        assert abs(w_co - x.borrower_weight) < 0.005, (x.fico, w_co)
    return bands


def chargeoff_history() -> dict[str, float]:
    out = {}
    with (DATA / "fed_history_quarterly.csv").open() as f:
        for r in csv.DictReader(f):
            if r["chargeoff_rate_sa_pct"]:
                out[r["quarter"]] = float(r["chargeoff_rate_sa_pct"])
    return out


def loss_multipliers() -> dict:
    """Card charge-off rates (all banks, SA) relative to the paper's window."""
    co = chargeoff_history()
    lo, hi = SAMPLE_QUARTERS
    sample = [v for q, v in co.items() if lo <= q <= hi]
    base = sum(sample) / len(sample)
    last4 = sorted(co)[-4:]
    y2024 = [co[f"2024Q{i}"] for i in range(1, 5)]
    return {
        "sample_avg_chargeoff": round(base, 2),
        "last_four_quarters": f"{last4[0]}-{last4[-1]}",
        "last_four_avg_chargeoff": round(sum(co[q] for q in last4) / 4, 2),
        "last_year": round(sum(co[q] for q in last4) / 4 / base, 2),
        "y2024_avg_chargeoff": round(sum(y2024) / 4, 2),
        "y2024": round(sum(y2024) / 4 / base, 2),
        "peak_quarter": max(co, key=co.get),
        "peak": round(max(co.values()) / base, 2),
    }


@dataclass(frozen=True)
class Scenario:
    key: str
    label: str
    required_return: float = 0.0
    rewards_kept: float = 1.0
    opex_cut: float = 0.0  # fraction of operating expense removed
    fee_share_in_cap: float = 0.0  # 0: fees outside the cap; 1: all inside
    loss_multiplier: float = 1.0
    combined: bool = False  # count pay-in-full accounts in each band
    risk_premium_as_return: bool = False  # add the band's Table 4 premium


def needed_yield(b: Band, funding: float, s: Scenario) -> float:
    premium = b.default_risk_premium if s.risk_premium_as_return else 0.0
    if not s.combined:
        return (
            funding
            + b.net_charge_off * s.loss_multiplier
            + b.opex * (1.0 - s.opex_cut)
            - (b.interchange - b.rewards * s.rewards_kept)
            - b.fees * (1.0 - s.fee_share_in_cap)
            + s.required_return
            + premium
        )
    per_all_balances = (
        funding
        + b.all_net_charge_off * s.loss_multiplier
        + b.all_opex * (1.0 - s.opex_cut)
        - (b.all_interchange - b.all_rewards * s.rewards_kept)
        - b.all_fees * (1.0 - s.fee_share_in_cap)
        + s.required_return
    )
    return per_all_balances / b.borrower_weight + premium


def scenarios(losses: dict) -> list[Scenario]:
    zero = Scenario("zero_profit", "Today's costs, zero profit")
    bank = Scenario(
        "bank_return", "Today's costs, 1.5% bank-average return", required_return=1.5
    )
    no_rewards = Scenario(
        "no_rewards",
        "Rewards cut to zero, 1.5% return",
        required_return=1.5,
        rewards_kept=0.0,
    )
    lean = Scenario(
        "no_rewards_lean",
        "Rewards cut to zero, operating costs cut 25%, 1.5% return",
        required_return=1.5,
        rewards_kept=0.0,
        opex_cut=0.25,
    )
    lean_zero = Scenario(
        "zero_profit_lean",
        "Rewards cut to zero, operating costs cut 25%, zero profit",
        rewards_kept=0.0,
        opex_cut=0.25,
    )
    fc = FINANCE_CHARGE_FEE_SHARE
    out = [
        zero,
        bank,
        no_rewards,
        lean,
        lean_zero,
        Scenario(
            "fees_in_cap",
            "All fees inside the cap (stricter than S.381), 1.5% return",
            required_return=1.5,
            fee_share_in_cap=1.0,
        ),
        replace(
            zero,
            key="zero_profit_fc_fees",
            label="Zero profit, finance-charge fees inside the cap (S.381)",
            fee_share_in_cap=fc,
        ),
        replace(
            lean_zero,
            key="zero_profit_lean_fc_fees",
            label="No rewards, opex cut 25%, zero profit, finance-charge fees inside",
            fee_share_in_cap=fc,
        ),
    ]
    for tag, name in (("last_year", "past year"), ("y2024", "2024")):
        m = losses[tag]
        out += [
            replace(
                zero,
                key=f"zero_profit_loss_{tag}",
                label=f"Zero profit, losses at the {name}'s rate (x{m})",
                loss_multiplier=m,
            ),
            replace(
                bank,
                key=f"bank_return_loss_{tag}",
                label=f"1.5% return, losses at the {name}'s rate (x{m})",
                loss_multiplier=m,
            ),
        ]
    out += [
        replace(
            zero,
            key="zero_profit_loss_double",
            label="Zero profit, losses doubled",
            loss_multiplier=2.0,
        ),
        replace(
            bank,
            key="bank_return_loss_double",
            label="1.5% return, losses doubled",
            loss_multiplier=2.0,
        ),
        Scenario(
            "risk_premium",
            "Required return = the band's default-risk premium (Table 4)",
            risk_premium_as_return=True,
        ),
        replace(
            zero,
            key="combined_zero_profit",
            label="Pay-in-full accounts counted, today's costs, zero profit",
            combined=True,
        ),
        replace(
            bank,
            key="combined_bank_return",
            label="Pay-in-full accounts counted, today's costs, 1.5% return",
            combined=True,
        ),
        replace(
            no_rewards,
            key="combined_no_rewards",
            label="Pay-in-full accounts counted, no rewards, 1.5% return",
            combined=True,
        ),
        replace(
            lean_zero,
            key="combined_zero_profit_lean",
            label="Pay-in-full accounts counted, no rewards, opex cut 25%, zero profit",
            combined=True,
        ),
    ]
    return out


def run(funding: float) -> dict:
    bands = load_bands()
    losses = loss_multipliers()
    out: dict = {
        "funding_rate": funding,
        "source": "NY Fed SR 1143 (rev. Aug 2026), Table 2 Panels A-C, Table 4",
        "finance_charge_fee_share": FINANCE_CHARGE_FEE_SHARE,
        "loss_multipliers": losses,
        "bands": [asdict(b) for b in bands],
        "observed_effective_apr": {
            b.fico: round(b.spread_over_ffr + funding, 2) for b in bands
        },
        "scenarios": [],
    }
    for s in scenarios(losses):
        exact = {b.fico: needed_yield(b, funding, s) for b in bands}
        needed = {k: round(v, 2) for k, v in exact.items()}
        clears = {}
        for cap in CAPS:
            # Decide on unrounded yields, as the site's calculator does.
            ok = [b for b in bands if exact[b.fico] <= cap + 1e-9]
            # The run of bands from the top down that all clear. A band below a
            # failing band can clear on its own (660 at 15% with a 1.5% return).
            run_ = []
            for b in sorted(bands, key=lambda b: -b.fico):
                if exact[b.fico] > cap + 1e-9:
                    break
                run_.append(b)
            clears[str(cap)] = {
                "share_of_borrower_balances": round(sum(b.adb_share for b in ok), 2),
                "lowest_fico_clearing": min((b.fico for b in ok), default=None),
                "every_band_from": min((b.fico for b in run_), default=None),
                "share_from": round(sum(b.adb_share for b in run_), 2),
            }
        out["scenarios"].append({**asdict(s), "needed_yield": needed, "clears": clears})
    return out


def main() -> None:
    funding = float(sys.argv[1]) if len(sys.argv) > 1 else 3.6
    res = run(funding)
    path = HERE / f"breakeven_ff{funding:.2f}.json"
    path.write_text(json.dumps(res, indent=2) + "\n")
    print(f"funding {funding:.2f}%  -> {path.name}")
    print(f"loss multipliers {res['loss_multipliers']}")
    for s in res["scenarios"]:
        row = "  ".join(f"{k}:{v:5.2f}" for k, v in s["needed_yield"].items())
        print(f"\n{s['label']}\n  {row}")
        for cap, c in s["clears"].items():
            print(
                f"  cap {cap:>4}%: every band from {c['every_band_from']} up"
                f" ({c['share_from']:.2f}%); all clearing bands"
                f" {c['share_of_borrower_balances']:.2f}%, lowest"
                f" {c['lowest_fico_clearing']}"
            )


if __name__ == "__main__":
    main()
