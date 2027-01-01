#!/usr/bin/env python3
"""Who would pay a flat 1% annual levy on US retirement accounts?

Reads the Federal Reserve's 2025 Survey of Consumer Finances (SCF) summary
extract and replicate weights, and the Q3 2026 Distributional Financial
Accounts (DFA). Writes output/results.json.

The levy base is RETQLIQ: IRAs, Keoghs, 401(k)-type plans at current and past
jobs, and other account-type pensions. Traditional pensions are not in it.

Standard errors combine the variance across the 999 replicate weights (first
implicate) with 6/5 of the variance across the five implicates, the method in
the Fed's Standard_Error_Documentation.pdf.

Usage: python3 analyze.py [--out PATH]
"""

import argparse
import io
import json
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
SCF = "https://www.federalreserve.gov/econres/files/scfp2025excel.zip"
REPS = "https://www.federalreserve.gov/econres/files/scf2025rw1s.zip"
DFA = "https://www.federalreserve.gov/releases/z1/dataviz/download/zips/dfa.zip"

RATE = 0.01
CUTS = (0.5, 0.9, 0.99, 0.999)
GROUPS = ("bottom50", "p50to90", "p90to99", "p99to999", "top01")
INCOME_GROUPS = (
    "q1",
    "q2",
    "q3",
    "q4",
    "p80to90",
    "p90to99",
    "p99to999",
    "top01",
)
EXEMPTIONS = (0, 250_000, 500_000, 1_000_000, 2_000_000, 5_000_000)
BALANCE_EDGES = (0, 100_000, 500_000, 1_000_000, 2_000_000, np.inf)
# Households with about the same net worth, to see how far their bills differ.
SAME_WEALTH = (750_000, 1_250_000)
BILL_QUANTILES = (0.1, 0.25, 0.5, 0.75, 0.9)


def fetch(url: str) -> zipfile.ZipFile:
    CACHE.mkdir(exist_ok=True)
    f = CACHE / url.rsplit("/", 1)[1]
    if not f.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        f.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    return zipfile.ZipFile(f)


def wquant(x: np.ndarray, w: np.ndarray, q) -> np.ndarray:
    o = np.argsort(x, kind="stable")
    c = np.cumsum(w[o])
    return x[o][np.searchsorted(c, np.asarray(q) * c[-1])]


