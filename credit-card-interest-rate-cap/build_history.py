"""Quarterly fed funds, card charge-off and card APR history from Fed bulk files.

Download and unzip the three Federal Reserve Data Download Program releases:

    for r in G19 CHGDEL H15; do
      curl -sL -o $r.zip "https://www.federalreserve.gov/datadownload/Output.aspx?rel=$r&filetype=zip"
    done
    unzip -d DL/g19_unz G19.zip; unzip -d DL/CHGDEL_unz CHGDEL.zip; unzip -d DL/H15_unz H15.zip

then run `python3 build_history.py DL OUT`. It writes four CSVs and
history_combined_quarterly.csv, which is committed here as
data/fed_history_quarterly.csv. Series: G.19 RIFSPBCICCI_N.M (FRED
TERMCBCCINTNS), CHGDEL STFBQCCC%STFBAILCC_MA.Q (FRED CORCCACBS, all banks,
seasonally adjusted), H.15 RIFSPFF_N.M (FRED FEDFUNDS) and RIFSPBLP_N.M (prime).
"""

import csv
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict, defaultdict

dl, out = sys.argv[1], sys.argv[2]


def local(t):
    return t.split("}", 1)[-1]


def load(path, names):
    res = {n: [] for n in names}
    for _ev, el in ET.iterparse(path, events=("end",)):
        if local(el.tag) == "Series":
            nm = el.attrib.get("SERIES_NAME")
            if nm in res:
                for ch in el:
                    if local(ch.tag) == "Obs":
                        v = ch.attrib.get("OBS_VALUE")
                        st = ch.attrib.get("OBS_STATUS")
                        if v is None or v == "-9999" or st == "ND":
                            continue
                        res[nm].append((ch.attrib["TIME_PERIOD"], float(v)))
            el.clear()
    return res


g19 = load(f"{dl}/g19_unz/G19_data.xml", ["RIFSPBCICCI_N.M", "RIFSPBCICC_N.M"])
chg = load(
    f"{dl}/CHGDEL_unz/CHGDEL_data.xml",
    [
        "STFBQCCC%STFBAILCC_MA.Q",
        "STFBQCCC%STFBAILCC_MA_N.Q",
        "STFBQCCC%STFBAILCC_XS1A2_MA.Q",
        "STFBQCCC%STFBAILCC_XS3A4_MA.Q",
    ],
)
h15 = load(f"{dl}/H15_unz/H15_data.xml", ["RIFSPFF_N.M", "RIFSPBLP_N.M"])


def q_of(date):
    y, m = int(date[:4]), int(date[5:7])
    return y, (m - 1) // 3 + 1


def qlabel(y, q):
    return f"{y}Q{q}"


def qstart(y, q):
    return f"{y}-{(q - 1) * 3 + 1:02d}-01"


# 1) card rates (G.19; FRED TERMCBCCINTNS / TERMCBCCALLNS). One obs per quarter (Feb/May/Aug/Nov).
rows = OrderedDict()
for nm, col in [
    ("RIFSPBCICCI_N.M", "termcbccintns_assessed_interest_pct"),
    ("RIFSPBCICC_N.M", "termcbccallns_all_accounts_pct"),
]:
    for d, v in g19[nm]:
        y, q = q_of(d)
        r = rows.setdefault(
            (y, q),
            {
                "quarter": qlabel(y, q),
                "fred_date": d[:7] + "-01",
                "g19_obs_month": d[:7],
            },
        )
        r[col] = v
with open(f"{out}/history_card_rates_quarterly.csv", "w", newline="") as f:
    w = csv.DictWriter(
        f,
        fieldnames=[
            "quarter",
            "fred_date",
            "g19_obs_month",
            "termcbccintns_assessed_interest_pct",
            "termcbccallns_all_accounts_pct",
        ],
    )
    w.writeheader()
    [w.writerow(rows[k]) for k in sorted(rows)]
card = rows

