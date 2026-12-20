"""Best open-weight vs best closed model on Epoch's Capabilities Index (ECI).

Reads data/epoch_benchmarked_models.csv (Epoch AI, CC BY 4.0, downloaded
2026-12-20 from https://epoch.ai/data/charts/open-closed-eci-gap/benchmarked_models.csv)
and writes output/open_closed_frontier.json: for each month, the highest ECI
reached so far by an open-weight model and by a closed model (API or hosted
access). Rows with no accessibility label (12 of 643) and unreleased models
are excluded. Stdlib only.
"""

import csv
import json
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
OPEN = {
    "Open weights (unrestricted)",
    "Open weights (restricted use)",
    "Open weights (non-commercial)",
}
CLOSED = {"API access", "Hosted access (no API)"}


def load():
    rows = []
    with open(HERE / "data" / "epoch_benchmarked_models.csv", newline="") as f:
        for r in csv.DictReader(f):
            if not r["ECI"] or not r["Version release date"]:
                continue
            acc = r["Model accessibility"]
            kind = "open" if acc in OPEN else "closed" if acc in CLOSED else None
            if kind is None:
                continue
            rows.append(
                {
                    "date": date.fromisoformat(r["Version release date"]),
                    "kind": kind,
                    "eci": float(r["ECI"]),
                    "name": r["Display name"] or r["Model"],
                    "org": r["Organization"],
                }
            )
    return sorted(rows, key=lambda r: r["date"])


def frontier(rows, kind):
    best, out = None, []
    for r in rows:
        if r["kind"] != kind:
            continue
        if best is None or r["eci"] > best["eci"]:
            best = r
            out.append(r)
    return out


def lag_months(open_pts, closed_pts):
    """Months between the latest open record and the first closed model at or above it."""
    top = open_pts[-1]
    for c in closed_pts:
        if c["eci"] >= top["eci"]:
            return top, c, (top["date"] - c["date"]).days / 30.44
    return top, None, None


def main():
    rows = load()
    op, cl = frontier(rows, "open"), frontier(rows, "closed")
    top, match, lag = lag_months(op, cl)
    start = date(2023, 1, 1)
    months = []
    d = start
    end = max(r["date"] for r in rows)
    while d <= end:
        o = max((p["eci"] for p in op if p["date"] <= d), default=None)
        c = max((p["eci"] for p in cl if p["date"] <= d), default=None)
        months.append({"month": d.isoformat()[:7], "open": o and round(o, 1), "closed": c and round(c, 1)})
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    # final point at the last release date so the latest records show
    o = max(p["eci"] for p in op)
    c = max(p["eci"] for p in cl)
    months.append({"month": end.isoformat(), "open": round(o, 1), "closed": round(c, 1)})
    out = {
        "source": "Epoch AI, Epoch Capabilities Index, benchmarked_models.csv (CC BY 4.0), downloaded 2026-12-20",
        "latest_release_in_data": end.isoformat(),
        "n_models": len(rows),
        "open_record": {"name": top["name"], "org": top["org"], "date": top["date"].isoformat(), "eci": round(top["eci"], 1)},
        "first_closed_at_or_above": match and {"name": match["name"], "org": match["org"], "date": match["date"].isoformat(), "eci": round(match["eci"], 1)},
        "lag_months_at_latest_open_record": lag and round(lag, 1),
        "series": months,
        "open_records": [{"date": p["date"].isoformat(), "name": p["name"], "eci": round(p["eci"], 1)} for p in op],
        "closed_records": [{"date": p["date"].isoformat(), "name": p["name"], "eci": round(p["eci"], 1)} for p in cl],
    }
    (HERE / "output" / "open_closed_frontier.json").write_text(json.dumps(out, indent=1) + "\n")
    # Compact copy for the Summitward chart (web/src/data/ai-open-closed-frontier.json).
    site = []
    for m in months:
        if m["open"] is None or m["closed"] is None:
            continue
        y, mo = int(m["month"][:4]), int(m["month"][5:7])
        day = int(m["month"][8:10]) if len(m["month"]) > 7 else 1
        site.append({"t": round(y + (mo - 1) / 12 + (day - 1) / 365, 3), "label": m["month"], "open": m["open"], "closed": m["closed"]})
    (HERE / "output" / "site_open_closed.json").write_text(json.dumps(site) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("series",)}, indent=1))


if __name__ == "__main__":
    main()
