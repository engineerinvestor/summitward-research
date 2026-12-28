"""Pay, job security and net worth of US registered nurses against other workers.

Builds output/career-pay.json for
https://summitward.com/learn/is-nursing-a-good-career-financially
from public files that need no account:

- CPS outgoing rotation groups, 1979-2024 (NBER MORG extracts) and January 2025 to
  November 2026 (Census basic monthly files): full-time weekly pay and unemployment.
- American Community Survey 2024 1-year PUMS: annual pay by age.
- National Sample Survey of Registered Nurses 2022 (HRSA): first degree, exits.
- Survey of Income and Program Participation 2023-2025: personal net worth.
- BLS public API: CPI-U, construction and private hourly pay, and two job counts.

Usage:
    python3 analyze.py fetch     # about 5 GB down, 2 GB kept
    python3 analyze.py analyze

Raw files are deleted once their columns are extracted to .cache/.
BLS allows 25 requests a day without a key; a stopped fetch keeps the decades it has.
"""

from __future__ import annotations

import gzip
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
OUT_PATH = HERE / "output" / "career-pay.json"
HEADERS = {"User-Agent": "research-script/1.0"}
SEED = 20261227

MORG_URL = "https://data.nber.org/morg/annual/morg{yy}.dta"
CPS_URL = (
    "https://www2.census.gov/programs-surveys/cps/datasets/{year}/basic/"
    "{mon}{yy}pub.dat.gz"
)
ACS_URL = (
    "https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pus.zip"
)
SIPP_URL = (
    "https://www2.census.gov/programs-surveys/sipp/data/datasets/{year}/"
    "{kind}{year}_csv.zip"
)
NSSRN_URL = (
    "https://data.hrsa.gov/DataDownload/NSSRN/GeneralPUF22/"
    "2022_NSSRN_PUF_Stata_Package.zip"
)
BLS_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"

MONTHS = [
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
]
# No CPS was collected in October 2025. December 2026 was not out on Dec 28, 2026.
CPS_FILES = [(2025, m) for m in MONTHS if m != "oct"] + [
    (2026, m) for m in MONTHS if m != "dec"
]
# 1-based inclusive positions, 2025 and 2026 basic CPS record layouts.
CPS_COLUMNS = {
    "age": (122, 123),
    "educ": (137, 138),
    "mlr": (180, 181),
    "hrusl1": (218, 219),
    "ftlf": (397, 398),
    "cow": (432, 433),
    "eligible": (498, 499),
    "earn": (527, 534),
    "earnwt": (603, 612),
    "cmpwgt": (846, 855),
    "occ": (860, 863),
}

# Registered nurse and electrician codes by the occupation variable each file carries.
# Electricians include apprentices where the older code lists separate them. Nurse
# practitioners and nurse anesthetists share the RN code until 2011.
OCC_CODES = {
    "occ70": ((75,), (430, 431)),
    "occ80": ((95,), (575, 576)),
    "occ00": ((3130,), (6350,)),
    "occ2011": ((3255,), (6355,)),
    "occ2012": ((3255,), (6355,)),
    "occ18": ((3255,), (6355,)),
}

BLS_SERIES = {
    "cpi": "CUUR0000SA0",
    "constructionHourly": "CEU2000000008",
    "privateHourly": "CEU0500000008",
    "electricalContractorJobs": "CEU2023821001",
    "healthCareJobs": "CEU6562000001",
}
BLS_WINDOWS = [
    (1970, 1979),
    (1980, 1989),
    (1990, 1999),
    (2000, 2009),
    (2010, 2019),
    (2020, 2026),
]


# --------------------------------------------------------------------- fetching


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=900) as response:
        return response.read()


