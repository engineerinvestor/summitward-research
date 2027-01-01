"""How much momentum to add to an all-Avantis or all-Dimensional stock portfolio.

Design and decision rules are fixed in PREREGISTRATION.md, committed first.
Everything here is measured relative to a broad index: US funds against VTI on
the US six factors, international funds against VXUS on the Developed ex US six
factors. Returns are monthly decimals inside the script and percent a year in
the output.

Usage:  python3 analyze.py            (Yahoo prices are cached in .cache/)
Writes: output/results.json, output/output.txt
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
FRENCH = HERE.parent / "engineer-investor-factor-model" / "data"
PUBLISHED = (
    HERE.parent / "engineer-investor-factor-model" / "output" / "momentum_sleeve.json"
)
CACHE = HERE / ".cache"
OUT = HERE / "output"
CACHE.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)

END = "2026-10"
MAIN = "2019-10"
DRAWS = 10_000
BLOCK = 12
SEED = 20261231
LAGS = 6

STYLE = ["SMB", "HML", "RMW", "CMA"]
SIX = ["Mkt-RF", *STYLE, "WML"]

US_MOM = ["VFMO", "MTUM", "QMOM"]
X_MOM = ["IMTM", "IMOM"]
SPONSORS = {
    "avantis": {"us": ("AVUS", "AVUV"), "x": ("AVDE", "AVDV")},
    "dimensional": {"us": ("DFQTX", "DFSVX"), "x": ("DFIEX", "DISVX")},
}
US = [*US_MOM, "AVUS", "AVUV", "DFQTX", "DFSVX"]
X = [*X_MOM, "AVDE", "AVDV", "DFIEX", "DISVX"]
FUNDS = [*US, *X]
TICKERS = [*FUNDS, "VTI", "VXUS", "VEA", "AVGE", "AVGV"]
REGION_W = {"us": 0.6, "x": 0.4}
CORE_W, SMALL_W = 0.7, 0.3
SOURCES = ("core", "small", "proportional")
CAP = 0.50  # no sleeve above half the portfolio is considered
GRID = np.round(np.arange(0, CAP + 1e-9, 0.001), 3)
BELIEFS = ["zero", "since_2002", "quarter", "half", "full"]
HEADLINE = ("VFMO", "IMTM")

FEES = {
    k: v["net_expense_ratio"]
    for k, v in json.loads((HERE / "data" / "fees.json").read_text())["funds"].items()
}


# ------------------------------------------------------------------ inputs
def french(name: str) -> pd.DataFrame:
    """First monthly block of a French CSV, in decimals, month-end index."""
    lines = (FRENCH / f"{name}.csv").read_text(encoding="latin-1").splitlines()
    for i, ln in enumerate(lines):
        if not ln.startswith(","):
            continue
        cols = [c.strip() for c in ln.split(",")[1:]]
        rows = []
        for row in lines[i + 1 :]:
            parts = [p.strip() for p in row.split(",")]
            if len(parts[0]) != 6 or not parts[0].isdigit():
                break
            rows.append(parts)
        idx = pd.to_datetime([r[0] for r in rows], format="%Y%m")
        f = pd.DataFrame(
            [[float(v) for v in r[1:]] for r in rows],
            index=idx + pd.offsets.MonthEnd(0),
            columns=cols,
        )
        return f.where(f > -99.0) / 100.0
    raise ValueError(name)


def six(five: str, mom: str) -> pd.DataFrame:
    return french(five).join(french(mom).iloc[:, 0].rename("WML"), how="inner")


def prices() -> pd.DataFrame:
    cached = CACHE / "yahoo_daily.csv"
    if cached.exists():
        return pd.read_csv(cached, index_col=0, parse_dates=True)
    frames = {}
    for t in TICKERS:
        url = (
            f"https://query1.finance.yahoo.com/v8/finance/chart/{t}"
            "?period1=0&period2=1798700000&interval=1d&events=div%2Csplit"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    d = json.load(r)["chart"]["result"][0]
                break
            except Exception:  # noqa: BLE001
                time.sleep(3 * (attempt + 1))
        else:
            raise RuntimeError(f"Yahoo failed for {t}")
        idx = pd.to_datetime(d["timestamp"], unit="s").normalize()
        s = pd.Series(d["indicators"]["adjclose"][0]["adjclose"], index=idx, name=t)
        frames[t] = s[~s.index.duplicated(keep="last")].dropna()
        time.sleep(0.4)
    px = pd.DataFrame(frames).sort_index()
    px.to_csv(cached)
    return px


def ols(y: pd.Series, F: pd.DataFrame, lags: int = LAGS) -> dict:
    d = pd.concat([y.rename("y"), F], axis=1).dropna()
    yv = d["y"].to_numpy()
    Xv = np.column_stack([np.ones(len(d)), d[F.columns].to_numpy()])
    n, k = Xv.shape
    inv = np.linalg.inv(Xv.T @ Xv)
    b = inv @ Xv.T @ yv
    e = yv - Xv @ b
    u = Xv * e[:, None]
    S = u.T @ u
    for L in range(1, lags + 1):
        G = u[L:].T @ u[:-L]
        S += (1 - L / (lags + 1)) * (G + G.T)
    se = np.sqrt(np.diag(inv @ S @ inv * n / (n - k)))
    names = ["alpha", *F.columns]
    return {
        "start": f"{d.index[0]:%Y-%m}",
        "end": f"{d.index[-1]:%Y-%m}",
        "n": n,
        "r2": float(1 - e @ e / np.sum((yv - yv.mean()) ** 2)),
        "b": dict(zip(names, map(float, b), strict=True)),
        "se": dict(zip(names, map(float, se), strict=True)),
    }


def tidy(r: dict) -> dict:
    """Loadings with 95% intervals, alpha in percent a year."""
    return {
        "start": r["start"],
        "end": r["end"],
        "n": r["n"],
        "r2": round(r["r2"], 4),
        "alpha": round(1200 * r["b"]["alpha"], 3),
        "alpha_se": round(1200 * r["se"]["alpha"], 3),
        "load": {c: round(r["b"][c], 4) for c in SIX},
        "lo": {c: round(r["b"][c] - 1.96 * r["se"][c], 4) for c in SIX},
        "hi": {c: round(r["b"][c] + 1.96 * r["se"][c], 4) for c in SIX},
    }


us = six("F-F_Research_Data_5_Factors_2x3", "F-F_Momentum_Factor").loc[:END]
xus = six("Developed_ex_US_5_Factors", "Developed_ex_US_Mom_Factor").loc[:END]
dev = six("Developed_5_Factors", "Developed_Mom_Factor").loc[:END]
rets = prices().resample("ME").last().pct_change(fill_method=None).loc[:END]
# The launch month is partial; drop each fund's first return only if the fund
# launched inside that month (pct_change already leaves the launch month empty).
REGION = {**dict.fromkeys(US, "us"), **dict.fromkeys(X, "x")}
FACTORS = {"us": us, "x": xus}
INDEX = {"us": "VTI", "x": "VXUS"}
RES: dict = {"meta": {"main_window": [MAIN, END], "draws": DRAWS, "seed": SEED}}


def say(*a) -> None:
    print(*a)


# --------------------------------------------------------- validation gate
def gate() -> None:
    pub = json.loads(PUBLISHED.read_text())["funds"]
    say("Validation: published loadings reproduced (largest absolute gap)")
    for t, reg in {"AVUV": "us", "AVDV": "x", "MTUM": "us", "IMTM": "x"}.items():
        p = pub[t]
        f = FACTORS[reg]
        y = (rets[t] - f["RF"]).loc[p["start"] : p["end"]].dropna()
        r = ols(y, f[SIX].loc[y.index])
        gap = max(abs(r["b"][c] - p["loadings"][c]) for c in SIX)
        say(f"  {t}: {gap:.4f}  ({r['start']} to {r['end']}, n={r['n']})")
        if gap > 0.002 or r["n"] != p["n"]:
            sys.exit(f"gate failed for {t}")


# ------------------------------------------------------------- premiums
def premiums() -> dict:
    out = {}
    for reg, f, start in (
        ("us", us, "1963-07"),
        ("x", xus, "1990-11"),
        ("dev", dev, "1990-11"),
    ):
        lr = 12 * f[SIX].loc[start:].mean()
        out[reg] = {
            "start": start,
            "long_run": lr,
            "mom_since_2002": float(12 * f["WML"].loc["2002-07":].mean()),
        }
    return out


PREM = premiums()


def mom_premium(reg: str, belief: str) -> float:
    full = PREM[reg]["long_run"]["WML"]
    return {
        "zero": 0.0,
        "since_2002": PREM[reg]["mom_since_2002"],
        "quarter": 0.25 * full,
        "half": 0.5 * full,
        "full": full,
    }[belief]


# ------------------------------------------- fund loadings and surprises
def active(t: str, index: dict[str, str] = INDEX) -> pd.Series:
    return (rets[t] - rets[index[REGION[t]]]).dropna()


def main_fit(index: dict[str, str] = INDEX) -> dict[str, dict]:
    return {
        t: ols(active(t, index).loc[MAIN:], FACTORS[REGION[t]][SIX].loc[MAIN:])
        for t in FUNDS
    }


def surprise(index: dict[str, str] = INDEX) -> dict[str, dict]:
    """Own-history alpha against the index, fee gap added back, then shrunk."""
    out = {}
    for t in FUNDS:
        y = active(t, index)
        r = ols(y, FACTORS[REGION[t]][SIX].loc[y.index[0] :])
        a = 100 * 12 * r["b"]["alpha"] + fee_gap(t)
        se = 100 * 12 * r["se"]["alpha"]
        k = 1 / (1 + se**2)
        out[t] = {
            "start": r["start"],
            "n": r["n"],
            "raw": a,
            "se": se,
            "shrunk": k * a,
            "post_sd": float(np.sqrt(1 - k)),
        }
    return out


def fee_gap(t: str) -> float:
    return FEES[t] - FEES[INDEX[REGION[t]]]


# ----------------------------------------------------- weights as vectors
IX = {t: i for i, t in enumerate(FUNDS)}


def vec(w: dict[str, float]) -> np.ndarray:
    v = np.zeros(len(FUNDS))
    for t, x in w.items():
        v[IX[t]] += x
    return v


def base_mix(sponsor: str) -> np.ndarray:
    w = {}
    for reg, (core, small) in SPONSORS[sponsor].items():
        w[core] = REGION_W[reg] * CORE_W
        w[small] = REGION_W[reg] * SMALL_W
    return vec(w)


def swap(
    sponsor: str, pair: tuple[str, str], source: str, only: str | None = None
) -> np.ndarray:
    """Weights of the sleeve minus the funds sold, per unit of sleeve."""
    w: dict[str, float] = {}
    for reg, mom in (("us", pair[0]), ("x", pair[1])):
        share = REGION_W[reg] if only is None else float(reg == only)
        if not share:
            continue
        core, small = SPONSORS[sponsor][reg]
        mix = {
            "core": (1.0, 0.0),
            "small": (0.0, 1.0),
            "proportional": (CORE_W, SMALL_W),
        }[source]
        w[mom] = w.get(mom, 0) + share
        w[core] = w.get(core, 0) - share * mix[0]
        w[small] = w.get(small, 0) - share * mix[1]
    return vec(w)


def room(a: np.ndarray, d: np.ndarray) -> float:
    """Largest sleeve the mix can pay for before a fund it sells runs out."""
    sold = d < 0
    return round(float((a[sold] / -d[sold]).min()), 9)


# --------------------------------------------------- the model's moments
def load_matrix(fit: dict[str, dict]) -> np.ndarray:
    """Funds x 12 factors (US six, then ex-US six)."""
    B = np.zeros((len(FUNDS), 12))
    for t in FUNDS:
        at = 0 if REGION[t] == "us" else 6
        B[IX[t], at : at + 6] = [fit[t]["b"][c] for c in SIX]
    return B


JOINT = us[SIX].add_prefix("us_").join(xus[SIX].add_prefix("x_"), how="inner")
JOINT = JOINT.loc["1990-11":]


def residual_cov(index: dict[str, str] = INDEX) -> np.ndarray:
    E = []
    for t in FUNDS:
        y = active(t, index).loc[MAIN:]
        F = FACTORS[REGION[t]][SIX].loc[y.index]
        Z = np.column_stack([np.ones(len(y)), F.to_numpy()])
        E.append(y.to_numpy() - Z @ np.linalg.lstsq(Z, y.to_numpy(), rcond=None)[0])
    e = np.array(E)
    return e @ e.T / (e.shape[1] - 7)


def fund_mu(
    B: np.ndarray,
    belief: str,
    surprises: np.ndarray,
    market: bool = False,
    style_scale: float = 0.5,
) -> np.ndarray:
    """Expected return over the index, percent a year, for every fund."""
    lam = np.zeros(12)
    for reg, at in (("us", 0), ("x", 6)):
        lr = PREM[reg]["long_run"]
        lam[at] = lr["Mkt-RF"] if market else 0.0
        lam[at + 1 : at + 5] = style_scale * lr[STYLE].to_numpy()
        lam[at + 5] = mom_premium(reg, belief)
    fees = np.array([fee_gap(t) for t in FUNDS])
    return 100 * B @ lam - fees + surprises


def ratio_curve(muA, muD, vA, cAD, vD, grid=GRID):
    """Expected return per point of tracking error at each sleeve size."""
    return (muA + grid * muD) / np.sqrt(vA + 2 * grid * cAD + grid**2 * vD)


def best(muA, muD, vA, cAD, vD, cap: float) -> tuple[float, float]:
    g = GRID[GRID <= min(cap, CAP) + 1e-9]
    r = ratio_curve(muA, muD, vA, cAD, vD, g)
    i = int(np.argmax(r))
    return float(g[i]), float(r[i])


def down5(w: float) -> int:
    return int(np.floor(100 * w / 5 + 1e-9) * 5)


def solve(B, V, surprises, sponsor, pair, source, **kw) -> dict:
    """The rule's point estimates for one mix, pair and funding source.
    V is the covariance of index-relative returns, percent^2 a year."""
    a = base_mix(sponsor)
    d = swap(sponsor, pair, source, only=kw.pop("only", None))
    vA, cAD, vD = a @ V @ a, a @ V @ d, d @ V @ d
    cap = room(a, d)
    out = {
        "limit": min(cap, CAP),
        "te_now": float(np.sqrt(vA)),
        "te_swap": float(np.sqrt(vD)),
        "corr_swap_tilt": float(cAD / np.sqrt(vA * vD)),
        "beliefs": {},
    }
    for bel in BELIEFS:
        mu = fund_mu(B, bel, surprises, **kw)
        muA, muD = float(a @ mu), float(d @ mu)
        w, r = best(muA, muD, vA, cAD, vD, cap)
        out["beliefs"][bel] = {
            "mu_now": muA,
            "mu_swap": muD,
            "gain10": 0.1 * muD,
            "best": w,
            "ratio_now": float(muA / np.sqrt(vA)),
            "ratio_best": r,
            "ratio_at": {
                str(s): float(ratio_curve(muA, muD, vA, cAD, vD, np.array([s / 100]))[0])
                for s in (0, 5, 10, 15, 20, 25, 30, 40, 50)
                if s / 100 <= cap
            },
            "te_at": {
                str(s): float(
                    np.sqrt(vA + 2 * s / 100 * cAD + (s / 100) ** 2 * vD)
                )
                for s in (0, 5, 10, 15, 20, 25, 30, 40, 50)
                if s / 100 <= cap
            },
        }
        if (a + w * d).min() < -1e-9:
            raise ValueError((sponsor, pair, source, bel, w, "sells more than it holds"))
    b = out["beliefs"]
    worth = b["half"]["mu_swap"] > 0
    out["worth_it"] = bool(worth)
    out["suggested"] = down5(b["quarter"]["best"]) if worth else 0
    out["ceiling"] = down5(b["half"]["best"]) if worth else 0
    # break-even: one common scale k on both regions' full momentum premiums
    lo, hi = b["zero"]["mu_swap"], b["full"]["mu_swap"]
    out["break_even_share"] = float(-lo / (hi - lo))
    return out


def free_split(B, V, surprises, sponsor, belief) -> dict:
    """Best US and international sleeves from core funds when the 60/40 split is
    dropped. Added after the results were seen; see README."""
    a = base_mix(sponsor)
    mu = fund_mu(B, belief, surprises)
    du, dx = (swap(sponsor, HEADLINE, "core", only=r) for r in ("us", "x"))
    u = np.arange(0, room(a, du) + 1e-9, 0.001)[:, None]
    x = np.arange(0, room(a, dx) + 1e-9, 0.001)[None, :]
    gain = u * (du @ mu) + x * (dx @ mu)
    var = (
        a @ V @ a
        + 2 * u * (a @ V @ du)
        + 2 * x * (a @ V @ dx)
        + u**2 * (du @ V @ du)
        + x**2 * (dx @ V @ dx)
        + 2 * u * x * (du @ V @ dx)
    )
    ratio = (a @ mu + gain) / np.sqrt(var)
    i, j = np.unravel_index(int(ratio.argmax()), ratio.shape)
    return {
        "us": float(u[i, 0]),
        "x": float(x[0, j]),
        "ratio": float(ratio[i, j]),
        "gain": float(gain[i, j]),
        "te": float(np.sqrt(var[i, j])),
    }


# ------------------------------------------------------------- bootstrap
def block_index(rng, n: int, size: int, draws: int) -> np.ndarray:
    k = int(np.ceil(size / BLOCK))
    start = rng.integers(0, n, size=(draws, k))
    return ((start[:, :, None] + np.arange(BLOCK)) % n).reshape(draws, -1)[:, :size]


def draw_inputs(surp: dict[str, dict]):
    """Yield (B, V, lam_full_us, lam_full_x, surprise) in batches."""
    rng = np.random.default_rng(SEED)
    idx = active("AVUS").loc[MAIN:].index
    Y = {
        "us": np.column_stack([active(t).loc[idx] for t in US]),
        "x": np.column_stack([active(t).loc[idx] for t in X]),
    }
    F = {r: FACTORS[r][SIX].loc[idx].to_numpy() for r in ("us", "x")}
    J = JOINT.to_numpy()
    U = us[SIX].loc["1963-07":].to_numpy()
    n, nj, nu = len(idx), len(J), len(U)
    mean = np.array([surp[t]["shrunk"] for t in FUNDS])
    sd = np.array([surp[t]["post_sd"] for t in FUNDS])
    step = 500
    for _ in range(0, DRAWS, step):
        pick = block_index(rng, n, n, step)
        B = np.zeros((step, len(FUNDS), 12))
        resid = []
        for reg, at, rows in (
            ("us", 0, slice(0, len(US))),
            ("x", 6, slice(len(US), None)),
        ):
            Z = np.concatenate([np.ones((step, n, 1)), F[reg][pick]], axis=2)
            y = Y[reg][pick]
            b = np.linalg.solve(
                np.einsum("dti,dtj->dij", Z, Z), np.einsum("dti,dtf->dif", Z, y)
            )
            resid.append(y - np.einsum("dti,dif->dtf", Z, b))
            B[:, rows, at : at + 6] = np.swapaxes(b[:, 1:, :], 1, 2)
        e = np.concatenate(resid, axis=2)
        E = np.einsum("dtf,dtg->dfg", e, e) / (n - 7)
        js = J[block_index(rng, nj, nj, step)]
        lam_x = 12 * js[:, :, 6:].mean(axis=1)
        jc = js - js.mean(axis=1, keepdims=True)
        W = np.einsum("dti,dtj->dij", jc, jc) / (nj - 1)
        lam_us = 12 * U[block_index(rng, nu, nu, step)].mean(axis=1)
        V = 12e4 * (np.einsum("dfi,dij,dgj->dfg", B, W, B) + E)
        s = mean + sd * rng.standard_normal((step, len(FUNDS)))
        yield B, V, lam_us, lam_x, s


def bootstrap(surp: dict[str, dict], sizes: dict[str, int]) -> dict:
    """Distribution of w* (quarter and half premium) and of each pair's lead."""
    fees = np.array([fee_gap(t) for t in FUNDS])
    combos = [
        (s, p, src)
        for s in SPONSORS
        for p in [(u, x) for u in US_MOM for x in X_MOM]
        for src in SOURCES
    ]
    store = {c: {"quarter": [], "half": []} for c in combos}
    at_size = {c: [] for c in combos if c[2] == "core"}
    gain = {c: [] for c in combos}
    source_best = {(s, src): [] for s in SPONSORS for src in SOURCES}
    bad = 0
    for B, V, lu, lx, s in draw_inputs(surp):
        mus = {}
        for bel, k in (("quarter", 0.25), ("half", 0.5)):
            lam = np.concatenate([0.5 * lu, 0.5 * lx], axis=1)
            lam[:, [0, 6]] = 0.0
            lam[:, 5], lam[:, 11] = k * lu[:, 5], k * lx[:, 5]
            mus[bel] = 100 * np.einsum("dfi,di->df", B, lam) - fees + s
        for c in combos:
            sponsor, pair, src = c
            a, d = base_mix(sponsor), swap(sponsor, pair, src)
            vA = np.einsum("f,dfg,g->d", a, V, a)[:, None]
            cAD = np.einsum("f,dfg,g->d", a, V, d)[:, None]
            vD = np.einsum("f,dfg,g->d", d, V, d)[:, None]
            g = GRID[GRID <= min(room(a, d), CAP) + 1e-9]
            for bel, mu in mus.items():
                r = ratio_curve((mu @ a)[:, None], (mu @ d)[:, None], vA, cAD, vD, g)
                w = g[np.argmax(r, axis=1)]
                ok = r.max(axis=1) > 0
                if c == combos[0] and bel == "quarter":
                    bad += int((~ok).sum())
                store[c][bel].append(np.where(ok, w, np.nan))
                if bel == "half":
                    gain[c].append(0.1 * (mu @ d))
                if bel == "quarter" and pair == HEADLINE:
                    source_best[(sponsor, src)].append(r.max(axis=1))
                if bel == "quarter" and c in at_size:
                    z = np.array([max(sizes[sponsor], 5) / 100])
                    at_size[c].append(
                        ratio_curve(
                            (mu @ a)[:, None], (mu @ d)[:, None], vA, cAD, vD, z
                        )[:, 0]
                    )
    out = {"dropped_draws": bad, "sizes": {}, "pair_lead": {}, "source_lead": {}}
    for s in SPONSORS:  # added after the results were seen; see README
        lead = np.concatenate(source_best[(s, "core")]) - np.concatenate(
            source_best[(s, "proportional")]
        )
        out["source_lead"][s] = [
            round(float(v), 4) for v in np.percentile(lead, [2.5, 50, 97.5])
        ]
    for c in combos:
        key = "|".join([c[0], f"{c[1][0]}+{c[1][1]}", c[2]])
        q = np.concatenate(store[c]["quarter"])
        h = np.concatenate(store[c]["half"])
        gg = np.concatenate(gain[c])
        out["sizes"][key] = {
            "quarter_pct": [
                round(100 * float(v), 1) for v in np.nanpercentile(q, [5, 25, 50, 75, 95])
            ],
            "half_pct": [
                round(100 * float(v), 1) for v in np.nanpercentile(h, [5, 25, 50, 75, 95])
            ],
            "share_zero_quarter": round(float(np.nanmean(q <= 0.0005)), 3),
            "share_zero_half": round(float(np.nanmean(h <= 0.0005)), 3),
            "gain10_half": [
                round(float(v), 3) for v in np.percentile(gg, [2.5, 50, 97.5])
            ],
        }
    for sponsor in SPONSORS:
        ref = np.concatenate(at_size[(sponsor, HEADLINE, "core")])
        for c in at_size:
            if c[0] == sponsor and c[1] != HEADLINE:
                lead = np.concatenate(at_size[c]) - ref
                out["pair_lead"][f"{sponsor}|{c[1][0]}+{c[1][1]}"] = [
                    round(float(v), 3) for v in np.percentile(lead, [2.5, 50, 97.5])
                ]
    return out


