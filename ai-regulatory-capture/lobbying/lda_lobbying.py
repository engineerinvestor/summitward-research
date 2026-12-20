"""Federal lobbying spending by six AI companies, from Lobbying Disclosure Act filings.

For each company and year, sums the EXPENSES line of the company's own (self-filed)
quarterly reports, keeping only the latest-posted report or amendment per quarter.
A self-filer's expenses cover all of its lobbying, including payments to outside
firms, so outside firms' INCOME from the same client is not added (that would double
count). Where a company filed no in-house report in a year, outside-firm income is
reported separately and flagged.

All issues are included; AI is one of many. Data: the LDA API (https://lda.gov/api/,
which replaced lda.senate.gov). Stdlib only.

    python3 -I lda_lobbying.py            # writes output/lda_lobbying.json
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

API = "https://lda.gov/api/v1/filings/"
YEARS = (2024, 2025, 2026)
# (label, client_name search, substrings that identify the company's own registrant)
COMPANIES = [
    ("Meta", "Meta Platforms", ("META PLATFORMS",)),
    ("Google", "Google", ("GOOGLE CLIENT SERVICES", "GOOGLE LLC")),
    ("Microsoft", "Microsoft", ("MICROSOFT CORP",)),
    ("Nvidia", "Nvidia", ("NVIDIA",)),
    ("Anthropic", "Anthropic", ("ANTHROPIC",)),
    ("OpenAI", "OpenAI", ("OPENAI",)),
]
QUARTER = {"1": 1, "2": 2, "3": 3, "4": 4}
OUT = Path(__file__).resolve().parent / "output"


def fetch_all(client: str, year: int) -> list[dict]:
    rows, url = [], API + "?" + urllib.parse.urlencode(
        {"client_name": client, "filing_year": year, "page_size": 25}
    )
    while url:
        req = urllib.request.Request(url, headers={"User-Agent": "research-script"})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = json.load(r)
                break
            except Exception:  # rate limit or timeout: back off and retry
                time.sleep(10 * (attempt + 1))
        else:
            raise RuntimeError(f"failed: {url}")
        rows += data["results"]
        url = data["next"]
        time.sleep(4)
    return rows


def quarter_of(filing_type: str) -> int | None:
    ft = filing_type.upper()
    if ft.startswith("Q") and ft[1:2] in QUARTER:
        return QUARTER[ft[1]]
    if ft[:1] in QUARTER:
        return QUARTER[ft[0]]
    return None  # registrations, mid-year (LD-203) and other non-quarterly types


def summarize(rows: list[dict], own: tuple[str, ...]) -> dict:
    latest: dict[tuple[str, int], dict] = {}
    for f in rows:
        q = quarter_of(f["filing_type"])
        if q is None:
            continue
        key = (f["registrant"]["name"].upper() + "|" + f["client"]["name"].upper(), q)
        if key not in latest or f["dt_posted"] > latest[key]["dt_posted"]:
            latest[key] = f
    in_house = defaultdict(float)
    outside = defaultdict(float)
    for (who, q), f in latest.items():
        reg = f["registrant"]["name"].upper()
        is_own = f["client"].get("client_self_select") and any(s in reg for s in own)
        if is_own:
            in_house[q] += float(f["expenses"] or 0)
        elif not f["client"].get("client_self_select"):
            outside[q] += float(f["income"] or 0)
    return {
        "in_house_expenses": round(sum(in_house.values())),
        "in_house_quarters": sorted(in_house),
        "outside_firm_income": round(sum(outside.values())),
    }


def main() -> None:
    OUT.mkdir(exist_ok=True)
    result = {}
    for label, client, own in COMPANIES:
        result[label] = {}
        for year in YEARS:
            s = summarize(fetch_all(client, year), own)
            result[label][str(year)] = s
            print(label, year, s)
    meta = {
        "source": API,
        "retrieved": time.strftime("%Y-%m-%d"),
        "method": __doc__.strip().splitlines()[2:6],
    }
    (OUT / "lda_lobbying.json").write_text(
        json.dumps({"meta": meta, "companies": result}, indent=1)
    )


if __name__ == "__main__":
    main()
