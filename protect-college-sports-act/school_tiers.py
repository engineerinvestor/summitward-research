"""Sort Division I schools into the Protect College Sports Act's revenue tiers.

Section 125 of S. 4668 requires schools with at least $80 million in annual
athletics revenue to keep their 2024-25 totals of scholarships and roster
spots in non-revenue sports for nine years. Schools at $50 million up to $80
million must do so for four years. Schools below $50 million have no such
floor. Revenue is the figure each school reports under section 485(g) of the
Higher Education Act, which the Department of Education publishes as EADA data.

Usage:  python3 school_tiers.py path/to/instLevel.xlsx path/to/schools.xlsx
Both files are in
https://ope.ed.gov/athletics/api/dataFiles/file?fileName=EADA_2024-2025.zip
schools.xlsx has one row per school and sport. It gives the share of roster
spots outside football and men's basketball at schools in each tier.

Standard library only. Writes output/schools.csv, output/summary.json and
output/pcsa-schools.json (the file the web tool reads).
"""

from __future__ import annotations

import csv
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
OUT = HERE / "output"

FBS = "NCAA Division I-FBS"
FCS = "NCAA Division I-FCS"
NO_FOOTBALL = "NCAA Division I without football"
# Division I schools the 2024-25 file codes some other way.
RELABELED = {
    "133951": FBS,  # Florida International, "Independent"
    "218539": FCS,  # Presbyterian, "Other: NCAA Division I-FCS with exception of Football"
    "151306": NO_FOOTBALL,  # Southern Indiana, "Division II"; Ohio Valley since 2022
}

NINE_YEARS = 80_000_000
FOUR_YEARS = 50_000_000

# House settlement Benefits Pool Limit for 2026-27, plus the two allowances in
# section 114(a)(2).
CAP = 21_580_000
RETENTION = 22_500_000
OTHER_SPORTS = 5_000_000

# 2026-27 football members of the four conferences that reported more than
# $600 million on their fiscal 2025 tax returns, by federal school ID.
CONFERENCES = {
    "Big Ten": """145637 151351 153658 163286 170976 171100 174066 181464 147767
        204796 209551 214777 243780 186380 110662 123961 236948 240444""",
    "SEC": """100751 106397 100858 134130 139959 157085 159391 176017 176080
        178396 207500 218663 221759 228778 228723 221999""",
    "ACC": """164924 110635 217882 198419 134097 139755 157289 135726 199120
        199193 215293 228246 243744 196413 234076 233921 199847""",
    "Big 12": """104179 104151 223232 230038 132903 201885 126614 225511 153603
        155317 155399 207388 228875 229115 230764 238032""",
}

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def read_xlsx(path: Path) -> list[dict[str, str]]:
    """First worksheet as a list of dicts, using only the standard library."""
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in sheet.iter(f"{{{NS['m']}}}row"):
        cells: dict[str, str] = {}
        for c in row.findall("m:c", NS):
            col = re.sub(r"\d", "", c.get("r", ""))
            v = c.find("m:v", NS)
            if c.get("t") == "inlineStr":
                cells[col] = "".join(t.text or "" for t in c.iter(f"{{{NS['m']}}}t"))
            elif v is not None and v.text is not None:
                cells[col] = shared[int(v.text)] if c.get("t") == "s" else v.text
        rows.append(cells)
    header = rows[0]
    return [{name: r.get(col, "") for col, name in header.items()} for r in rows[1:]]


def tier(revenue: int) -> str:
    if revenue >= NINE_YEARS:
        return "nine"
    return "four" if revenue >= FOUR_YEARS else "none"


def display_name(raw: str) -> str:
    name = re.sub(r"\s+", " ", raw.strip())
    name = re.sub(r"-(Main Campus|Seattle Campus)$", "", name)
    name = re.sub(r"-(Pittsburgh|Norman) Campus$", "", name)
    name = name.replace("Arizona State University Campus Immersion",
                        "Arizona State University")  # fmt: skip
    name = name.replace(
        "Louisiana State University and Agricultural & Mechanical College",
        "Louisiana State University",
    )
    return re.sub(r"^The (?=University|Ohio)", "", name)


def pct_by_tier(counts: dict[str, int]) -> dict[str, float]:
    total = sum(counts.values())
    return {t: round(100 * n / total, 1) for t, n in counts.items()}