# 2) charge-offs (CHGDEL; FRED CORCCACBS = all banks SA)
rows = OrderedDict()
cols = [
    ("STFBQCCC%STFBAILCC_MA.Q", "corccacbs_all_banks_sa_pct"),
    ("STFBQCCC%STFBAILCC_MA_N.Q", "all_banks_nsa_pct"),
    ("STFBQCCC%STFBAILCC_XS1A2_MA.Q", "top100_banks_sa_pct"),
    ("STFBQCCC%STFBAILCC_XS3A4_MA.Q", "other_banks_sa_pct"),
]
for nm, col in cols:
    for d, v in chg[nm]:
        y, q = q_of(d)
        r = rows.setdefault(
            (y, q), {"quarter": qlabel(y, q), "fred_date": qstart(y, q)}
        )
        r[col] = v
with open(f"{out}/history_chargeoff_quarterly.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["quarter", "fred_date"] + [c for _, c in cols])
    w.writeheader()
    [w.writerow(rows[k]) for k in sorted(rows)]
chgrows = rows


# 3) fed funds (FEDFUNDS) and prime (MPRIME, monthly avg of DPRIME) -> quarterly and annual averages, 1985+
def agg(series, keyf, start=1985):
    acc = defaultdict(list)
    for d, v in series:
        if int(d[:4]) < start:
            continue
        acc[keyf(d)].append(v)
    return acc


ffq = agg(h15["RIFSPFF_N.M"], q_of)
prq = agg(h15["RIFSPBLP_N.M"], q_of)
ffa = agg(h15["RIFSPFF_N.M"], lambda d: int(d[:4]))
pra = agg(h15["RIFSPBLP_N.M"], lambda d: int(d[:4]))
with open(f"{out}/history_fedfunds_prime_quarterly.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        ["quarter", "fred_date", "fedfunds_qavg_pct", "prime_qavg_pct", "months_in_avg"]
    )
    for k in sorted(set(ffq) | set(prq)):
        n = min(len(ffq.get(k, [])), len(prq.get(k, [])))
        w.writerow(
            [
                qlabel(*k),
                qstart(*k),
                round(sum(ffq[k]) / len(ffq[k]), 4),
                round(sum(prq[k]) / len(prq[k]), 4),
                n,
            ]
        )
with open(f"{out}/history_fedfunds_prime_annual.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        ["year", "fedfunds_annual_avg_pct", "prime_annual_avg_pct", "months_in_avg"]
    )
    for y in sorted(set(ffa) | set(pra)):
        w.writerow(
            [
                y,
                round(sum(ffa[y]) / len(ffa[y]), 4),
                round(sum(pra[y]) / len(pra[y]), 4),
                min(len(ffa[y]), len(pra[y])),
            ]
        )

# 4) combined quarterly, 1985Q1+, for one chart
with open(f"{out}/history_combined_quarterly.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "quarter",
            "quarter_start",
            "card_rate_assessed_interest_pct",
            "card_rate_all_accounts_pct",
            "chargeoff_rate_sa_pct",
            "fedfunds_qavg_pct",
            "prime_qavg_pct",
            "derived_card_assessed_minus_prime_pp",
        ]
    )
    keys = sorted(k for k in set(chgrows) | set(ffq) | set(card) if k[0] >= 1985)
    for k in keys:
        c = card.get(k, {})
        g = chgrows.get(k, {})
        ff = round(sum(ffq[k]) / len(ffq[k]), 4) if k in ffq else ""
        pr = round(sum(prq[k]) / len(prq[k]), 4) if k in prq else ""
        ci = c.get("termcbccintns_assessed_interest_pct", "")
        sp = round(ci - pr, 4) if ci != "" and pr != "" else ""
        w.writerow(
            [
                qlabel(*k),
                qstart(*k),
                ci,
                c.get("termcbccallns_all_accounts_pct", ""),
                g.get("corccacbs_all_banks_sa_pct", ""),
                ff,
                pr,
                sp,
            ]
        )
print("ok")
