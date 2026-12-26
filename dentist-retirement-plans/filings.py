"""What retirement plans dental offices file for: 2025 Form 5500-SF and Form 5500.

Reads the Department of Labor's public "Latest" files for plan year 2025, keeps
calendar-year plans that are not final filings, and counts plan features by the codes
the sponsor reported. Standard library only.

Owner-only ("one-participant") plans file Form 5500-EZ, which is not in these files,
and SEP and SIMPLE IRAs do not file at all, so this describes staffed practices that
sponsor a 401(k), profit-sharing or pension plan.

    python3 dentist-retirement-plans/filings.py
"""

import csv
import hashlib
import io
import json
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
OUT = HERE / "output" / "filings.json"
BASE = "https://askebsa.dol.gov/FOIA%20Files/2025/Latest/"
DENTAL = "621210"
PEERS = {"621111": "physicians", "541110": "lawyers", "541940": "veterinarians"}
SIZES = [(0, 2), (3, 5), (6, 10), (11, 25), (26, 99), (100, 10**9)]


def sha256(name):
    """Fingerprint of a cached DOL zip. The agency replaces its "Latest" files."""
    with (CACHE / f"{name}.zip").open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def rows(name, columns):
    """Yield the named columns from the CSV inside a cached DOL zip."""
    path = CACHE / f"{name}.zip"
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        urllib.request.urlretrieve(BASE + path.name, path)
    with zipfile.ZipFile(path) as z:
        member = next(n for n in z.namelist() if n.endswith(".csv"))
        with z.open(member) as raw:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="latin-1", newline=""))
            header = next(reader)
            index = [header.index(c) for c in columns]
            width = len(header)
            for row in reader:
                if len(row) == width:
                    yield [row[i].strip() for i in index]


def codes(text):
    return {text[i : i + 2] for i in range(0, len(text), 2)}


def number(text):
    return float(text) if text else 0.0


def percentiles(values):
    v = sorted(values)
    return {f"p{p}": round(v[int(len(v) * p / 100)]) for p in (25, 50, 75)}


def share(items, test):
    return round(sum(1 for x in items if test(x)) / len(items), 4)


def describe(plans):
    """Plan-design shares for a list of 401(k) plans."""
    answered = [p for p in plans if p["safe"] or p["adp"] or p["na"]]
    return {
        "plans": len(plans),
        "safe_harbor": share(plans, lambda p: p["safe"]),
        "safe_harbor_of_answered": share(answered, lambda p: p["safe"]),
        "weighted": share(plans, lambda p: "2A" in p["codes"]),
        "auto_enroll": share(plans, lambda p: "2S" in p["codes"]),
    }


def main():
    csv.field_size_limit(10**8)
    cols = [
        "SF_PLAN_YEAR_BEGIN_DATE",
        "SF_FINAL_FILING_IND",
        "SF_SHORT_PLAN_YR_IND",
        "SF_BUSINESS_CODE",
        "SF_TYPE_PENSION_BNFT_CODE",
        "SF_SPONS_EIN",
        "SF_TOT_ACT_PARTCP_EOY_CNT",
        "SF_401K_DESIGN_BASED_SAFE_IND",
        "SF_401K_PRIOR_YEAR_ADP_IND",
        "SF_401K_CURRENT_YEAR_ADP_IND",
        "SF_401K_NA_IND",
        "SF_EMPLR_CONTRIB_INCOME_AMT",
        "SF_PARTICIP_CONTRIB_INCOME_AMT",
        "SF_NET_ASSETS_EOY_AMT",
        "SF_COVERED_PBGC_INSURANCE_IND",
    ]
    dental, others = [], []
    peers = {k: [] for k in PEERS}
    total = 0
    for r in rows("F_5500_SF_2025_Latest", cols):
        total += 1
        if r[0] != "2025-01-01" or r[1] == "1" or r[2] == "1":
            continue
        features = codes(r[4])
        plan = {
            "codes": features,
            "ein": r[5],
            "active": number(r[6]),
            "safe": r[7] == "1",
            "adp": r[8] == "1" or r[9] == "1",
            "na": r[10] == "1",
            "employer": number(r[11]),
            "deferrals": number(r[12]),
            "assets": number(r[13]),
            "pbgc": r[14],
        }
        if r[3] == DENTAL:
            dental.append(plan)
        elif "2J" in features:
            others.append(plan)
            if r[3] in peers:
                peers[r[3]].append(plan)

    k = [p for p in dental if "2J" in p["codes"]]
    pension = [p for p in dental if any(c[0] == "1" for c in p["codes"])]
    cash = [p for p in pension if "1C" in p["codes"]]
    active_cash = [p for p in cash if "1I" not in p["codes"]]
    pension_sponsors = {p["ein"] for p in pension}
    k_sponsors = {p["ein"] for p in k}

    by_size = []
    for lo, hi in SIZES:
        band = [p for p in k if lo <= p["active"] <= hi]
        row = describe(band)
        row["active"] = f"{lo}-{hi}" if hi < 10**9 else f"{lo}+"
        row["also_pension"] = share(band, lambda p: p["ein"] in pension_sponsors)
        by_size.append(row)

    small = lambda plans: [p for p in plans if 3 <= p["active"] <= 25]  # noqa: E731
    large = {"filings": 0, "k401": 0, "weighted": 0}
    for r in rows(
        "F_5500_2025_Latest",
        [
            "FORM_PLAN_YEAR_BEGIN_DATE",
            "FINAL_FILING_IND",
            "SHORT_PLAN_YR_IND",
            "BUSINESS_CODE",
            "TYPE_PENSION_BNFT_CODE",
        ],
    ):
        if r[0] == "2025-01-01" and r[1] != "1" and r[2] != "1" and r[3] == DENTAL:
            features = codes(r[4])
            if features:
                large["filings"] += 1
                large["k401"] += "2J" in features
                large["weighted"] += "2J" in features and "2A" in features

    result = {
        "source": "DOL Form 5500-SF and Form 5500, plan year 2025, Latest files posted 2026-12-01",
        "sha256": {
            f"{n}.zip": sha256(n) for n in ("F_5500_SF_2025_Latest", "F_5500_2025_Latest")
        },
        "short_form_filings_all": total,
        "dental_plans": len(dental),
        "dental_401k": describe(k),
        "dental_401k_sponsors": len(k_sponsors),
        "dental_401k_dollars": {
            key: percentiles([p[key] for p in k])
            for key in ("active", "employer", "deferrals", "assets")
        },
        "dental_401k_by_size": by_size,
        "dental_401k_3_to_25": describe(small(k)),
        "other_401k_3_to_25": describe(small(others)),
        "peers_401k_3_to_25": {
            PEERS[c]: describe(small(v)) for c, v in peers.items()
        },
        "dental_pension": {
            "plans": len(pension),
            "cash_balance": len(cash),
            "cash_balance_not_frozen": len(active_cash),
            "sponsors_with_both": len(pension_sponsors & k_sponsors),
            "share_of_401k_sponsors": round(
                len(pension_sponsors & k_sponsors) / len(k_sponsors), 4
            ),
            "cash_balance_active": percentiles([p["active"] for p in active_cash]),
            "cash_balance_employer": percentiles(
                [p["employer"] for p in active_cash]
            ),
            "cash_balance_zero_contribution": share(
                active_cash, lambda p: p["employer"] == 0
            ),
        },
        "dental_long_form": large,
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