def other_sport_spots(path: Path, tier_of: dict[str, str]) -> dict[str, int]:
    """Roster spots outside football and men's basketball, by revenue tier.

    An athlete on two teams counts twice, as in the source.
    """
    spots = {"nine": 0, "four": 0, "none": 0}
    for r in read_xlsx(path):
        t = tier_of.get(r["unitid"].split(".")[0])
        if t is None or r["Sports"] == "Football":
            continue
        women = int(float(r["SUM_PARTIC_WOMEN"] or 0))
        men = int(float(r["SUM_PARTIC_MEN"] or 0))
        spots[t] += women + (0 if r["Sports"] == "Basketball" else men)
    return spots


def main(path: Path, sports_path: Path) -> None:
    conf = {i: c for c, ids in CONFERENCES.items() for i in ids.split()}
    schools = []
    women = {"nine": 0, "four": 0, "none": 0}
    for r in read_xlsx(path):
        uid = r["unitid"].split(".")[0]
        division = RELABELED.get(uid, r["classification_name"])
        if division not in (FBS, FCS, NO_FOOTBALL):
            continue
        revenue = round(float(r["GRND_TOTAL_REVENUE"]))
        women[tier(revenue)] += int(float(r["UNDUP_CT_PARTIC_WOMEN"] or 0))
        schools.append(
            {
                "id": int(uid),
                "name": display_name(r["institution_name"]),
                "state": r["state_cd"],
                "class_2024_25": division,
                "revenue": revenue,
                "expense": round(float(r["GRND_TOTAL_EXPENSE"])),
                "athletes": int(float(r["UNDUP_CT_PARTIC_MEN"] or 0))
                + int(float(r["UNDUP_CT_PARTIC_WOMEN"] or 0)),
                "conference": conf.get(uid, ""),
                "tier": tier(revenue),
            }
        )
    schools.sort(key=lambda s: s["name"])
    found = {str(s["id"]) for s in schools}
    assert not set(conf) - found, f"conference IDs not in file: {set(conf) - found}"
    names = [(s["name"], s["state"]) for s in schools]
    assert len(names) == len(set(names)), "duplicate display names"

    ceiling = CAP + RETENTION + OTHER_SPORTS
    tiers = {
        t: [s for s in schools if s["tier"] == t] for t in ("nine", "four", "none")
    }
    athletes = sum(s["athletes"] for s in schools)
    summary = {
        "source": "EADA 2024-25 institution-level file, U.S. Department of Education",
        "schools": len(schools),
        "tiers": {t: len(v) for t, v in tiers.items()},
        "tier_share_pct": {
            t: round(100 * len(v) / len(schools), 1) for t, v in tiers.items()
        },
        "athletes": athletes,
        "athlete_share_pct": {
            t: round(100 * sum(s["athletes"] for s in v) / athletes, 1)
            for t, v in tiers.items()
        },
        "women_athlete_share_pct": pct_by_tier(women),
        "other_sport_roster_spot_share_pct": pct_by_tier(
            other_sport_spots(sports_path, {str(s["id"]): s["tier"] for s in schools})
        ),
        "nine_year_tier_by_class": {
            c: sum(s["class_2024_25"] == c for s in tiers["nine"])
            for c in (FBS, FCS, NO_FOOTBALL)
        },
        "power_conference_schools": sum(bool(s["conference"]) for s in schools),
        "power_conference_below_80m": sum(
            bool(s["conference"]) and s["tier"] != "nine" for s in schools
        ),
        "ceiling": ceiling,
        "ceiling_exceeds_whole_revenue": sum(s["revenue"] < ceiling for s in schools),
        "cap_exceeds_whole_revenue": sum(s["revenue"] < CAP for s in schools),
        "revenue_equals_expense": sum(s["revenue"] == s["expense"] for s in schools),
        "ceiling_pct_of_revenue": {
            s["name"]: round(100 * ceiling / s["revenue"], 1)
            for s in schools
            if s["id"] in (228778, 204796, 236939)
        },
    }

    OUT.mkdir(exist_ok=True)
    with (OUT / "schools.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(schools[0]))
        w.writeheader()
        w.writerows(schools)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    rows = [
        [s["id"], s["name"], s["state"], s["revenue"], s["conference"]] for s in schools
    ]
    body = ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in rows)
    (OUT / "pcsa-schools.json").write_text(f"[\n{body}\n]\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
