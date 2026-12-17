"""Write the JSON the Summitward guide reads.

Combines the break-even screen (breakeven.py, at the current effective fed
funds rate) with the quarterly Federal Reserve history in
data/fed_history_quarterly.csv (built by build_history.py from the Fed's Data
Download Program files for G.19, the charge-off release and H.15).

Usage: python export_site_json.py <funding_rate_pct> <funding_as_of> <out.json>
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from breakeven import run

HERE = Path(__file__).parent
INPUT_KEYS = (
    "required_return",
    "rewards_kept",
    "opex_cut",
    "fee_share_in_cap",
    "loss_multiplier",
    "combined",
    "risk_premium_as_return",
)


def history() -> list[dict]:
    rows = []
    with (HERE / "data" / "fed_history_quarterly.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                ff = float(r["fedfunds_qavg_pct"])
                co = float(r["chargeoff_rate_sa_pct"])
            except ValueError:
                continue  # quarter without a charge-off rate yet
            card = r["card_rate_assessed_interest_pct"]
            rows.append(
                {
                    "q": r["quarter"],
                    "ff": round(ff, 2),
                    "co": round(co, 2),
                    "card": round(float(card), 2) if card else None,
                    "over": ff + co > 10,  # before rounding: 1987Q3 is 10.003
                }
            )
    return rows


def main() -> None:
    funding, as_of, out = float(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    hist = history()
    over = [h["q"] for h in hist if h.pop("over")]
    be = run(funding)
    summary = []
    for s in be["scenarios"]:
        summary.append(
            {
                "key": s["key"],
                "label": s["label"],
                "inputs": {k: s[k] for k in INPUT_KEYS},
                "needed": s["needed_yield"],
                "clears": {
                    cap: {
                        "share": c["share_of_borrower_balances"],
                        "lowest": c["lowest_fico_clearing"],
                        "from": c["every_band_from"],
                        "share_from": c["share_from"],
                    }
                    for cap, c in s["clears"].items()
                },
            }
        )
    data = {
        "meta": {
            "funding": funding,
            "funding_as_of": as_of,
            "history_first": hist[0]["q"],
            "history_last": hist[-1]["q"],
            "quarters": len(hist),
            "quarters_ff_plus_co_over_10": len(over),
            "finance_charge_fee_share": be["finance_charge_fee_share"],
            "losses": be["loss_multipliers"],
            "borrower_weight": {b["fico"]: b["borrower_weight"] for b in be["bands"]},
        },
        "breakeven": summary,
        "history": hist,
    }
    out.write_text(json.dumps(data, indent=1) + "\n")
    print(f"wrote {out}: {len(hist)} quarters, {len(over)} over 10%")


if __name__ == "__main__":
    main()
