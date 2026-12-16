"""Write the slim results file the Summitward guide's explorer reads.

Reads output/results.json (written by analyze.py) and writes
output/eifm-site.json: US results only, in percent a year. JKP-derived
figures (the ex-US tests and the JKP USA correlations) are left out, because
JKP data is licensed CC BY-NC 4.0 and the guide runs on a commercial site.

The guide copies output/eifm-site.json to web/src/data/eifm-results.json.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = json.loads((HERE / "output" / "results.json").read_text())

MODEL_ORDER = ["CAPM", "FF3", "FF5", "FF6", "q5", "q4"]


def pct(x: float) -> float:
    return round(100 * x, 4)


def window(w: dict) -> dict:
    rows = [
        {
            "model": "Raw",
            "est": pct(w["raw"]["mean_ann"]),
            "se": pct(w["raw"]["se_ann"]),
        }
    ]
    for m in MODEL_ORDER:
        if m in w["models"]:
            r = w["models"][m]
            rows.append(
                {"model": m, "est": pct(r["alpha_ann"]), "se": pct(r["alpha_se_ann"])}
            )
    return {
        "start": w["raw"]["start"],
        "end": w["raw"]["end"],
        "n": w["raw"]["n"],
        "rows": rows,
    }


out = []
for c in src["candidates"]:
    rec = {
        "key": c["key"],
        "label": c["label"],
        "pillar": c["pillar"],
        "paper": c["paper"],
        "mechanism": c["mechanism"],
        "verdict": c["verdict"],
    }
    if c["status"] == "tested":
        rec["windows"] = {k: window(v) for k, v in c["windows"].items() if "raw" in v}
        legs = c.get("legs") or {}
        if "long_minus_rf_FF6" in legs:
            rec["legs"] = {
                "long": {
                    "est": pct(legs["long_minus_rf_FF6"]["alpha_ann"]),
                    "se": pct(legs["long_minus_rf_FF6"]["alpha_se_ann"]),
                },
                "short": {
                    "est": pct(legs["rf_minus_short_FF6"]["alpha_ann"]),
                    "se": pct(legs["rf_minus_short_FF6"]["alpha_se_ann"]),
                },
            }
    out.append(rec)

site = {
    "note": (
        "Summitward calculation, engineer-investor-factor-model in summitward-research. "
        "US value-weighted long-short returns, percent a year; se is the Newey-West "
        "(6 lag) standard error. Not a forecast."
    ),
    "candidates": out,
}
(HERE / "output" / "eifm-site.json").write_text(json.dumps(site, indent=1) + "\n")
print("Saved output/eifm-site.json")