# -------------------------------------------------------- what happened
def history(sponsor: str, pair, source: str, start: str, w: float = 0.10) -> dict:
    a, d = base_mix(sponsor), swap(sponsor, pair, source)
    R = rets[FUNDS].loc[start:END]
    used = [t for t in FUNDS if a[IX[t]] or d[IX[t]]]
    R = R[used].dropna()
    if f"{R.index[0]:%Y-%m}" != start:
        raise ValueError((pair, start, R.index[0]))
    wa = np.array([a[IX[t]] for t in used])
    wd = np.array([d[IX[t]] for t in used])
    old, diff = R.to_numpy() @ wa, w * (R.to_numpy() @ wd)
    new = old + diff
    lo, ln = np.cumsum(np.log1p(old)), np.cumsum(np.log1p(new))
    gap = np.concatenate([[0.0], ln - lo])
    worst = {}
    for m in (12, 36, 60):
        if len(R) >= m:
            k = gap[m:] - gap[:-m]
            i = int(np.argmin(k))
            worst[str(m)] = {
                "pct": round(100 * float(np.expm1(k[i])), 2),
                "end": f"{R.index[i + m - 1]:%Y-%m}",
            }
    return {
        "start": start,
        "n": len(R),
        "avg_gain": round(1200 * float(diff.mean()), 3),
        "gain_se": round(1200 * float(diff.std(ddof=1) / np.sqrt(len(R))), 3),
        "te_vs_unchanged": round(100 * float(diff.std(ddof=1) * np.sqrt(12)), 3),
        "vol_before": round(100 * float(old.std(ddof=1) * np.sqrt(12)), 2),
        "vol_after": round(100 * float(new.std(ddof=1) * np.sqrt(12)), 2),
        "total_gap": round(100 * float(np.expm1(gap[-1])), 2),
        "worst": worst,
    }


