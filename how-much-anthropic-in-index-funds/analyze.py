#!/usr/bin/env python3
"""Anthropic held per $100,000 of VOO, VTI, VT and VTI/VXUS, directly and through companies.

Look-through shares = fund's shares of a company / company's shares outstanding
                      x the company's Anthropic shares.
No price of the holding company is needed. Standard library only.

    python3 analyze.py            print the tables
    python3 analyze.py --write    also write output/how-much-anthropic-in-index-funds.json
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "output" / "how-much-anthropic-in-index-funds.json"

ANT_THEN, ANT_NOW = 106.45, 157.05  # closes, November 30 and December 24, 2026
PER = 100_000

# Anthropic, final prospectus and closing 8-K.
OUTSTANDING = 13_366_642_276  # Class A + Class N after the IPO, over-allotment included
OWN_FUND = 846_840_960  # of which held by Anthropic's own subsidiary
IPO_SHARES = 1_127_000_000
RUSSELL_SHARES = 980_000_000  # count in FTSE Russell's November 19 notice
CLASS_A = 7_583_103_996  # Class A after the IPO; the stock VTI's index holds
EARLY_SALES = 315_000_000  # employee shares free to sell from the first trading day
AMAZON_NOTES = 1_547_676_309  # more shares if every Amazon note converted
SERIES_G, SERIES_H = 25.91, 58.90  # price per share after the 10-for-1 conversion

# How the derived rows in stakes.csv were sized.
DERIVED = {
    "Zoom": 4.7e9 / 88.91,  # stated value / November 20 close
    "Salesforce": 5.1e9 / SERIES_H,  # October 31 carrying value, if marked at Series H
    "Micron": 3.51e9 / 121.04,  # December 3 value / that day's close
}
# Most NVIDIA and Microsoft could have bought before the IPO: full commitment at Series G.
PRE_IPO_CEILING = {"NVDA": 10e9 / SERIES_G, "MSFT": 5e9 / SERIES_G}

BUCKETS = ("direct", "amazon", "alphabet", "others")


def rows(name: str) -> list[dict[str, str]]:
    with open(HERE / "data" / name, newline="") as f:
        return list(csv.DictReader(f))


def load():
    funds = {
        r["fund"]: {
            "netAssets": float(r["net_assets_usd_bn_2026_11_30"]) * 1e9,
            "then": float(r["price_2026_11_30"]),
            "now": float(r["price_2026_12_24"]),
        }
        for r in rows("funds.csv")
    }
    held: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in rows("fund_holdings.csv"):
        ticker = "GOOG" if r["ticker"] == "GOOGL" else r["ticker"]
        held[r["fund"]][ticker] += int(r["shares"])
    stakes = [
        {
            "holder": r["holder"],
            "ticker": r["ticker"],
            "shares": int(r["anthropic_shares"]),
            "evidence": r["evidence"],
            "outstanding": int(r["holder_shares_outstanding"]),
        }
        for r in rows("stakes.csv")
    ]
    return funds, held, stakes


FUNDS, HELD, STAKES = load()


def owned(fund: str, ticker: str) -> float:
    """Share of the company that the whole fund owns."""
    out = next(s["outstanding"] for s in STAKES if s["ticker"] == ticker)
    return HELD[fund][ticker] / out


def bucket(ticker: str) -> str:
    return {"AMZN": "amazon", "GOOG": "alphabet"}.get(ticker, "others")


def shares_per(fund: str, direct: float | None = None, when: str = "now") -> dict:
    """Anthropic shares behind $100,000 of the fund, by route."""
    f = FUNDS[fund]
    # The fund's assets are carried to the later date with its share price, so new money
    # is assumed to buy everything in proportion.
    scale = PER / (f["netAssets"] * f[when] / f["then"])
    out = dict.fromkeys(BUCKETS, 0.0)
    out["direct"] = (HELD[fund]["ANT"] if direct is None else direct) * scale
    for s in STAKES:
        out[bucket(s["ticker"])] += owned(fund, s["ticker"]) * s["shares"] * scale
    out["notes"] = owned(fund, "AMZN") * AMAZON_NOTES * scale
    return out


def mix(weights: dict[str, float], parts: dict[str, dict]) -> dict:
    keys = (*BUCKETS, "notes")
    return {k: sum(w * parts[f][k] for f, w in weights.items()) for k in keys}


def dollars(shares: dict, price: float) -> dict:
    d = {k: round(v * price, 1) for k, v in shares.items()}
    d["total"] = round(sum(shares[k] for k in BUCKETS) * price, 1)
    d["withNotes"] = round(
        (sum(shares[k] for k in BUCKETS) + shares["notes"]) * price, 1
    )
    return d


def extra(fund: str, ticker: str, shares: float) -> float:
    """Dollars per $100,000 that more Anthropic shares at a company would add."""
    f = FUNDS[fund]
    assets = f["netAssets"] * f["now"] / f["then"]
    return owned(fund, ticker) * shares / assets * PER * ANT_NOW


def main() -> None:
    # VT's index added Anthropic after the close on December 18, so its November 30
    # count is out of date. Assume it now owns the same share of Anthropic's float as of
    # Microsoft, whose shares nearly all trade, with two readings of that float.
    rate = owned("VT", "MSFT")
    vt_low, vt_high = rate * RUSSELL_SHARES, rate * IPO_SHARES
    vt_mid = (vt_low + vt_high) / 2

    now = {f: shares_per(f) for f in ("VOO", "VTI", "VXUS")}
    now["VT"] = shares_per("VT", vt_mid)
    then = {f: shares_per(f, when="then") for f in FUNDS}
    sixty = {"VTI": 0.6, "VXUS": 0.4}

    table = {f: dollars(s, ANT_NOW) for f, s in now.items()}
    table["60/40"] = dollars(mix(sixty, now), ANT_NOW)
    table_then = {f: dollars(s, ANT_THEN) for f, s in then.items()}
    table_then["60/40"] = dollars(mix(sixty, then), ANT_THEN)
    vt_range = [dollars(shares_per("VT", d), ANT_NOW) for d in (vt_low, vt_high)]

    # VTI's November 30 count fits an index float of 15% of Class A. Morningstar rounds to
    # the nearest 5% and reviewed large new listings on December 23; result not found.
    vti_rate = owned("VTI", "MSFT")
    fitted = HELD["VTI"]["ANT"] / vti_rate / CLASS_A
    vti_up = shares_per("VTI", 0.20 * CLASS_A * vti_rate)
    vt_up = shares_per("VT", rate * (IPO_SHARES + EARLY_SALES))

    held_by_others = OUTSTANDING - OWN_FUND
    listed = sum(s["shares"] for s in STAKES)
    vti_assets = FUNDS["VTI"]["netAssets"] * FUNDS["VTI"]["now"] / FUNDS["VTI"]["then"]
    vti_all = owned("VTI", "MSFT") * held_by_others  # if every share could be indexed
    vti_reach = sum(now["VTI"][k] for k in BUCKETS) * vti_assets / PER

    result = {
        "asOf": {"holdings": "2026-11-30", "prices": "2026-12-24"},
        "antPrice": {"then": ANT_THEN, "now": ANT_NOW},
        "sharesPer100k": {
            f: {k: round(v, 5) for k, v in s.items()} for f, s in now.items()
        },
        "table": table,
        "tableNov30": table_then,
        "vtRange": {
            "direct": [r["direct"] for r in vt_range],
            "total": [r["total"] for r in vt_range],
            "shares": [round(vt_low), round(vt_high)],
            "nov30Shares": HELD["VT"]["ANT"],
        },
        "ifFloatRises": {
            "vtiFittedFactorPct": round(100 * fitted, 1),
            "VTI": dollars(vti_up, ANT_NOW),
            "60/40": dollars(mix(sixty, {**now, "VTI": vti_up}), ANT_NOW),
            "VT": dollars(vt_up, ANT_NOW),
        },
        "company": {
            "outstanding": OUTSTANDING,
            "ownSubsidiary": OWN_FUND,
            "heldByOthers": held_by_others,
            "marketValueTrillion": round(held_by_others * ANT_NOW / 1e12, 2),
            "ipoPct": round(100 * IPO_SHARES / held_by_others, 1),
            "amazonPct": round(100 * STAKES[0]["shares"] / held_by_others, 1),
            "alphabetPct": round(100 * STAKES[1]["shares"] / held_by_others, 1),
            "otherListedPct": round(
                100
                * (listed - STAKES[0]["shares"] - STAKES[1]["shares"])
                / held_by_others,
                1,
            ),
            "outOfReachPct": round(
                100 * (1 - (IPO_SHARES + listed) / held_by_others), 1
            ),
        },
        "vtiOwns": {
            "microsoftPct": round(100 * owned("VTI", "MSFT"), 2),
            "ipoSharesPct": round(100 * HELD["VTI"]["ANT"] / IPO_SHARES, 2),
            "allAnthropicPct": round(100 * HELD["VTI"]["ANT"] / held_by_others, 2),
            "reachPctOfFull": round(100 * vti_reach / vti_all),
            "fullWeightPct": round(100 * vti_all * ANT_NOW / vti_assets, 2),
        },
        "stakes": [
            {**s, "valueBillion": round(s["shares"] * ANT_NOW / 1e9, 1)} for s in STAKES
        ],
        "notes": {
            "shares": AMAZON_NOTES,
            "valueBillion": round(AMAZON_NOTES * ANT_NOW / 1e9),
            "gainBillion": 140.3,
            "taxBillion": 34.6,
            "taxPct": round(100 * 34.6 / 140.3),
        },
        "sensitivity": {
            "nvidiaPer100MShares": {
                f: round(extra(f, "NVDA", 100e6), 1) for f in ("VOO", "VTI", "VT")
            },
            "nvidiaMicrosoftCeiling": {
                f: round(sum(extra(f, t, n) for t, n in PRE_IPO_CEILING.items()), 1)
                for f in ("VOO", "VTI", "VT")
            },
            "vtiMinusVoo": round(table["VTI"]["total"] - table["VOO"]["total"], 1),
            "vtiIndirectAt25PctOff": round(
                table["VTI"]["direct"]
                + 0.75 * (table["VTI"]["total"] - table["VTI"]["direct"]),
                1,
            ),
            "switchTax": round(40_000 * 0.15),
        },
    }

    for s in STAKES:
        if s["holder"] in DERIVED:
            assert abs(s["shares"] / DERIVED[s["holder"]] - 1) < 0.001, s["holder"]

    print(f"Per ${PER:,} at December 24, 2026 closes")
    for f in ("VOO", "VTI", "60/40", "VT", "VXUS"):
        print(f"  {f:6}", {k: round(v) for k, v in table[f].items()})
    print("November 30:", {f: round(t["total"]) for f, t in table_then.items()})
    for k in ("vtRange", "ifFloatRises", "company", "vtiOwns", "notes", "sensitivity"):
        print(k, json.dumps(result[k]))

    if "--write" in sys.argv:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps(result, indent=2) + "\n")
        print("Wrote", OUT.relative_to(HERE))


if __name__ == "__main__":
    main()