def fetch_morg() -> None:
    for year in range(1979, 2025):
        out = CACHE / f"morg{year}.pkl"
        if out.exists():
            continue
        raw = pd.read_stata(
            io.BytesIO(download(MORG_URL.format(yy=f"{year % 100:02d}"))),
            convert_categoricals=False,
        )
        occ_vars = [c for c in OCC_CODES if c in raw.columns]
        frame = pd.DataFrame(
            {
                "month": raw["intmonth"],
                "age": raw["age"],
                "earn": raw["earnwke"],
                "hours": raw["uhourse"],
                "earnwt": raw["earnwt"],
                "weight": raw["weight"],
            }
        )
        # 2012 carries two occupation variables; each month fills only one of them.
        frame["rn"] = False
        frame["electrician"] = False
        for var in occ_vars:
            rn, electrician = OCC_CODES[var]
            frame["rn"] |= raw[var].isin(rn)
            frame["electrician"] |= raw[var].isin(electrician)
        frame["hasOcc"] = raw[occ_vars].notna().any(axis=1)
        if "grade92" in raw:
            frame["bachelors"] = raw["grade92"] == 43
        else:
            completed = raw["gradeat"] - (raw["gradecp"] == 2)
            frame["bachelors"] = completed.isin([16, 17])
        status = next(c for c in ("lfsr94", "lfsr89", "esr") if c in raw)
        employed, unemployed = {
            "lfsr94": ((1, 2), (3, 4)),
            "lfsr89": ((1, 2), (3, 4)),
            "esr": ((1, 2), (3,)),
        }[status]
        frame["employed"] = raw[status].isin(employed)
        frame["unemployed"] = raw[status].isin(unemployed)
        frame["usuallyFull"] = (
            raw["ftpt94"].isin([2, 3, 4, 5]) if "ftpt94" in raw else False
        )
        frame.to_pickle(out)
        print("morg", year, len(frame), occ_vars, status)


def parse_cps(blob: bytes) -> pd.DataFrame:
    return pd.read_fwf(
        io.BytesIO(gzip.decompress(blob)),
        colspecs=[(a - 1, b) for a, b in CPS_COLUMNS.values()],
        names=list(CPS_COLUMNS),
        header=None,
    )


def fetch_cps() -> None:
    for year, mon in CPS_FILES:
        out = CACHE / f"cps{year}{mon}.pkl"
        if out.exists():
            continue
        raw = parse_cps(
            download(CPS_URL.format(year=year, mon=mon, yy=f"{year % 100:02d}"))
        )
        raw = raw[raw["age"] >= 16].reset_index(drop=True)
        frame = pd.DataFrame(
            {
                "month": MONTHS.index(mon) + 1,
                "age": raw["age"],
                "earn": (raw["earn"] / 100).where(
                    (raw["eligible"] == 1) & (raw["earn"] >= 0)
                ),
                "hours": raw["hrusl1"],
                "earnwt": raw["earnwt"] / 1e4,
                "weight": raw["cmpwgt"] / 1e4,
                "rn": raw["occ"] == 3255,
                "electrician": raw["occ"] == 6355,
                "hasOcc": raw["occ"] > 0,
                "bachelors": raw["educ"] == 43,
                "employed": raw["mlr"].isin([1, 2]),
                "unemployed": raw["mlr"].isin([3, 4]),
                "usuallyFull": raw["ftlf"] == 1,
            }
        )
        frame.to_pickle(out)
        print("cps", year, mon, len(frame))


ACS_COLUMNS = [
    "AGEP",
    "OCCP",
    "SCHL",
    "SCHG",
    "WKWN",
    "WKHP",
    "WAGP",
    "SEMP",
    "ADJINC",
    "ESR",
    "COW",
    "PWGTP",
] + [f"PWGTP{i}" for i in range(1, 81)]


def fetch_acs() -> None:
    out = CACHE / "acs2024.pkl"
    if out.exists():
        return
    parts = []
    with zipfile.ZipFile(io.BytesIO(download(ACS_URL))) as archive:
        for name in archive.namelist():
            if not name.endswith(".csv"):
                continue
            with archive.open(name) as handle:
                for chunk in pd.read_csv(
                    handle,
                    usecols=ACS_COLUMNS,
                    chunksize=200_000,
                    dtype={"OCCP": "string"},
                ):
                    earned = chunk["WAGP"].fillna(0) + chunk["SEMP"].fillna(0)
                    # Undergraduates stay in with or without earnings.
                    keep = chunk["AGEP"].between(18, 64) & (
                        (earned != 0) | (chunk["SCHG"] == 15)
                    )
                    parts.append(chunk[keep])
    frame = pd.concat(parts, ignore_index=True)
    frame["OCCP"] = pd.to_numeric(frame["OCCP"], errors="coerce")
    frame.to_pickle(out)
    print("acs", len(frame))