def correlations() -> dict:
    """Do long-only value and momentum funds move oppositely against the index?"""
    out = {}
    for a, b in (
        ("VFMO", "AVUV"),
        ("MTUM", "AVUV"),
        ("QMOM", "AVUV"),
        ("VFMO", "AVUS"),
        ("MTUM", "AVUS"),
        ("QMOM", "AVUS"),
        ("VFMO", "DFSVX"),
        ("MTUM", "DFSVX"),
        ("IMTM", "AVDV"),
        ("IMOM", "AVDV"),
        ("IMTM", "AVDE"),
        ("IMOM", "AVDE"),
    ):
        reg = REGION[a]
        i = INDEX[reg]
        x = rets[[a, b, i]].loc[MAIN:].dropna()
        out[f"{a}|{b}"] = {
            "raw": round(float(x[a].corr(x[b])), 3),
            "vs_index": round(float((x[a] - x[i]).corr(x[b] - x[i])), 3),
        }
    return out


# -------------------------------------------------- single-fund holders
def single_fund(t: str, start: str) -> dict:
    """AVGE or AVGV alone, on Developed factors over its own short history."""
    m = 0.6 * rets["VTI"] + 0.4 * rets["VXUS"]
    sleeve = 0.6 * rets[HEADLINE[0]] + 0.4 * rets[HEADLINE[1]]
    A, D = (rets[t] - m).loc[start:END], (sleeve - rets[t]).loc[start:END]
    F = dev[SIX].loc[start:END]
    ra, rd = ols(A, F), ols(D, F)
    lam = PREM["dev"]["long_run"]
    W = dev[SIX].loc["1990-11":].cov().to_numpy()
    b = np.array([[r["b"][c] for c in SIX] for r in (ra, rd)])
    Z = np.column_stack([np.ones(len(F)), F.to_numpy()])
    e = np.array(
        [
            y.to_numpy() - Z @ np.linalg.lstsq(Z, y.to_numpy(), rcond=None)[0]
            for y in (A, D)
        ]
    )
    V = 12e4 * (b @ W @ b.T + e @ e.T / (len(F) - 7))
    index_fee = 0.6 * FEES["VTI"] + 0.4 * FEES["VXUS"]
    sleeve_fee = 0.6 * FEES[HEADLINE[0]] + 0.4 * FEES[HEADLINE[1]]
    fee = np.array([FEES[t] - index_fee, sleeve_fee - FEES[t]])
    out = {
        "fund_vs_index": tidy(ra),
        "swap": tidy(rd),
        "fund_loadings": tidy(ols((rets[t] - dev["RF"]).loc[start:END], F)),
        "te_now": float(np.sqrt(V[0, 0])),
        "corr_swap_tilt": float(V[0, 1] / np.sqrt(V[0, 0] * V[1, 1])),
        "beliefs": {},
    }
    for bel in BELIEFS:
        lv = np.zeros(6)
        lv[1:5] = 0.5 * lam[STYLE].to_numpy()
        lv[5] = mom_premium("dev", bel)
        mu = 100 * b @ lv - fee
        w, r = best(mu[0], mu[1], V[0, 0], V[0, 1], V[1, 1], 1.0)
        out["beliefs"][bel] = {
            "mu_now": float(mu[0]),
            "mu_swap": float(mu[1]),
            "gain10": float(0.1 * mu[1]),
            "best": w,
            "ratio_best": r,
            "ratio_now": float(mu[0] / np.sqrt(V[0, 0])),
        }
    return out