def stats(nw, ret, age, inc, w) -> dict[str, float]:
    """Every statistic that gets a standard error."""
    cut = wquant(nw, w, CUTS)
    g = np.searchsorted(cut, nw, side="right")
    wr, wn = w * ret, w * nw
    tot_r, tot_n, tot_w = wr.sum(), wn.sum(), w.sum()
    out = {}
    for k, name in enumerate(GROUPS):
        m = g == k
        out[f"levyShare.{name}"] = wr[m].sum() / tot_r
        out[f"wealthShare.{name}"] = wn[m].sum() / tot_n
        out[f"levyPctNetWorth.{name}"] = 100 * RATE * wr[m].sum() / wn[m].sum()
    top10 = nw >= cut[1]
    out["top10LevyShare"] = wr[top10].sum() / tot_r
    out["rateRatio"] = out["levyPctNetWorth.p50to90"] / out["levyPctNetWorth.top01"]
    out["under65LevyShare"] = wr[age < 65].sum() / tot_r
    out["under55LevyShare"] = wr[age < 55].sum() / tot_r
    out["age65Top10LevyShare"] = wr[(age >= 65) & top10].sum() / tot_r
    out["age55Top10LevyShare"] = wr[(age >= 55) & top10].sum() / tot_r
    for k, name in enumerate(GROUPS):
        m = (g == k) & (age >= 65)
        out[f"age65.levyPctNetWorth.{name}"] = (
            100 * RATE * wr[m].sum() / max(wn[m].sum(), 1.0)
        )
    icut = wquant(inc, w, (0.2, 0.4, 0.6, 0.8, 0.9, 0.99, 0.999))
    ig = np.searchsorted(icut, inc, side="right")
    for k, name in enumerate(INCOME_GROUPS):
        m = ig == k
        out[f"levyPctIncome.{name}"] = 100 * RATE * wr[m].sum() / (w * inc)[m].sum()
    out["top20IncomeLevyShare"] = wr[ig >= 4].sum() / tot_r
    lo, hi = wquant(inc, w, (0.2, 0.8))
    out["middle60IncomeLevyShare"] = wr[(inc >= lo) & (inc < hi)].sum() / tot_r
    out["ownShare"] = w[ret > 0].sum() / tot_w
    out["revenueB"] = RATE * tot_r / 1e9
    for e in EXEMPTIONS[1:]:
        b = w * np.clip(ret - e, 0, None)
        out[f"exempt{e}.revenueB"] = RATE * b.sum() / 1e9
        out[f"exempt{e}.payersM"] = w[ret > e].sum() / 1e6
        out[f"exempt{e}.top10Share"] = b[top10].sum() / b.sum()
        out[f"exempt{e}.top01Share"] = b[g == 4].sum() / b.sum()
        for k, name in enumerate(GROUPS[1:], 1):
            m = g == k
            out[f"exempt{e}.levyPctNetWorth.{name}"] = (
                100 * RATE * b[m].sum() / wn[m].sum()
            )
    near = (nw >= SAME_WEALTH[0]) & (nw <= SAME_WEALTH[1])
    for q, bill in zip(BILL_QUANTILES, wquant(ret[near], w[near], BILL_QUANTILES)):
        out[f"sameWealth.billP{100 * q:.0f}"] = RATE * bill
    out["sameWealth.noAccount"] = w[near & (ret <= 0)].sum() / w[near].sum()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "output" / "results.json")
    args = ap.parse_args()

    z = fetch(SCF)
    d = pd.read_csv(z.open(z.namelist()[0]))
    d.columns = [c.upper() for c in d.columns]
    d["IMPL"] = d.Y1 - 10 * d.YY1
    cols = ["NETWORTH", "RETQLIQ", "AGE", "NORMINC"]

    def arrays(x):
        return [x[c].to_numpy(float) for c in cols]

    imps = [stats(*arrays(x), x.WGT.to_numpy(float) * 5) for _, x in d.groupby("IMPL")]
    keys = list(imps[0])
    vals = np.array([[i[k] for k in keys] for i in imps])
    est, v_imp = vals.mean(0), vals.var(0, ddof=1)

    z = fetch(REPS)
    rw = pd.read_stata(io.BytesIO(z.read(z.namelist()[0])))
    rw.columns = [c.upper() for c in rw.columns]
    rid = "YY1" if "YY1" in rw else "Y1"
    first = d[d.IMPL == 1].copy()
    probe = first["YY1" if rid == "YY1" else "Y1"]
    if not probe.isin(rw[rid]).all():
        # Some releases key the replicate file by household id under "Y1".
        rw[rid] = rw[rid] // (10 if rw[rid].max() > first.YY1.max() else 1)
        probe = first.YY1
    rw = rw.set_index(rid).loc[probe.to_numpy()]
    a = arrays(first)
    n_rep = sum(c.startswith("WT1B") for c in rw.columns)
    wt = rw[[f"WT1B{k}" for k in range(1, n_rep + 1)]].fillna(0).to_numpy(float)
    mm = rw[[f"MM{k}" for k in range(1, n_rep + 1)]].fillna(0).to_numpy(float)
    reps = np.array([[*stats(*a, wt[:, k] * mm[:, k]).values()] for k in range(n_rep)])
    se = np.sqrt(reps.var(0, ddof=1) + 1.2 * v_imp)

    # Point estimates that need no standard error, on all five implicates.
    nw, ret, age, inc = arrays(d)
    w = d.WGT.to_numpy(float)
    own = ret > 0
    cut = wquant(nw, w, CUTS)
    g = np.searchsorted(cut, nw, side="right")
    buckets = []
    for lo, hi in zip(BALANCE_EDGES, BALANCE_EDGES[1:]):
        m = (ret > lo) & (ret <= hi)
        buckets.append(
            {
                "over": lo,
                "upTo": None if np.isinf(hi) else hi,
                "shareOfOwners": w[m].sum() / w[own].sum(),
                "shareOfLevy": (w * ret)[m].sum() / (w * ret).sum(),
            }
        )
    ilo, ihi = wquant(inc, w, (0.2, 0.8))
    mid = (inc >= ilo) & (inc < ihi) & own

    near = (nw >= SAME_WEALTH[0]) & (nw <= SAME_WEALTH[1])

    f = fetch(DFA)
    name = next(n for n in f.namelist() if "networth-levels-detail" in n)
    q = pd.read_csv(f.open(name))
    q = q[q.Date == q.Date.iloc[-1]]
    db = q.set_index("Category")["DB pension entitlements"] / 1e6
    dc = q.set_index("Category")["DC pension entitlements"] / 1e6

    res = {
        "source": "Federal Reserve, 2025 Survey of Consumer Finances, public data",
        "households": int(len(d) / 5),
        "replicates": n_rep,
        "ratePct": 100 * RATE,
        "cutoffs": dict(zip(("p50", "p90", "p99", "p999"), map(float, cut))),
        "medianBalanceOwners": float(wquant(ret[own], w[own], 0.5)),
        "meanBalanceOwners": float(np.average(ret[own], weights=w[own])),
        "medianNetWorth": float(wquant(nw, w, 0.5)),
        "ownersM": w[own].sum() / 1e6,
        "medianLevyOwnersByGroup": {
            n: RATE * float(wquant(ret[own & (g == k)], w[own & (g == k)], 0.5))
            for k, n in enumerate(GROUPS)
        },
        "middle60": {
            "incomeFrom": float(ilo),
            "incomeTo": float(ihi),
            "medianBalanceOwners": float(wquant(ret[mid], w[mid], 0.5)),
        },
        "sampleTop01": int((g == 4).sum() / 5),
        "sameWealth": {
            "from": SAME_WEALTH[0],
            "to": SAME_WEALTH[1],
            "householdsM": w[near].sum() / 1e6,
            "sample": int(near.sum() / 5),
        },
        "balanceBuckets": buckets,
        "estimates": {
            k: {"value": float(e), "se": float(s)} for k, e, s in zip(keys, est, se)
        },
        "dfa": {
            "date": q.Date.iloc[0],
            "dbEntitlementsT": float(db.sum()),
            "dcEntitlementsT": float(dc.sum()),
            "dcShareTop01": float(dc["TopPt1"] / dc.sum()),
        },
    }
    res = json.loads(json.dumps(res), parse_float=lambda s: float(f"{float(s):.6g}"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
