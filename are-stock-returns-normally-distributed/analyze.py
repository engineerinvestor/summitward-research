"""Fat tails and volatility regimes in daily stock returns.

Supports https://summitward.com/learn/are-stock-returns-normally-distributed.

Reads Kenneth French's daily U.S. value-weighted market return (Mkt-RF + RF,
July 1926 to May 2026) and his Developed ex-U.S. daily market return (July 1990
onward), and writes output/results.json with every figure the guide quotes and
the series behind its chart.

Needs numpy and scipy:

    pip install numpy scipy
    python3 analyze.py
"""

from __future__ import annotations

import csv
import json
import math
from datetime import date
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "output"

EWMA_LAMBDA = 0.94  # RiskMetrics daily decay factor
EWMA_SEED_DAYS = 60
EWMA_BURN_IN = 252


def load_us():
    raw = json.loads((DATA / "us_market_daily.json").read_text())
    dates = [date(d // 10000, d // 100 % 100, d % 100) for d in raw["dates"]]
    simple = np.array(raw["returns_bp"], dtype=float) / 1e4
    return dates, simple


def load_ex_us():
    dates, simple = [], []
    with open(DATA / "Developed_ex_US_3_Factors_Daily.csv", newline="") as f:
        for row in csv.reader(f):
            if len(row) < 5 or not row[0].strip().isdigit():
                continue
            d = int(row[0].strip())
            mkt_rf, rf = float(row[1]), float(row[4])
            if mkt_rf <= -99 or rf <= -99:
                continue
            dates.append(date(d // 10000, d // 100 % 100, d % 100))
            simple.append((mkt_rf + rf) / 100)
    return dates, np.array(simple)


def moments(x):
    x = np.asarray(x)
    return {
        "n": int(len(x)),
        "mean": float(x.mean()),
        "sd": float(x.std(ddof=1)),
        "skew": float(stats.skew(x)),
        "excess_kurtosis": float(stats.kurtosis(x)),
    }


def tail_counts(x, ks=(3, 4, 5, 6)):
    """Days beyond k full-sample SDs (two-sided) vs a normal with the same mean/SD."""
    x = np.asarray(x)
    z = (x - x.mean()) / x.std(ddof=1)
    out = {}
    for k in ks:
        out[str(k)] = {
            "observed_two_sided": int((np.abs(z) > k).sum()),
            "observed_down": int((z < -k).sum()),
            "normal_expected_two_sided": float(len(x) * 2 * stats.norm.sf(k)),
            "normal_expected_down": float(len(x) * stats.norm.sf(k)),
        }
    out["min_z"] = float(z.min())
    out["max_z"] = float(z.max())
    return out


def calendar_sum(dates, x, key):
    groups = {}
    for d, v in zip(dates, x):
        groups.setdefault(key(d), []).append(v)
    return groups


def ewma_standardize(x):
    """Divide each day's return by an EWMA volatility built only from earlier days."""
    x = np.asarray(x)
    v = np.empty(len(x))
    v[0] = np.var(x[:EWMA_SEED_DAYS])
    for t in range(1, len(x)):
        v[t] = EWMA_LAMBDA * v[t - 1] + (1 - EWMA_LAMBDA) * x[t - 1] ** 2
    z = x / np.sqrt(v)
    return z, np.sqrt(v)


def fit_mixture(x, iters=2000, tol=1e-12):
    """Two-component Gaussian mixture by EM. Returns weights, means, SDs."""
    x = np.asarray(x)
    sd = x.std()
    w = np.array([0.8, 0.2])
    mu = np.array([x.mean(), x.mean()])
    s = np.array([0.7 * sd, 2.0 * sd])
    ll_old = -np.inf
    for _ in range(iters):
        dens = np.vstack([w[j] * stats.norm.pdf(x, mu[j], s[j]) for j in range(2)])
        tot = dens.sum(0)
        ll = np.log(tot).sum()
        r = dens / tot
        nk = r.sum(1)
        w = nk / len(x)
        mu = (r * x).sum(1) / nk
        s = np.sqrt((r * (x - mu[:, None]) ** 2).sum(1) / nk)
        if ll - ll_old < tol:
            break
        ll_old = ll
    order = np.argsort(s)
    return w[order], mu[order], s[order], float(ll)


def hill(x, frac=0.01):
    """Hill estimator of the lower-tail index on the largest `frac` of losses."""
    losses = np.sort(-np.asarray(x))[::-1]
    k = int(len(losses) * frac)
    top = losses[: k + 1]
    return float(1 / np.mean(np.log(top[:k] / top[k]))), k


def theory():
    """Worked examples quoted in the guide (no data)."""
    nu = 4
    t_scale = math.sqrt(nu / (nu - 2))
    calm, storm, p_storm = 0.01, 0.04, 0.05
    mix_sd = math.sqrt((1 - p_storm) * calm**2 + p_storm * storm**2)
    loss = -0.05
    p_single = stats.norm.cdf(loss / mix_sd)
    p_mix = (1 - p_storm) * stats.norm.cdf(loss / calm) + p_storm * stats.norm.cdf(
        loss / storm
    )
    return {
        "normal_two_sided_beyond_4sd": float(2 * stats.norm.sf(4)),
        "t4_variance_matched_two_sided_beyond_4sd": float(
            2 * stats.t.sf(4 * t_scale, nu)
        ),
        "normal_one_sided_5sd_one_in": float(1 / stats.norm.sf(5)),
        "normal_one_sided_5sd_trading_years": float(1 / stats.norm.sf(5) / 252),
        "mixture": {
            "calm_sd": calm,
            "storm_sd": storm,
            "storm_share": p_storm,
            "combined_sd": mix_sd,
            "p_loss_5pct_single_normal": float(p_single),
            "p_loss_5pct_mixture": float(p_mix),
            "ratio": float(p_mix / p_single),
        },
        "mc_standard_error_example": {
            "failure_rate": 0.05,
            "paths": 10000,
            "band_95": [
                0.05 - 1.96 * math.sqrt(0.05 * 0.95 / 10000),
                0.05 + 1.96 * math.sqrt(0.05 * 0.95 / 10000),
            ],
        },
    }


def ccdf_series(x, mix, tfit):
    """Lower-tail probabilities P(z < -k) by k, empirical vs three fitted models.

    k is in full-sample SDs of daily log returns. Models are fitted to the same
    returns: a normal with the sample mean and SD, a Student t by maximum
    likelihood, and the two-component mixture.
    """
    x = np.asarray(x)
    m, sd = x.mean(), x.std(ddof=1)
    w, mu, s, _ = mix
    df, loc, scale = tfit
    ks = np.round(np.arange(1.0, 20.01, 0.25), 2)
    rows = []
    for k in ks:
        thr = m - k * sd
        emp = float((x < thr).mean())
        rows.append(
            {
                "k": float(k),
                "empirical": emp if emp > 0 else None,
                "empirical_count": int((x < thr).sum()),
                "normal": float(stats.norm.cdf(-k)),
                "student_t": float(stats.t.cdf((thr - loc) / scale, df)),
                "mixture": float(
                    sum(w[j] * stats.norm.cdf((thr - mu[j]) / s[j]) for j in range(2))
                ),
            }
        )
    return rows


def main():
    OUT.mkdir(exist_ok=True)
    us_dates, us_simple = load_us()
    lr = np.log1p(us_simple)
    res = {
        "source": {
            "us": "Kenneth R. French Data Library, F-F_Research_Data_Factors_daily, "
            "Mkt-RF + RF (value-weighted CRSP U.S. market), as extracted to "
            "data/us_market_daily.json",
            "us_window": [us_dates[0].isoformat(), us_dates[-1].isoformat()],
            "method": "daily log returns; 'SD' means the full-sample standard "
            "deviation of the series in question",
        }
    }

    # Daily, monthly, annual
    res["daily"] = moments(lr) | {"tails": tail_counts(lr)}
    post52 = np.array([d >= date(1952, 6, 1) for d in us_dates])
    res["daily_from_1952_06"] = moments(lr[post52]) | {"tails": tail_counts(lr[post52])}
    monthly = calendar_sum(us_dates, lr, lambda d: (d.year, d.month))
    m = np.array([sum(v) for k, v in sorted(monthly.items())])
    res["monthly"] = moments(m) | {"tails": tail_counts(m)}
    yearly = calendar_sum(us_dates, lr, lambda d: d.year)
    full_years = {y: v for y, v in yearly.items() if 1927 <= y <= 2025}
    a = np.array([sum(v) for _, v in sorted(full_years.items())])
    res["annual_1927_2025"] = moments(a) | {"tails": tail_counts(a)}

    # Clustering of 4-SD days
    z = (lr - lr.mean()) / lr.std(ddof=1)
    big_years = [d.year for d, zz in zip(us_dates, z) if abs(zz) > 4]
    by_year = {}
    for y in big_years:
        by_year[y] = by_year.get(y, 0) + 1
    windows = {
        "1929-1934": (1929, 1934),
        "1937-1940": (1937, 1940),
        "1987": (1987, 1987),
        "2008-2009": (2008, 2009),
        "2020": (2020, 2020),
    }
    win_counts = {
        k: sum(c for y, c in by_year.items() if a0 <= y <= a1)
        for k, (a0, a1) in windows.items()
    }
    years_in_sample = len({d.year for d in us_dates})
    res["clustering_4sd"] = {
        "total": len(big_years),
        "years_with_any": len(by_year),
        "calendar_years_in_sample": years_in_sample,
        "by_year": dict(sorted(by_year.items())),
        "windows": win_counts,
        "share_in_windows": sum(win_counts.values()) / len(big_years),
        "count_1941_1986": sum(c for y, c in by_year.items() if 1941 <= y <= 1986),
    }

    # Volatility clustering: autocorrelation of returns vs absolute returns
    def acf(x, lag):
        x = np.asarray(x) - np.mean(x)
        return float(np.dot(x[:-lag], x[lag:]) / np.dot(x, x))

    res["autocorrelation"] = {
        "returns": {str(k): acf(lr, k) for k in (1, 5, 20, 60)},
        "absolute_returns": {str(k): acf(np.abs(lr), k) for k in (1, 5, 20, 60)},
    }

    # EWMA standardization (ex ante)
    ze, vol = ewma_standardize(lr)
    ze_b = ze[EWMA_BURN_IN:]
    res["ewma_standardized"] = (
        {
            "lambda": EWMA_LAMBDA,
            "seed_days": EWMA_SEED_DAYS,
            "burn_in_days": EWMA_BURN_IN,
            "note": "each day divided by an EWMA volatility built from earlier days only",
        }
        | moments(ze_b)
        | {"tails": tail_counts(ze_b)}
    )

    # Worst days and 1987
    order = np.argsort(us_simple)[:10]
    res["worst_days"] = [
        {
            "date": us_dates[i].isoformat(),
            "simple_return": float(us_simple[i]),
            "z_full_sample": float(z[i]),
            "z_ewma_ex_ante": float(ze[i]),
        }
        for i in order
    ]
    i87 = us_dates.index(date(1987, 10, 19))
    trailing = lr[i87 - 252 : i87]
    res["oct_19_1987"] = {
        "simple_return": float(us_simple[i87]),
        "log_return": float(lr[i87]),
        "z_full_sample": float(z[i87]),
        "z_trailing_252d_sd": float(lr[i87] / trailing.std(ddof=1)),
        "trailing_252d_sd": float(trailing.std(ddof=1)),
        "z_ewma_ex_ante": float(ze[i87]),
        "normal_one_sided_prob_at_trailing_z": float(
            stats.norm.cdf(lr[i87] / trailing.std(ddof=1))
        ),
        "dow_comparison": "Dow Jones Industrial Average fell 22.6% (Federal "
        "Reserve History); the S&P 500 fell about 20% (Fed FEDS 2007-13)",
    }

    # Fitted models
    mix = fit_mixture(lr)
    w, mu, s, ll_mix = mix
    tfit = stats.t.fit(lr)
    ll_t = float(stats.t.logpdf(lr, *tfit).sum())
    ll_norm = float(stats.norm.logpdf(lr, lr.mean(), lr.std()).sum())
    res["fits"] = {
        "normal": {"loglik": ll_norm},
        "student_t_mle": {
            "df": float(tfit[0]),
            "loc": float(tfit[1]),
            "scale": float(tfit[2]),
            "loglik": ll_t,
        },
        "mixture_2_normal_em": {
            "weights": w.tolist(),
            "means": mu.tolist(),
            "sds": s.tolist(),
            "loglik": ll_mix,
        },
    }
    alpha, k = hill(lr)
    res["hill_lower_tail"] = {"alpha": alpha, "k": k, "fraction": 0.01}

    # Model-implied counts beyond k SDs (down only), same thresholds as observed
    sd = lr.std(ddof=1)
    mean = lr.mean()
    implied = {}
    for kk in (4, 5, 6):
        thr = mean - kk * sd
        implied[str(kk)] = {
            "observed": int((lr < thr).sum()),
            "normal": float(len(lr) * stats.norm.cdf(-kk)),
            "student_t": float(
                len(lr) * stats.t.cdf((thr - tfit[1]) / tfit[2], tfit[0])
            ),
            "mixture": float(
                len(lr)
                * sum(w[j] * stats.norm.cdf((thr - mu[j]) / s[j]) for j in range(2))
            ),
        }
    res["implied_down_counts"] = implied
    res["ccdf"] = ccdf_series(lr, mix, tfit)

    # Non-U.S. check
    ex_dates, ex_simple = load_ex_us()
    ex_lr = np.log1p(ex_simple)
    us_since = np.array([d >= ex_dates[0] and d <= ex_dates[-1] for d in us_dates])
    res["ex_us"] = {
        "source": "Kenneth R. French Data Library, Developed_ex_US_3_Factors_Daily, "
        "Mkt-RF + RF (U.S. dollar returns)",
        "window": [ex_dates[0].isoformat(), ex_dates[-1].isoformat()],
        "daily": moments(ex_lr) | {"tails": tail_counts(ex_lr)},
        "us_same_window": moments(lr[us_since]) | {"tails": tail_counts(lr[us_since])},
    }

    res["theory"] = theory()

    (OUT / "results.json").write_text(json.dumps(res, indent=2))

    # Compact copy for the guide's chart (copied to web/src/data/return-tails.json)
    def sig(x):
        return None if x is None else float(f"{x:.4g}")

    chart = {
        "_metadata": {
            "source": res["source"]["us"],
            "window": res["source"]["us_window"],
            "days": res["daily"]["n"],
            "units": "P(daily log return < mean - k * full-sample SD)",
            "student_t_df": round(res["fits"]["student_t_mle"]["df"], 2),
            "mixture": {
                "weights": [
                    round(x, 3) for x in res["fits"]["mixture_2_normal_em"]["weights"]
                ],
                "daily_sd": [
                    round(x, 4) for x in res["fits"]["mixture_2_normal_em"]["sds"]
                ],
            },
            "generated_by": "summitward-research/are-stock-returns-normally-distributed/analyze.py",
        },
        "rows": [
            {
                "k": r["k"],
                "empirical": sig(r["empirical"]),
                "count": r["empirical_count"],
                "normal": sig(r["normal"]),
                "studentT": sig(r["student_t"]),
                "mixture": sig(r["mixture"]),
            }
            for r in res["ccdf"]
        ],
    }
    (OUT / "return-tails.json").write_text(json.dumps(chart, separators=(",", ":")))
    d = res["daily"]
    print(
        f"daily n={d['n']} exkurt={d['excess_kurtosis']:.1f} skew={d['skew']:.2f} "
        f">4SD {d['tails']['4']['observed_two_sided']} vs "
        f"{d['tails']['4']['normal_expected_two_sided']:.2f}"
    )
    print(
        f"monthly exkurt={res['monthly']['excess_kurtosis']:.1f}  annual exkurt="
        f"{res['annual_1927_2025']['excess_kurtosis']:.2f} skew="
        f"{res['annual_1927_2025']['skew']:.2f}"
    )
    e = res["ewma_standardized"]
    print(
        f"EWMA-scaled exkurt={e['excess_kurtosis']:.1f} min z={e['tails']['min_z']:.1f}"
    )
    o = res["oct_19_1987"]
    print(
        f"1987: {o['simple_return']:.4f} z_full={o['z_full_sample']:.1f} "
        f"z_trailing={o['z_trailing_252d_sd']:.1f} z_ewma={o['z_ewma_ex_ante']:.1f}"
    )
    c = res["clustering_4sd"]
    print(
        f"clustering: {c['total']} days, {c['years_with_any']}/"
        f"{c['calendar_years_in_sample']} years, windows share "
        f"{c['share_in_windows']:.3f}, 1941-86 {c['count_1941_1986']}"
    )
    f = res["fits"]
    print(
        f"t df={f['student_t_mle']['df']:.2f}; mixture w={w.round(3)} sd={s.round(4)}; "
        f"hill alpha={alpha:.2f}"
    )
    print("implied down counts", json.dumps(implied))
    print("acf", json.dumps(res["autocorrelation"]))
    x = res["ex_us"]
    print(
        f"ex-US {x['window']} exkurt={x['daily']['excess_kurtosis']:.1f} >4SD "
        f"{x['daily']['tails']['4']['observed_two_sided']} vs "
        f"{x['daily']['tails']['4']['normal_expected_two_sided']:.2f}; US same window "
        f"exkurt={x['us_same_window']['excess_kurtosis']:.1f} >4SD "
        f"{x['us_same_window']['tails']['4']['observed_two_sided']}"
    )


if __name__ == "__main__":
    main()