# ------------------------------------------------------ Sharpe cross-check
def sharpe_best(sponsor: str, pair, source: str, surprises: np.ndarray) -> dict:
    """Size with the highest expected Sharpe ratio, market premium at its full
    long-run average."""
    idx = active("AVUS").loc[MAIN:].index
    T = {}
    E, B = [], np.zeros((len(FUNDS), 12))
    for t in FUNDS:
        f = FACTORS[REGION[t]]
        y = (rets[t] - f["RF"]).loc[idx]
        T[t] = ols(y, f[SIX].loc[idx])
        at = 0 if REGION[t] == "us" else 6
        B[IX[t], at : at + 6] = [T[t]["b"][c] for c in SIX]
        Z = np.column_stack([np.ones(len(y)), f[SIX].loc[idx].to_numpy()])
        E.append(y.to_numpy() - Z @ np.linalg.lstsq(Z, y.to_numpy(), rcond=None)[0])
    e = np.array(E)
    V = 12e4 * (B @ JOINT.cov().to_numpy() @ B.T + e @ e.T / (len(idx) - 7))
    a, d = base_mix(sponsor), swap(sponsor, pair, source)
    out = {}
    for bel in ("zero", "quarter", "half"):
        mu = fund_mu(B, bel, surprises, market=True)
        w, r = best(
            a @ mu, d @ mu, a @ V @ a, a @ V @ d, d @ V @ d, room(a, d)
        )
        out[bel] = {
            "best": w,
            "sharpe_best": r,
            "sharpe_now": float(a @ mu / np.sqrt(a @ V @ a)),
        }
    return out


