"""Files for the guide: its tables, and the small model its calculator loads.

Usage:  python3 export_site_json.py   (after analyze.py)
Writes: output/site.json   -> web/src/data/momentum-sleeve.json on the site
        output/model.json  -> web/src/data/momentum-sleeve-model.json
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.loads((HERE / "output" / "results.json").read_text())
STYLES = ["SMB", "HML", "RMW", "CMA", "WML"]
SHOWN = ["zero", "since_2002", "quarter", "half", "full"]

funds = {
    t: {
        "fee": f["fee"],
        "load": f["loadings"]["load"],
        "mom_lo": f["loadings"]["lo"]["WML"],
        "mom_hi": f["loadings"]["hi"]["WML"],
        "r2": f["loadings"]["r2"],
        "vs_index": f["vs_index"]["load"],
        "surprise": f["surprise"],
    }
    for t, f in R["funds"].items()
}
swaps = {
    k: {
        "load": v["load"],
        "mom_lo": v["lo"]["WML"],
        "mom_hi": v["hi"]["WML"],
        "gain10": v["gain10"],
        "gain10_no_surprise": v["gain10_no_surprise"],
        "parts10": {c: round(x / 10, 4) for c, x in v["style_parts_half"].items()},
        "fee_change": v["fee_change"],
        "surprise_change": v["surprise_change"],
        "break_even": v["break_even"],
        "te": v["te"],
    }
    for k, v in R["swaps"].items()
}
rule = {
    k: {
        "suggested": v["suggested"],
        "ceiling": v["ceiling"],
        "te_now": v["te_now"],
        "te_swap": v["te_swap"],
        "corr_swap_tilt": v["corr_swap_tilt"],
        "break_even_share": v["break_even_share"],
        "te_at": v["beliefs"]["half"]["te_at"],
        "beliefs": {
            b: {
                x: v["beliefs"][b][x]
                for x in ("mu_now", "gain10", "best", "ratio_now", "ratio_best", "ratio_at")
            }
            for b in SHOWN
        },
    }
    for k, v in R["rule"].items()
}
site = {
    "meta": R["meta"],
    "premiums": R["premiums"],
    "funds": funds,
    "swaps": swaps,
    "rule": rule,
    "variants": R["variants"],
    "free_split": R["free_split"],
    "bootstrap": R["bootstrap"],
    "history": R["history"],
    "correlations": R["correlations"],
    "single_fund": R["single_fund"],
    "matched": R["matched"],
    "sharpe": R["sharpe"],
}
model = {
    "premiums": {r: {"long_run": R["premiums"][r]["long_run"]} for r in ("us", "x")},
    "index_fees": {"us": R["index_fees"]["VTI"], "x": R["index_fees"]["VXUS"]},
    "funds": {
        t: {
            "fee": f["fee"],
            "load": f["load"],
            "vs_index": f["vs_index"],
            "surprise": f["surprise"]["shrunk"],
        }
        for t, f in funds.items()
    },
    "cov": {"funds": R["model"]["funds"], "m": R["model"]["cov"]},
}
for name, obj in (("site", site), ("model", model)):
    (HERE / "output" / f"{name}.json").write_text(json.dumps(obj, indent=1) + "\n")
    print(f"Saved output/{name}.json")
