"""Break-even credit card yield by FICO band, against a fixed APR cap.

Inputs are the borrower panel of Drechsler, Jung, Peng, Supera and Zhou,
"Credit Card Banking" (NY Fed Staff Report 1143, revised Aug 2026), Table 2
Panel A: lifetime income and cost rates as a percent of average daily balance
(ADB) for revolving accounts originated 2015-2017 and followed to Dec 2023.

For each band, the yield a lender needs from interest (and, unless fees count
toward the cap, from fees) to cover its costs and earn a required return is

    needed = funding + charge_offs + opex * (1 - opex_cut)
             - (interchange - rewards * rewards_kept)
             - fees_offset
             + required_return

where fees_offset is the band's fee income when fees sit outside the cap and
zero when the cap counts them. A band "clears" a cap when needed <= cap.

What this leaves out: any change in who borrows or how much (a cap changes
both), charge-offs under a different borrower mix, the 0% promo periods inside
the paper's effective APR, and any repricing of annual fees. It is an
accounting screen on published averages, not a forecast.

Usage: python breakeven.py [funding_rate_pct]
"""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data" / "sr1143_table2_borrowers.csv"
CAPS = (10.0, 15.0, 18.0)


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


@dataclass(frozen=True)
class Scenario:
    key: str
    label: str
    required_return: float = 0.0
    rewards_kept: float = 1.0
    opex_cut: float = 0.0  # fraction of operating expense removed
    fees_count_toward_cap: bool = False


def load_bands(path: Path = DATA) -> list[Band]:
    with path.open() as f:
        rows = [
            r for r in csv.DictReader(line for line in f if not line.startswith("#"))
        ]
    bands = []
    for r in rows:
        if not r["fico_bin"].isdigit():
            continue
        bands.append(
            Band(
                fico=int(r["fico_bin"]),
                **{k: float(r[k]) for k in r if k != "fico_bin"},
            )
        )
    assert abs(sum(b.adb_share for b in bands) - 100.0) < 0.1, (
        "ADB shares must sum to 100"
    )
    return bands


def needed_yield(b: Band, funding: float, s: Scenario) -> float:
    fees_offset = 0.0 if s.fees_count_toward_cap else b.fees
    return (
        funding
        + b.net_charge_off
        + b.opex * (1.0 - s.opex_cut)
        - (b.interchange - b.rewards * s.rewards_kept)
        - fees_offset
        + s.required_return
    )


SCENARIOS = [
    Scenario("zero_profit", "Today's costs, zero profit"),
    Scenario(
        "bank_return", "Today's costs, 1.5% bank-average return", required_return=1.5
    ),
    Scenario(
        "no_rewards",
        "Rewards cut to zero, 1.5% return",
        required_return=1.5,
        rewards_kept=0.0,
    ),
    Scenario(
        "no_rewards_lean",
        "Rewards cut to zero, operating costs cut 25%, 1.5% return",
        required_return=1.5,
        rewards_kept=0.0,
        opex_cut=0.25,
    ),
    Scenario(
        "zero_profit_lean",
        "Rewards cut to zero, operating costs cut 25%, zero profit",
        rewards_kept=0.0,
        opex_cut=0.25,
    ),
    Scenario(
        "fees_in_cap",
        "All fees inside the cap (stricter than S.381), 1.5% return",
        required_return=1.5,
        fees_count_toward_cap=True,
    ),
]


def run(funding: float) -> dict:
    bands = load_bands()
    out: dict = {
        "funding_rate": funding,
        "source": "NY Fed SR 1143 (rev. Aug 2026), Table 2 Panel A, borrowers",
        "bands": [asdict(b) for b in bands],
        "observed_effective_apr": {
            b.fico: round(b.spread_over_ffr + funding, 2) for b in bands
        },
        "scenarios": [],
    }
    for s in SCENARIOS:
        needed = {b.fico: round(needed_yield(b, funding, s), 2) for b in bands}
        clears = {}
        for cap in CAPS:
            ok = [b for b in bands if needed[b.fico] <= cap]
            # The run of bands from the top down that all clear. A band below a
            # failing band can clear on its own (660 at 15% with a 1.5% return).
            run_ = []
            for b in sorted(bands, key=lambda b: -b.fico):
                if needed[b.fico] > cap:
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