# ------------------------------------------------------------------ main
def rounded(x, nd=4):
    if isinstance(x, dict):
        return {k: rounded(v, nd) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [rounded(v, nd) for v in x]
    if isinstance(x, float | np.floating):
        return round(float(x), nd)
    return x


def input_record() -> dict:
    """When prices were downloaded, and a checksum of each fund's monthly returns.
    The prices are not committed, and Yahoo revises them over time."""
    when = (CACHE / "yahoo_daily.csv").stat().st_mtime
    out = {"prices_retrieved": time.strftime("%Y-%m-%d", time.localtime(when))}
    out["monthly_returns_sha256"] = {
        t: hashlib.sha256(
            "\n".join(
                f"{d:%Y-%m} {v:.5f}" for d, v in rets[t].loc[:END].dropna().items()
            ).encode()
        ).hexdigest()
        for t in TICKERS
    }
    return out


def main() -> None:
    gate()
    RES["inputs"] = input_record()
    fit, surp = main_fit(), surprise()
    s_vec = np.array([surp[t]["shrunk"] for t in FUNDS])
    s_zero = np.zeros(len(FUNDS))
    s_full = np.array(
        [surp[t]["raw"] if t in US_MOM + X_MOM else surp[t]["shrunk"] for t in FUNDS]
    )
    B = load_matrix(fit)
    W = JOINT.cov().to_numpy()
    V = 12e4 * (B @ W @ B.T + residual_cov())
    acts = np.column_stack([active(t).loc[MAIN:] for t in FUNDS])
    V_sample = 12e4 * np.cov(acts, rowvar=False)

    # covariance of fund minus index, percent^2 a year, in FUNDS order
    RES["index_fees"] = {t: FEES[t] for t in ("VTI", "VXUS")}
    RES["model"] = {"funds": FUNDS, "cov": V.tolist()}
    RES["premiums"] = {
        r: {
            "start": p["start"],
            "long_run": {c: 100 * float(p["long_run"][c]) for c in SIX},
            "mom_since_2002": 100 * p["mom_since_2002"],
        }
        for r, p in PREM.items()
    }
    say("\nLong-run average premiums, % a year")
    for r, p in RES["premiums"].items():
        say(f"  {r:4s}", {k: round(v, 2) for k, v in p["long_run"].items()},
            "momentum since Jul 2002:", round(p["mom_since_2002"], 2))  # fmt: skip

    # plain fund loadings (excess of T-bills) and index-relative fits
    RES["funds"] = {}
    say("\nFund loadings, main window (over T-bills) and own-history surprise")
    for t in FUNDS:
        f = FACTORS[REGION[t]]
        r = tidy(ols((rets[t] - f["RF"]).loc[MAIN:], f[SIX].loc[MAIN:]))
        RES["funds"][t] = {
            "fee": FEES[t],
            "loadings": r,
            "vs_index": tidy(fit[t]),
            "surprise": surp[t],
        }
        say(
            f"  {t:6s} "
            + " ".join(f"{c} {r['load'][c]:+.2f}" for c in SIX)
            + f" | mom CI {r['lo']['WML']:+.2f} to {r['hi']['WML']:+.2f} | R2 {r['r2']:.3f}"
            + f" | surprise {surp[t]['raw']:+.2f} (se {surp[t]['se']:.2f}) -> {surp[t]['shrunk']:+.2f}, from {surp[t]['start']}"
        )

    # pairwise swaps
    RES["swaps"] = {}
    say("\nOne-for-one swaps, main window: change in loading per 100% moved")
    for reg, moms in (("us", US_MOM), ("x", X_MOM)):
        sold = [f for s in SPONSORS.values() for f in s[reg]]
        lr = PREM[reg]["long_run"]
        for s in sold:
            for m in moms:
                y = (rets[m] - rets[s]).loc[MAIN:].dropna()
                r = tidy(ols(y, FACTORS[reg][SIX].loc[MAIN:]))
                dstyle = 100 * sum(0.5 * lr[c] * r["load"][c] for c in STYLE)
                dfee = FEES[m] - FEES[s]
                ds = surp[m]["shrunk"] - surp[s]["shrunk"]
                gains = {
                    bel: 0.1
                    * (100 * r["load"]["WML"] * mom_premium(reg, bel) + dstyle - dfee + ds)
                    for bel in BELIEFS
                }
                no_s = {bel: g - 0.1 * ds for bel, g in gains.items()}
                RES["swaps"][f"{s}>{m}"] = {
                    **r,
                    "fee_change": dfee,
                    "style_half": dstyle,
                    "style_parts_half": {c: 50 * lr[c] * r["load"][c] for c in STYLE},
                    "surprise_change": ds,
                    "gain10": gains,
                    "gain10_no_surprise": no_s,
                    "break_even": (-(dstyle - dfee + ds) / r["load"]["WML"]),
                    "break_even_no_surprise": (-(dstyle - dfee) / r["load"]["WML"]),
                    "te": 100 * float(y.std(ddof=1) * np.sqrt(12)),
                }
                q = RES["swaps"][f"{s}>{m}"]
                say(
                    f"  {s:6s}>{m}: "
                    + " ".join(f"{c} {r['load'][c]:+.2f}" for c in SIX)
                    + f" | 10% gain at half {gains['half']:+.3f} (no surprise {no_s['half']:+.3f}), zero {gains['zero']:+.3f}"
                    + f" | break-even {q['break_even']:.1f}% ({q['break_even_no_surprise']:.1f}%) | TE {q['te']:.1f}"
                )

    # the rule
    RES["rule"] = {}
    say("\nThe sizing rule (best size %, by belief about momentum's premium)")
    for sponsor in SPONSORS:
        for pair in [(u, x) for u in US_MOM for x in X_MOM]:
            for source in SOURCES:
                key = "|".join([sponsor, f"{pair[0]}+{pair[1]}", source])
                r = solve(B, V, s_vec, sponsor, pair, source)
                RES["rule"][key] = r
                say(
                    f"  {key:38s} "
                    + " ".join(
                        f"{b}:{100 * r['beliefs'][b]['best']:.0f}" for b in BELIEFS
                    )
                    + f" | suggested {r['suggested']} ceiling {r['ceiling']}"
                    + f" | gain10 half {r['beliefs']['half']['gain10']:+.3f}"
                    + f" | ratio now {r['beliefs']['quarter']['ratio_now']:.2f} best {r['beliefs']['quarter']['ratio_best']:.2f}"
                    + f" | TE now {r['te_now']:.2f} corr {r['corr_swap_tilt']:+.2f} | break-even share {r['break_even_share']:.2f}"
                )

    say("\nVariants for the headline pair (suggested / ceiling, w* at quarter / half)")
    RES["variants"] = {}
    vea = {"us": "VTI", "x": "VEA"}
    fit_v = main_fit(vea)
    V_vea = 12e4 * (load_matrix(fit_v) @ W @ load_matrix(fit_v).T + residual_cov(vea))
    s_vea = np.array([surprise(vea)[t]["shrunk"] for t in FUNDS])
    for sponsor in SPONSORS:
        for source in SOURCES:
            for name, args, kw in (
                ("base", (B, V, s_vec), {}),
                ("no_surprise", (B, V, s_zero), {}),
                ("momentum_surprise_in_full", (B, V, s_full), {}),
                ("with_market_term", (B, V, s_vec), {"market": True}),
                ("sample_covariance", (B, V_sample, s_vec), {}),
                ("vea_benchmark", (load_matrix(fit_v), V_vea, s_vea), {}),
                ("us_only", (B, V, s_vec), {"only": "us"}),
                # added after the results were seen; see README
                ("international_only", (B, V, s_vec), {"only": "x"}),
                ("style_premiums_full", (B, V, s_vec), {"style_scale": 1.0}),
                ("style_premiums_quarter", (B, V, s_vec), {"style_scale": 0.25}),
            ):
                r = solve(*args, sponsor, HEADLINE, source, **kw)
                RES["variants"][f"{sponsor}|{source}|{name}"] = {
                    "suggested": r["suggested"],
                    "ceiling": r["ceiling"],
                    "best_zero": r["beliefs"]["zero"]["best"],
                    "best_quarter": r["beliefs"]["quarter"]["best"],
                    "best_half": r["beliefs"]["half"]["best"],
                    "gain10_half": r["beliefs"]["half"]["gain10"],
                }
                say(
                    f"  {sponsor:11s} {source:12s} {name:26s} {r['suggested']:3d} / {r['ceiling']:3d}"
                    f"   {100 * r['beliefs']['quarter']['best']:.1f} / {100 * r['beliefs']['half']['best']:.1f}"
                )

    say("\nBest sleeve when the US and international parts are sized separately")
    RES["free_split"] = {}
    for sponsor in SPONSORS:
        for name, sv in (("base", s_vec), ("no_surprise", s_zero)):
            for bel in ("quarter", "since_2002", "half"):
                f = free_split(B, V, sv, sponsor, bel)
                RES["free_split"][f"{sponsor}|{name}|{bel}"] = f
                say(
                    f"  {sponsor:11s} {name:12s} {bel:10s} VFMO {100 * f['us']:.1f} IMTM {100 * f['x']:.1f}"
                    f" ratio {f['ratio']:.4f} gain {f['gain']:+.3f} TE {f['te']:.2f}"
                )

    say("\nResampled inputs")
    sizes = {
        s: RES["rule"][f"{s}|{HEADLINE[0]}+{HEADLINE[1]}|core"]["suggested"]
        for s in SPONSORS
    }
    RES["bootstrap"] = bootstrap(surp, sizes)
    for k, v in RES["bootstrap"]["sizes"].items():
        say(f"  {k:38s} quarter 5/25/50/75/95: {v['quarter_pct']}  half: {v['half_pct']}"
            f"  zero share {v['share_zero_quarter']:.2f}  gain10 half {v['gain10_half']}")  # fmt: skip
    say("  lead of each pair over VFMO+IMTM:", RES["bootstrap"]["pair_lead"])
    say("  core minus proportional funding:", RES["bootstrap"]["source_lead"])
    say("  dropped draws:", RES["bootstrap"]["dropped_draws"])

    say("\nWhat a 10% sleeve did")
    RES["history"] = {}
    starts = {
        "avantis": {("VFMO", "IMTM"): MAIN, ("QMOM", "IMOM"): MAIN, ("MTUM", "IMTM"): MAIN},
        "dimensional": {
            ("VFMO", "IMTM"): "2018-03",
            ("QMOM", "IMOM"): "2016-01",
            ("MTUM", "IMTM"): "2015-02",
        },
    }
    for sponsor, pairs in starts.items():
        for pair, start in pairs.items():
            for source in SOURCES:
                for st in sorted({start, MAIN}):
                    key = f"{sponsor}|{pair[0]}+{pair[1]}|{source}|{st}"
                    RES["history"][key] = history(sponsor, pair, source, st)
    for k, v in sorted(RES["history"].items()):
        say(f"  {k:48s} avg {v['avg_gain']:+.2f} (se {v['gain_se']:.2f}) TE {v['te_vs_unchanged']:.2f} vol {v['vol_before']}->{v['vol_after']} total {v['total_gap']:+.2f}% worst {v['worst']}")  # fmt: skip

    RES["correlations"] = correlations()
    say("\nCorrelations, main window", RES["correlations"])

    RES["single_fund"] = {
        "AVGE": single_fund("AVGE", "2022-10"),
        "AVGV": single_fund("AVGV", "2023-07"),
    }
    for t, r in RES["single_fund"].items():
        say(
            f"\n{t} alone ({r['swap']['start']} on, n={r['swap']['n']}):",
            {c: r["fund_loadings"]["load"][c] for c in SIX},
            {b: (round(100 * v["best"], 1), round(v["gain10"], 3)) for b, v in r["beliefs"].items()},
        )

    RES["sharpe"] = {
        f"{s}|{src}": sharpe_best(s, HEADLINE, src, s_vec)
        for s in SPONSORS
        for src in SOURCES
    }
    say("\nSharpe-maximizing size", rounded(RES["sharpe"], 3))

    f = RES["funds"]
    RES["matched"] = {
        m: round(
            10 * f[ref]["vs_index"]["load"]["WML"] / f[m]["vs_index"]["load"]["WML"], 2
        )
        for m, ref in (("QMOM", "VFMO"), ("MTUM", "VFMO"), ("IMOM", "IMTM"))
    }
    say("\nSize matching 10% of the headline fund's momentum loading", RES["matched"])
    (OUT / "results.json").write_text(json.dumps(rounded(RES), indent=1) + "\n")
    say("\nSaved output/results.json")


if __name__ == "__main__":
    main()