SIPP_COLUMNS = [
    "SSUID",
    "PNUM",
    "SPANEL",
    "SWAVE",
    "MONTHCODE",
    "WPFINWGT",
    "TAGE",
    "EEDUC",
    "RMESR",
    "TJB1_OCC",
    "TNETWORTH",
    "THNETWORTH",
    "TVAL_HOME",
    "TVAL_RET",
    "EOWN_THR401",
]


def fetch_sipp() -> None:
    """December records only: SIPP asks about assets as of the end of the year."""
    keys = ["SSUID", "PNUM", "SPANEL", "SWAVE"]
    for year in (2023, 2024, 2025):
        out = CACHE / f"sipp{year}.pkl"
        if out.exists():
            continue
        with zipfile.ZipFile(
            io.BytesIO(download(SIPP_URL.format(year=year, kind="pu")))
        ) as archive:
            name = next(n for n in archive.namelist() if n.endswith(".csv"))
            with archive.open(name) as handle:
                people = pd.concat(
                    chunk[chunk["MONTHCODE"] == 12]
                    for chunk in pd.read_csv(
                        handle,
                        sep="|",
                        usecols=SIPP_COLUMNS,
                        chunksize=100_000,
                        dtype={"SSUID": "string", "TJB1_OCC": "string"},
                    )
                )
        wanted = set(people["SSUID"])
        with zipfile.ZipFile(
            io.BytesIO(download(SIPP_URL.format(year=year, kind="rw")))
        ) as archive:
            name = next(n for n in archive.namelist() if n.endswith(".csv"))
            with archive.open(name) as handle:
                # The weight files use lowercase column names.
                chunks = (
                    chunk.rename(columns=str.upper)
                    for chunk in pd.read_csv(
                        handle, sep="|", chunksize=50_000, dtype={"ssuid": "string"}
                    )
                )
                weights = pd.concat(
                    chunk[(chunk["MONTHCODE"] == 12) & chunk["SSUID"].isin(wanted)]
                    for chunk in chunks
                )
        merged = people.merge(
            weights.drop(columns=["MONTHCODE"]), on=keys, how="left", validate="1:1"
        )
        merged["file"] = year
        merged.to_pickle(out)
        print("sipp", year, len(merged), merged["REPWGT1"].isna().sum())


NSSRN_COLUMNS = [
    "ed_ndtype_puf",
    "ed_addnd_ba",
    "ed_ndgrad_yr_puf",
    "yr_since_puf",
    "yrsnc_gp_puf",
    "highnurs_puf",
    "highedu_puf",
    "state_puf",
    "pn_emplyd",
    "pn_wrk",
    "pn_earn_puf",
    "pn_title_puf",
    "pn_empset_comb_puf",
    "pn_hrs_wrk_puf",
    "pn_union",
    "hrs_yr_puf",
    "apn_np",
    "apn_na",
    "apn_nm",
    "apn_cns",
    "nh_emppy",
    "empl_21",
    "empl_20",
    "age_gp_puf",
    "sex",
    "rkrnwgta",
] + [f"rkrnwgta{i}" for i in range(1, 81)]


def fetch_nssrn() -> None:
    out = CACHE / "nssrn2022.pkl"
    if out.exists():
        return
    with zipfile.ZipFile(io.BytesIO(download(NSSRN_URL))) as archive:
        name = next(n for n in archive.namelist() if n.endswith(".dta"))
        raw = pd.read_stata(io.BytesIO(archive.read(name)), convert_categoricals=False)
    present = [c for c in NSSRN_COLUMNS if c in raw.columns]
    raw[present].to_pickle(out)
    print("nssrn", len(raw), "missing", set(NSSRN_COLUMNS) - set(present))


def bls_window(start: int, end: int) -> dict[str, dict[str, float]]:
    """One ten-year block of every series, the most the API returns per request."""
    names = {v: k for k, v in BLS_SERIES.items()}
    body = json.dumps(
        {"seriesid": list(names), "startyear": str(start), "endyear": str(end)}
    ).encode()
    request = urllib.request.Request(
        BLS_URL, data=body, headers={**HEADERS, "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        reply = json.load(response)
    if reply["status"] != "REQUEST_SUCCEEDED":
        raise RuntimeError(reply["message"])
    return {
        names[series["seriesID"]]: {
            f"{row['year']}-{row['period']}": float(row["value"])
            for row in series["data"]
            if row["value"] not in ("-", "")
        }
        for series in reply["Results"]["series"]
    }


def fetch_bls() -> None:
    out = CACHE / "bls.json"
    if out.exists():
        return
    store: dict[str, dict[str, float]] = {k: {} for k in BLS_SERIES}
    for start, end in BLS_WINDOWS:
        part = CACHE / f"bls-{start}-{end}.json"
        if not part.exists():
            part.write_text(json.dumps(bls_window(start, end)))
        for name, values in json.loads(part.read_text()).items():
            store[name].update(values)
    out.write_text(json.dumps(store))
    print("bls", {k: len(v) for k, v in store.items()})


# -------------------------------------------------------------------- estimators


def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    """Smallest value with at least half the weight at or below it."""
    order = np.argsort(values, kind="stable")
    total = np.cumsum(weights[order])
    return float(values[order][np.searchsorted(total, total[-1] / 2)])


def interpolated_median(
    values: np.ndarray, weights: np.ndarray, width: float = 50.0
) -> float:
    """BLS method for weekly pay: linear interpolation inside a $50 interval centered
    on the reported multiple, because answers bunch at round numbers."""
    bins = np.floor(values / width + 0.5).astype(int)
    totals = np.bincount(bins, weights=weights)
    cumulative = np.cumsum(totals)
    half = cumulative[-1] / 2
    i = int(np.searchsorted(cumulative, half))
    below = cumulative[i - 1] if i else 0.0
    return float((i - 0.5) * width + (half - below) / totals[i] * width)


WINDOWS = {
    "1979-81": (1979, 1980, 1981),
    "1989-91": (1989, 1990, 1991),
    "1999-01": (1999, 2000, 2001),
    "2009-11": (2009, 2010, 2011),
    "2017-19": (2017, 2018, 2019),
    "2023-25": (2023, 2024, 2025),
}
GROUPS = ("rn", "electrician", "all", "bachelors")
BOOTSTRAP_REPS = 200


def load_cps(year: int) -> pd.DataFrame:
    if year <= 2024:
        return pd.read_pickle(CACHE / f"morg{year}.pkl")
    files = sorted(CACHE.glob(f"cps{year}*.pkl"))
    return pd.concat([pd.read_pickle(f) for f in files], ignore_index=True)


def group_mask(frame: pd.DataFrame, group: str) -> pd.Series:
    if group == "bachelors":
        return frame["bachelors"] & (frame["age"] >= 25)
    if group == "all":
        return frame["age"] >= 16
    return frame[group]


def full_time_earners(frame: pd.DataFrame) -> pd.DataFrame:
    """Wage and salary workers who usually work 35 hours or more. From 1994 a worker
    can answer that hours vary (-4); the full-time status recode settles those."""
    full = (frame["hours"] >= 35) | ((frame["hours"] == -4) & frame["usuallyFull"])
    return frame[full & (frame["earn"] > 0) & (frame["earnwt"] > 0)]


def median_draws(
    values: np.ndarray, weights: np.ndarray, rng: np.random.Generator, width: float
) -> np.ndarray:
    """Interpolated medians under random exponential reweighting of people."""
    draws = (
        rng.exponential(size=(BOOTSTRAP_REPS, len(values)))
        if len(values) < 20_000
        else None
    )
    out = np.empty(BOOTSTRAP_REPS)
    for i in range(BOOTSTRAP_REPS):
        w = draws[i] if draws is not None else rng.exponential(size=len(values))
        out[i] = interpolated_median(values, weights * w, width)
    return out


def analyze_cps() -> dict[str, Any]:
    rng = np.random.default_rng(SEED)
    window_years = {y for years in WINDOWS.values() for y in years}
    annual: list[dict[str, Any]] = []
    draws: dict[tuple[int, str], np.ndarray] = {}
    for year in range(1979, 2027):
        frame = load_cps(year)
        paid = full_time_earners(frame)
        row: dict[str, Any] = {"year": year, "months": int(frame["month"].nunique())}
        for group in GROUPS:
            people = paid[group_mask(paid, group)]
            values = people["earn"].to_numpy(float)
            weights = people["earnwt"].to_numpy(float)
            row[group] = round(interpolated_median(values, weights), 1)
            row[f"{group}N"] = len(people)
            if year in window_years:
                draws[(year, group)] = median_draws(values, weights, rng, 50.0)
            force = frame[group_mask(frame, group) & (frame["weight"] > 0)]
            jobless = force.loc[force["unemployed"], "weight"].sum()
            working = force.loc[force["employed"], "weight"].sum()
            rate = float(jobless / (jobless + working))
            row[f"{group}Unemployed"] = round(100 * rate, 2)
            if year <= 2024:
                # Each person appears once a year in the MORG files. The 2025-26 files
                # repeat people from month to month, so a simple error would be too small.
                n = int((force["employed"] | force["unemployed"]).sum())
                error = 100 * (rate * (1 - rate) / n) ** 0.5
                row[f"{group}UnemployedSe"] = round(error, 2)
        row["rnToBachelors"] = round(row["rn"] / row["bachelors"], 3)
        row["electricianToBachelors"] = round(row["electrician"] / row["bachelors"], 3)
        row["electricianToAll"] = round(row["electrician"] / row["all"], 3)
        annual.append(row)

    by_year = {r["year"]: r for r in annual}
    windows = {}
    for label, years in WINDOWS.items():
        entry = {}
        for name, top, bottom in (
            ("rnToBachelors", "rn", "bachelors"),
            ("rnToAll", "rn", "all"),
            ("electricianToAll", "electrician", "all"),
            ("electricianToBachelors", "electrician", "bachelors"),
        ):
            point = np.mean([by_year[y][top] / by_year[y][bottom] for y in years])
            spread = np.mean([draws[(y, top)] / draws[(y, bottom)] for y in years], 0)
            entry[name] = round(float(point), 3)
            entry[f"{name}Se"] = round(float(spread.std(ddof=1)), 3)
        windows[label] = entry
    return {"annual": annual, "windows": windows}


def replicate_median(
    values: np.ndarray, weights: np.ndarray, replicates: np.ndarray, factor: float
) -> tuple[float, float]:
    """Weighted median and its replicate-weight standard error. `factor` is the
    survey's constant: 4/80 for ACS and NSSRN, 1/(240 x 0.25) for SIPP."""
    point = weighted_median(values, weights)
    order = np.argsort(values, kind="stable")
    ordered, table = values[order], replicates[order]
    totals = np.cumsum(table, axis=0)
    reps = np.array(
        [
            ordered[
                min(np.searchsorted(totals[:, r], totals[-1, r] / 2), len(ordered) - 1)
            ]
            for r in range(table.shape[1])
        ]
    )
    return point, float((factor * ((reps - point) ** 2).sum()) ** 0.5)


AGE_BANDS = [(18, 21), (22, 24)] + [(low, low + 4) for low in range(25, 65, 5)]


def analyze_acs() -> dict[str, Any]:
    frame = pd.read_pickle(CACHE / "acs2024.pkl")
    earnings = (frame["WAGP"].fillna(0) + frame["SEMP"].fillna(0)) * (
        frame["ADJINC"] / 1e6
    )
    frame = frame.assign(pay=earnings)
    everyone = frame[frame["pay"] > 0]
    full = everyone[(everyone["WKHP"] >= 35) & (everyone["WKWN"] >= 50)]
    rep_cols = [f"PWGTP{i}" for i in range(1, 81)]
    groups = {
        "rn": lambda d: d["OCCP"] == 3255,
        "rnAssociate": lambda d: (d["OCCP"] == 3255) & (d["SCHL"] == 20),
        "rnBachelors": lambda d: (d["OCCP"] == 3255) & (d["SCHL"] == 21),
        "np": lambda d: d["OCCP"] == 3258,
        "crna": lambda d: d["OCCP"] == 3256,
        "electrician": lambda d: d["OCCP"] == 6355,
        "bachelors": lambda d: d["SCHL"] == 21,
        "bachelorsNotRn": lambda d: (d["SCHL"] == 21) & (d["OCCP"] != 3255),
        "highSchool": lambda d: d["SCHL"].isin([16, 17]),
        "all": lambda d: d["SCHL"] > 0,
    }

    def summarize(people: pd.DataFrame) -> dict[str, Any]:
        point, se = replicate_median(
            people["pay"].to_numpy(float),
            people["PWGTP"].to_numpy(float),
            people[rep_cols].to_numpy(float),
            4 / 80,
        )
        return {"median": round(point), "se": round(se), "n": len(people)}

    out: dict[str, Any] = {}
    for name, rule in groups.items():
        people = full[rule(full)]
        prime = people[people["AGEP"].between(25, 64)]
        entry = {"all25to64": summarize(prime), "byAge": {}}
        for low, high in AGE_BANDS:
            band = people[people["AGEP"].between(low, high)]
            if len(band) >= 60:
                entry["byAge"][f"{low}-{high}"] = summarize(band)
        out[name] = entry

    work = {}
    for name in ("rn", "electrician", "all"):
        people = everyone[
            groups[name](everyone)
            & everyone["AGEP"].between(25, 64)
            & everyone["ESR"].isin([1, 2])
        ]
        weights = people["PWGTP"]
        share = lambda mask, w=weights: round(float((w * mask).sum() / w.sum()), 4)  # noqa: E731
        work[name] = {
            "underThirtyFive": share(people["WKHP"] < 35),
            "fortyFivePlus": share(people["WKHP"] >= 45),
            "selfEmployed": share(people["COW"].isin([6, 7])),
        }
    # Average pay of undergraduates aged 18 to 21, counting those who earned nothing.
    students = frame[(frame["SCHG"] == 15) & frame["AGEP"].between(18, 21)]
    student_pay = np.average(students["pay"], weights=students["PWGTP"])
    return {
        "pay": out,
        "work": work,
        "undergraduatePay": {"mean": round(float(student_pay)), "n": len(students)},
    }


def weighted_ols(x: np.ndarray, y: np.ndarray, weights: np.ndarray) -> np.ndarray:
    root = np.sqrt(weights)
    return np.linalg.lstsq(x * root[:, None], y * root, rcond=None)[0]


def analyze_nssrn() -> dict[str, Any]:
    frame = pd.read_pickle(CACHE / "nssrn2022.pkl")
    rep_cols = [f"rkrnwgta{i}" for i in range(1, 81)]
    weight = frame["rkrnwgta"]

    def share(top: pd.Series, bottom: pd.Series) -> dict[str, float]:
        def rate(w: pd.Series) -> float:
            return float((w * (top & bottom)).sum() / (w * bottom).sum())

        point = rate(weight)
        spread = sum((rate(frame[c]) - point) ** 2 for c in rep_cols) * 4 / 80
        return {"share": round(point, 4), "se": round(spread**0.5, 4)}

    was_nurse = frame["empl_20"].isin([1, 2])
    is_nurse = frame["empl_21"].isin([1, 2])
    advanced = (
        (frame["apn_np"] == 1)
        | (frame["apn_na"] == 1)
        | (frame["apn_nm"] == 1)
        | (frame["apn_cns"] == 1)
    )
    pay = pd.to_numeric(frame["pn_earn_puf"], errors="coerce")
    full = is_nurse & (frame["pn_wrk"] == 1) & (pay > 0)
    staff = full & ~advanced

    def pay_of(mask: pd.Series) -> dict[str, Any]:
        point, se = replicate_median(
            pay[mask].to_numpy(float),
            weight[mask].to_numpy(float),
            frame.loc[mask, rep_cols].to_numpy(float),
            4 / 80,
        )
        return {"median": round(point), "se": round(se), "n": int(mask.sum())}

    experience = {
        label: pay_of(staff & (frame["yrsnc_gp_puf"] == code))
        for code, label in enumerate(
            (
                "1-5",
                "6-10",
                "11-15",
                "16-20",
                "21-25",
                "26-30",
                "31-35",
                "36-40",
                "41+",
            ),
            start=1,
        )
    }

    # Degree path, among full-time RNs without advanced credentials whose highest
    # nursing degree is an ADN or BSN. The base group holds only an ADN.
    adn_first = frame["ed_ndtype_puf"] == 2
    bsn_first = frame["ed_ndtype_puf"] == 3
    adn_only = adn_first & (frame["highnurs_puf"] == 2)
    adn_then_bsn = adn_first & (frame["highnurs_puf"] == 3)
    bsn_only = bsn_first & (frame["highnurs_puf"] == 3)
    sample = staff & (adn_only | adn_then_bsn | bsn_only) & (pay >= 20_000)
    people = frame[sample]
    design = pd.concat(
        [
            pd.Series(1.0, index=people.index, name="const"),
            adn_then_bsn[sample].astype(float).rename("adnThenBsn"),
            bsn_only[sample].astype(float).rename("bsnFirst"),
            pd.get_dummies(
                people["state_puf"], prefix="s", drop_first=True, dtype=float
            ),
            pd.get_dummies(
                people["pn_hrs_wrk_puf"], prefix="h", drop_first=True, dtype=float
            ),
            pd.get_dummies(
                people["yrsnc_gp_puf"], prefix="y", drop_first=True, dtype=float
            ),
        ],
        axis=1,
    )
    x, y = design.to_numpy(float), np.log(pay[sample].to_numpy(float))
    point = weighted_ols(x, y, people["rkrnwgta"].to_numpy(float))
    reps = np.array(
        [weighted_ols(x, y, people[c].clip(lower=0).to_numpy(float)) for c in rep_cols]
    )
    errors = np.sqrt(4 / 80 * ((reps - point) ** 2).sum(0))
    names = list(design.columns)
    premium = {
        name: {
            "percent": round(100 * (np.exp(point[names.index(name)]) - 1), 1),
            "se": round(100 * errors[names.index(name)], 1),
        }
        for name in ("adnThenBsn", "bsnFirst")
    }
    return {
        "leftNursingWithinAYear": share(~is_nurse, was_nurse),
        "leftNursingUnder50": share(~is_nurse, was_nurse & (frame["age_gp_puf"] <= 5)),
        "returnedWithinAYear": share(is_nurse, ~was_nurse),
        "partTime": share(frame["empl_21"] == 2, is_nurse),
        "union": share(frame["pn_union"] == 1, is_nurse),
        # Highest degree in any field, full-time RNs outside advanced practice.
        "belowBachelors": share(frame["highedu_puf"] <= 2, staff),
        "aboveBachelors": share(frame["highedu_puf"].between(4, 5), staff),
        "payByExperience": experience,
        "payByTitle": {
            "np": pay_of(full & (frame["pn_title_puf"] == 9)),
            "crna": pay_of(full & (frame["pn_title_puf"] == 6)),
            "staff": pay_of(full & (frame["pn_title_puf"] == 1)),
        },
        "degreePremium": {**premium, "n": int(sample.sum())},
    }


def analyze_sipp(cpi: dict[str, float]) -> dict[str, Any]:
    """Personal net worth at the end of 2022, 2023 and 2024, in December 2024 dollars."""
    parts = []
    for year in (2023, 2024, 2025):
        part = pd.read_pickle(CACHE / f"sipp{year}.pkl")
        part["real"] = part["TNETWORTH"] * cpi["2024-M12"] / cpi[f"{year - 1}-M12"]
        parts.append(part)
    frame = pd.concat(parts, ignore_index=True)
    rep_cols = [f"REPWGT{i}" for i in range(1, 241)]
    occupation = pd.to_numeric(frame["TJB1_OCC"], errors="coerce")
    working = frame["TAGE"].between(25, 64) & occupation.notna()
    groups = {
        "rn": occupation == 3255,
        "electrician": occupation == 6355,
        "bachelors": frame["EEDUC"] == 43,
        "highSchool": frame["EEDUC"] == 39,
        "all": occupation.notna(),
    }
    out = {}
    for name, rule in groups.items():
        people = frame[working & rule & frame["real"].notna()]
        point, se = replicate_median(
            people["real"].to_numpy(float),
            people["WPFINWGT"].to_numpy(float),
            people[rep_cols].fillna(0).to_numpy(float),
            1 / (240 * 0.25),
        )
        out[name] = {
            "median": round(point),
            "se": round(se),
            "records": len(people),
            "people": int(people.groupby(["SSUID", "PNUM", "SPANEL"]).ngroups),
        }
    return out


def yearly_mean(series: dict[str, float], year: int) -> float | None:
    values = [v for k, v in series.items() if k[:4] == str(year) and "M" in k and
              k[-2:] != "13"]  # fmt: skip
    return float(np.mean(values)) if len(values) >= 10 else None


def analyze_bls(bls: dict[str, dict[str, float]]) -> dict[str, Any]:
    ratio = []
    for year in range(1970, 2027):
        top = yearly_mean(bls["constructionHourly"], year)
        bottom = yearly_mean(bls["privateHourly"], year)
        if top and bottom:
            ratio.append({"year": year, "ratio": round(top / bottom, 3)})

    def change(name: str, start: str, end: str) -> float:
        return round(100 * (bls[name][end] / bls[name][start] - 1), 1)

    return {
        "constructionToPrivate": ratio,
        "jobs2007to2011": {
            name: change(name, "2007-M06", "2011-M06")
            for name in ("electricalContractorJobs", "healthCareJobs")
        },
    }


def calculator_pay(
    acs: dict[str, Any], nssrn: dict[str, Any], cpi: dict[str, float]
) -> dict[str, Any]:
    """Median pay by age for the calculator, in 2026 dollars. Associate-degree nurses get
    the bachelor's curve less the degree gap that remains after state, hours and
    experience are held equal, because the raw gap mixes in those differences.

    Curves start where a band holds mostly trained people. Few people have a degree
    before 22, and many electricians under 25 are still apprentices, so the youngest
    bands would understate what someone earns on finishing."""
    before, now = yearly_mean(cpi, 2024), yearly_mean(cpi, 2026)
    assert before and now
    factor = now / before

    def curve(group: str, start: int, scale: float = 1.0) -> list[dict[str, int]]:
        points = []
        for band, cell in acs["pay"][group]["byAge"].items():
            low, high = (int(x) for x in band.split("-"))
            if low < start:
                continue
            pay = round(cell["median"] * factor * scale, -2)
            points.append({"age": (low + high) // 2, "pay": int(pay)})
        return points

    premium = nssrn["degreePremium"]["adnThenBsn"]["percent"] / 100
    return {
        "priceFactor": round(factor, 4),
        "rnBachelors": curve("rnBachelors", 22),
        "rnAssociate": curve("rnBachelors", 22, 1 / (1 + premium)),
        "electrician": curve("electrician", 25),
        "bachelorsNotRn": curve("bachelorsNotRn", 22),
        "highSchool": curve("highSchool", 18),
        # Full-time electricians aged 18 to 21, most of them still training.
        "apprentice": curve("electrician", 18)[0]["pay"],
        "undergraduate": int(round(acs["undergraduatePay"]["mean"] * factor, -2)),
    }


def analyze() -> dict[str, Any]:
    bls = json.loads((CACHE / "bls.json").read_text())
    acs, nssrn = analyze_acs(), analyze_nssrn()
    return {
        "asOf": "2026-12-28",
        "calculatorPay": calculator_pay(acs, nssrn, bls["cpi"]),
        "cps": analyze_cps(),
        "acs2024": acs,
        "nssrn2022": nssrn,
        "sipp": analyze_sipp(bls["cpi"]),
        "bls": analyze_bls(bls),
    }


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "fetch":
        fetch_nssrn()
        fetch_cps()
        fetch_morg()
        fetch_acs()
        fetch_sipp()
        fetch_bls()
    elif command == "analyze":
        result: dict[str, Any] = analyze()
        OUT_PATH.write_text(json.dumps(result, indent=2) + "\n")
        print("wrote", OUT_PATH.relative_to(HERE))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
