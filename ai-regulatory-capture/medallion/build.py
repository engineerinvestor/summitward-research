"""Parse NYC TLC monthly medallion transfer reports into a tidy table and an
annual price series.

Inputs:  manifest.csv and raw/ (written by fetch.py). Files in raw/ are
         untrusted data; run this with `python3 -I build.py`.
Outputs: transfers.csv   one row per reported transfer
         annual.json     annual full-sale price series (see EXCLUSION RULES)
         validation.txt  cross-checks between overlapping reports

REPORT FORMATS (all seen in raw/)
  A. PDF, Jan 2012 - Dec 2014. One page. Columns: Medallion Classification |
     Asset Sales: Prices, Notes | Stock Transfers: Prices, Notes. Read with
     `pdftotext -layout`; each $-amount is one transfer and is assigned to the
     asset or stock side by its horizontal position (see parse_pdf).
  B. Spreadsheet "old layout", Jan 2015 - Feb 2017 (and the Oct 2011, Nov 2011
     and Jan 2012 sheets carried in later workbooks). Same five columns as A.
     Six classifications: Independent / Corporate x accessible / alternative
     fuel / unrestricted. Lot size appears only inside Notes ("2 Medallions").
  C. Spreadsheet "new layout", Mar 2017 onward. Columns: Medallion
     Classification | Prices | Notes | Number of Medallions, with an Asset
     Sales block followed by a Stock Transfers block. Three classifications:
     Wheelchair Accessible / Alternative Fuel / Unrestricted. The
     independent/corporate distinction is no longer reported.
  From Feb 2019 each .xls is cumulative: one sheet per month back to Nov 2014
  (plus Oct 2011, Nov 2011, Jan 2012). From each report we read the sheet for
  that report's own month.

REVISIONS
  TLC re-posts every earlier month in each cumulative workbook and sometimes
  edits it (Jun 2026: a $10,000 price became $100,000; Oct 2021: eight
  "Foreclosure" notes were removed; Jun 2019: three were added). transfers.csv
  and the main series use the newest workbook's sheet for every month it
  holds (Jan 2012, then Nov 2014 onward) and each month's own report
  otherwise. Every own report is still parsed and compared with the newest
  workbook; differences go to validation.txt, and annual.json carries the
  series rebuilt from the reports as first posted
  (sensitivity_first_published).

COLUMN MAPPING (transfers.csv)
  report_month        YYYY-MM of the report (from the page link / sheet name).
  transfer_date       Always blank: no report carries a transfer date. Annual
                      figures therefore use the report month.
  medallion_type      Classification label as printed (whitespace collapsed),
                      e.g. "Independent unrestricted", "Corporate accessible",
                      "Wheelchair Accessible", "Unrestricted". A label applies
                      to its row and every following row until the next label.
  price_total         Price cell, dollars. For multi-medallion lots this is
                      the price of the whole lot (e.g. Apr 2014 "Corporate
                      unrestricted $3,900,000 3 MEDALLIONS").
  n_medallions        Format C: "Number of Medallions" column. Formats A/B:
                      the count in Notes ("2 medallions", "3 MEDS", "2 Med",
                      "5 medallons"). No count given: 1 for Independent and
                      format C rows; blank for Corporate rows, whose lots are
                      usually pairs but not always (Jul 2014 lists
                      "1 MEDALLION (FAMILY)").
  price_per_medallion price_total / n_medallions (blank if n is blank).
  transfer_category   Derived from sale_type, notes and price by
                      categorize(); one of the values listed below. The
                      reports themselves give only the block (asset sale or
                      stock transfer) and a free-text note.
  Extra columns:
  medallion_class     "individual" if the label starts with Independent,
                      "corporate" if it starts with Corporate, "merged" for
                      format C labels.
  sale_type           "asset sale" or "stock transfer": the report block the
                      price sits in, as given.
  notes               Notes cell as given. Numeric notes (format B/C cells
                      formatted as percent, e.g. 0.5) are written as "50%".
  n_medallions_source "column", "notes", "default" (1 assumed) or "unknown".
  source_file, source_sheet, source_row   Provenance (row is 0-based in the
                      sheet, or the line number in pdftotext output).

EXCLUSION RULES (transfer_category; only "full_sale" enters the main series)
  Checked in this order; the first match wins.
  1. stock_transfer   Any row in the Stock Transfers block. These move shares
                      of a corporation that owns medallions, often a fraction
                      of the shares, so the price is not a medallion price.
  2. foreclosure      Notes contain "foreclos" (also catches "Foreclosue").
  3. bankruptcy       Notes contain "bankrupt".
  4. estate           Notes contain "estate".
  5. family           Notes contain "family".
  6. divorce          Notes contain "divorce".
  7. partial_interest Notes give a share below 100% ("50%", "50 percent",
                      "1 per cent", "SELLING 10%", "Half interest", "quarter
                      interest", "33.3%").
  8. restructuring    Notes describe an owner-entity change rather than a
                      sale: "Individual to LLC/Corp/Partnership", "Ind to
                      ...", "IND TO CORP", "FORMING CORP/PARTNERSHIP",
                      "Partnership Split", "Partnership to LLC",
                      "Partnership", "Name Change", "LLC".
  9. other_noted      Any other non-empty note after medallion counts are
                      removed. Seen: "DOF WAIVER" (6), "Conditional Sale -
                      2 Med" (1). Excluded because the note marks the
                      transfer as something other than a plain sale.
  10. zero_price      Price is $0.
  11. unknown_lot_size Corporate asset sale with no medallion count, so no
                      per-medallion price (3 rows, Jun 2014).
  12. nominal_price   Price per medallion below NOMINAL_FLOOR ($10,000).
                      Catches unlabelled token amounts such as $8,000 in
                      Mar 2013.
  13. full_sale       Asset sale, no qualifying note, price per medallion at
                      or above the floor.
  A medallion count in Notes ("2 Medallions") is not a qualifier; it is read
  into n_medallions and removed before rules 2-9 are checked.

  Known limit: some unlabelled asset sales are far below the month's other
  prices (Jan 2012 $446,636.67 vs ~$700,000; Mar 2013 $111,536.75 vs
  ~$900,000). Their cents suggest loan-balance or partial-interest amounts,
  but the report does not say so, so they stay in as full sales. The median
  is insensitive to them; the 25th percentile is not, in thin years.

ANNUAL SERIES (annual.json)
  Grouped by the report month's calendar year. Statistics are over
  price_per_medallion of full_sale rows, one observation per reported sale
  (a two-medallion lot counts once). Percentiles use linear interpolation
  (pandas quantile default). Years with missing months are flagged.
  Series written:
    all_full_sales            main series, every medallion type.
    by_class                  individual vs corporate full sales, only for
                              months in formats A/B (Jan 2012 - Feb 2017);
                              the reports stop distinguishing them in Mar 2017.
    sensitivity_incl_distressed  full sales plus foreclosure and bankruptcy
                              asset sales at or above the floor; from 2018 on
                              these are 44% to 83% of priced asset sales.
    sensitivity_first_published  main series from the reports as first posted.
    summary                   peak year, latest complete year, % change.
"""

import csv
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
NOMINAL_FLOOR = 10_000  # dollars per medallion; rule 12
PDFTOTEXT = shutil.which("pdftotext") or "/opt/homebrew/bin/pdftotext"

MONTHS = [
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
]
MON3 = {m[:3]: i + 1 for i, m in enumerate(MONTHS)}

# Classification labels, case-insensitive. Format A/B labels first so that
# "Independent unrestricted" is not read as the bare format C "Unrestricted".
LABEL_RE = re.compile(
    r"^\s*((?:independent|corporate)\s+(?:accessible|alternative\s+fuel|"
    r"unrestricted)|wheelchair\s+accessible|alternative\s+fuel|unrestricted)\b",
    re.I,
)
COUNT_RE = re.compile(
    r"(\d+)\s*(?:medallions?|medallons|meds?)\b\.?", re.I
)
PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per\s*cent|percent)", re.I)
RESTRUCTURE_RE = re.compile(
    r"individual\s+to|indivdual\s+to|\bind\.?\s+to\b|forming|form\s+corp|"
    r"partnership|parntership|parnterhip|name\s+change|\bllc\b|\bcorp\b",
    re.I,
)


# --------------------------------------------------------------------------
# Notes handling
# --------------------------------------------------------------------------
def note_text(v):
    """Notes cell -> string. Numeric notes are percent-formatted cells."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    if isinstance(v, (int, float)):
        if 0 < v <= 1:
            pct = round(v * 100, 2)
            return f"{pct:g}%"
        return f"{v:g}"
    return re.sub(r"\s+", " ", str(v)).strip()


def count_from_notes(notes):
    m = COUNT_RE.search(notes)
    return int(m.group(1)) if m else None


def categorize(sale_type, notes, price_total, price_per):
    """Return transfer_category; see EXCLUSION RULES in the module docstring."""
    if sale_type == "stock transfer":
        return "stock_transfer"
    n = notes.lower()
    if "foreclos" in n:
        return "foreclosure"
    if "bankrupt" in n:
        return "bankruptcy"
    if "estate" in n:
        return "estate"
    if "family" in n:
        return "family"
    if "divorce" in n:
        return "divorce"
    pcts = [float(p) for p in PCT_RE.findall(notes)]
    if any(p < 100 for p in pcts) or re.search(r"half|quarter", n):
        return "partial_interest"
    if RESTRUCTURE_RE.search(notes):
        return "restructuring"
    rest = COUNT_RE.sub("", notes)
    rest = re.sub(r"[\s,\-–()]+", "", rest)
    if rest:
        return "other_noted"
    if price_total == 0:
        return "zero_price"
    if price_per is None:
        return "unknown_lot_size"
    if price_per < NOMINAL_FLOOR:
        return "nominal_price"
    return "full_sale"


def medallion_class(label):
    low = label.lower()
    if low.startswith("independent"):
        return "individual"
    if low.startswith("corporate"):
        return "corporate"
    return "merged"


def make_row(ym, label, sale_type, price, notes, n_col, src, sheet, row):
    if n_col is not None:
        n, n_src = int(n_col), "column"
    elif count_from_notes(notes):
        n, n_src = count_from_notes(notes), "notes"
    elif medallion_class(label) == "corporate":
        # Corporate (minifleet) medallions usually change hands in pairs but
        # not always (Jul 2014 lists "1 MEDALLION (FAMILY)"), so an uncounted
        # Corporate lot has an unknown per-medallion price.
        n, n_src = None, "unknown"
    else:
        n, n_src = 1, "default"
    per = price / n if n else None
    return {
        "report_month": ym,
        "transfer_date": "",
        "medallion_type": label,
        "price_total": round(price, 2),
        "n_medallions": n,
        "price_per_medallion": round(per, 2) if per is not None else None,
        "transfer_category": categorize(sale_type, notes, price, per),
        "medallion_class": medallion_class(label),
        "sale_type": sale_type,
        "notes": notes,
        "n_medallions_source": n_src,
        "source_file": src,
        "source_sheet": sheet,
        "source_row": row,
    }


# --------------------------------------------------------------------------
# Format A: PDF
# --------------------------------------------------------------------------
DOLLAR_RE = re.compile(r"\$\s?[\d,]+(?:\.\d{1,2})?")


def parse_pdf(path, ym):
    """Parse one PDF report via pdftotext -layout.

    Column geometry comes from the header line that contains "Prices" twice
    and "Notes" twice. The boundary between the asset and stock sides is the
    midpoint between the end of the asset "Notes" header and the start of the
    stock "Prices" header; a token whose centre lies left of it is on the
    asset side. Each $-amount is one transfer. A note on the same line and
    side attaches to that amount; a note on a line with no amount on its side
    is appended to the previous transfer on that side (wrapped text).
    """
    txt = subprocess.run(
        [PDFTOTEXT, "-layout", str(path), "-"],
        check=True, capture_output=True, text=True,
    ).stdout
    lines = txt.splitlines()
    hdr = None
    for i, ln in enumerate(lines):
        if len(re.findall(r"Prices", ln)) == 2 and len(re.findall(r"Notes", ln)) == 2:
            hdr = i
            break
    if hdr is None:
        raise ValueError("header line with two Prices/Notes not found")
    h = lines[hdr]
    notes_pos = [m.start() for m in re.finditer(r"Notes", h)]
    prices_pos = [m.start() for m in re.finditer(r"Prices", h)]
    boundary = ((notes_pos[0] + len("Notes")) + prices_pos[1]) / 2

    rows, warnings = [], []
    label = None
    last = {"asset sale": None, "stock transfer": None}
    spans = {"asset sale": [], "stock transfer": []}
    for i in range(hdr + 1, len(lines)):
        ln = lines[i].replace("\f", "")
        m = LABEL_RE.match(ln)
        if m:
            label = re.sub(r"\s+", " ", m.group(1)).strip()
            ln = ln[: m.start(1)] + " " * len(m.group(1)) + ln[m.end(1):]
        side_price = {}
        for d in DOLLAR_RE.finditer(ln):
            centre = (d.start() + d.end()) / 2
            side = "asset sale" if centre < boundary else "stock transfer"
            spans[side].append((d.start(), d.end()))
            if side in side_price:
                warnings.append(f"{ym} line {i}: two prices on {side} side")
            val = float(re.sub(r"[$,\s]", "", d.group()))
            side_price[side] = val
        blank = DOLLAR_RE.sub(lambda d: " " * len(d.group()), ln)
        blank = re.sub(r"N/A", "   ", blank)
        side_notes = {"asset sale": [], "stock transfer": []}
        for c in re.finditer(r"\S+(?: \S+)*", blank):
            centre = (c.start() + c.end()) / 2
            side = "asset sale" if centre < boundary else "stock transfer"
            side_notes[side].append(c.group())
        for side in ("asset sale", "stock transfer"):
            note = " ".join(side_notes[side]).strip()
            if side in side_price:
                if label is None:
                    warnings.append(f"{ym} line {i}: price before any label")
                    continue
                r = make_row(ym, label, side, side_price[side], note, None,
                             path.name, "", i)
                rows.append(r)
                last[side] = r
            elif note:
                prev = last[side]
                if prev is None:
                    warnings.append(f"{ym} line {i}: orphan note {note!r}")
                    continue
                merged = (prev["notes"] + " " + note).strip()
                warnings.append(
                    f"{ym} line {i}: appended wrapped note {note!r} to "
                    f"{prev['price_total']}"
                )
                fresh = make_row(ym, prev["medallion_type"], side,
                                 prev["price_total"], merged, None,
                                 path.name, "", prev["source_row"])
                prev.update(fresh)
    # Geometry check: every asset-side amount must end left of where every
    # stock-side amount starts; otherwise the side assignment is suspect.
    a, b = spans["asset sale"], spans["stock transfer"]
    if a and b and max(e for _, e in a) >= min(st for st, _ in b):
        warnings.append(f"{ym}: asset and stock price columns overlap")
    return rows, warnings


# --------------------------------------------------------------------------
# Formats B and C: spreadsheets
# --------------------------------------------------------------------------
def sheet_month(name):
    m = re.match(r"\s*([A-Za-z]+)\s+(\d{4})", name)
    if not m:
        return None
    mon = MON3.get(m.group(1)[:3].lower())
    return (int(m.group(2)), mon) if mon else None


def pick_sheet(path, year, month):
    engine = "openpyxl" if path.suffix == ".xlsx" else "xlrd"
    xf = pd.ExcelFile(path, engine=engine)
    names = xf.sheet_names
    hits = [n for n in names if sheet_month(n) == (year, month)]
    if len(hits) == 1:
        return xf, hits[0]
    if len(names) == 1:
        return xf, names[0]
    raise ValueError(f"no unique sheet for {year}-{month:02d} in {names}")


def cell_price(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s or s.upper() == "N/A":
        return None
    s2 = re.sub(r"[$,\s]", "", s)
    try:
        return float(s2)
    except ValueError:
        return "BAD:" + s


def is_blank(v):
    return v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == ""


def parse_sheet(df, ym, src, sheet):
    """Parse one monthly sheet (format B or C)."""
    rows, warnings = [], []
    hdr = None
    for i in range(min(len(df), 10)):
        vals = [str(v).strip() for v in df.iloc[i].tolist()]
        if "Prices" in vals:
            hdr = i
            break
    if hdr is None:
        raise ValueError("no header row with Prices")
    hv = [str(v).strip() for v in df.iloc[hdr].tolist()]
    price_cols = [j for j, v in enumerate(hv) if v == "Prices"]
    note_cols = [j for j, v in enumerate(hv) if v == "Notes"]
    count_col = next((j for j, v in enumerate(hv)
                      if v.lower().startswith("number of medallions")), None)

    if len(price_cols) == 2:  # format B: asset and stock side by side
        sides = [("asset sale", price_cols[0], note_cols[0], None),
                 ("stock transfer", price_cols[1], note_cols[1], None)]
        layout = "B"
    elif len(price_cols) == 1 and count_col is not None:  # format C
        sides = [("asset sale", price_cols[0], note_cols[0], count_col)]
        layout = "C"
    else:
        raise ValueError(f"unrecognised header {hv}")

    label = None
    block = "asset sale"
    for i in range(hdr + 1, len(df)):
        vals = df.iloc[i].tolist()
        texts = [str(v).strip() for v in vals if not is_blank(v)]
        if layout == "C" and any(t == "Stock Transfers" for t in texts):
            block = "stock transfer"
            continue
        c0 = vals[0]
        if not is_blank(c0):
            s0 = re.sub(r"\s+", " ", str(c0)).strip()
            if LABEL_RE.match(s0):
                label = s0
            elif s0 not in ("Medallion Classification",):
                warnings.append(f"{ym} {sheet} row {i}: unknown label {s0!r}")
        if any(t == "Prices" for t in texts):
            continue  # repeated header row (stock block in format C)
        for side, pc, nc, cc in sides:
            if pc >= len(vals):
                continue
            price = cell_price(vals[pc])
            notes = note_text(vals[nc]) if nc < len(vals) else ""
            if notes in ("Notes",):
                notes = ""
            if price is None:
                if notes:
                    warnings.append(
                        f"{ym} {sheet} row {i}: note without price {notes!r}")
                continue
            if isinstance(price, str):
                warnings.append(f"{ym} {sheet} row {i}: unparsed price {price}")
                continue
            if label is None:
                warnings.append(f"{ym} {sheet} row {i}: price before label")
                continue
            n_col = None
            if cc is not None and cc < len(vals) and not is_blank(vals[cc]):
                try:
                    n_col = int(float(vals[cc]))
                except ValueError:
                    warnings.append(
                        f"{ym} {sheet} row {i}: bad count {vals[cc]!r}")
            sale_type = block if layout == "C" else side
            rows.append(make_row(ym, label, sale_type, price, notes, n_col,
                                 src, sheet, i))
    return rows, warnings, layout


def parse_report(path, year, month):
    ym = f"{year}-{month:02d}"
    if path.suffix == ".pdf":
        rows, warns = parse_pdf(path, ym)
        return rows, warns, "A"
    xf, sheet = pick_sheet(path, year, month)
    df = xf.parse(sheet, header=None)
    return parse_sheet(df, ym, path.name, sheet)


# --------------------------------------------------------------------------
# Annual statistics
# --------------------------------------------------------------------------
def stats(s):
    s = s.dropna()
    if s.empty:
        return {"median": None, "n": 0, "p25": None, "p75": None}
    return {
        "median": round(float(s.median()), 2),
        "n": int(s.size),
        "p25": round(float(s.quantile(0.25)), 2),
        "p75": round(float(s.quantile(0.75)), 2),
    }


def annual(df, months_by_year, mask):
    out = []
    sub = df[mask]
    for y in sorted(months_by_year):
        rec = {"year": y}
        rec.update(stats(sub.loc[sub["year"] == y, "price_per_medallion"]))
        rec["months_parsed"] = months_by_year[y]
        rec["partial_year"] = months_by_year[y] < 12
        out.append(rec)
    return out


# --------------------------------------------------------------------------
# Cross-checks and revision handling
# --------------------------------------------------------------------------
def signature(rows):
    return Counter((r["sale_type"], r["price_total"], r["transfer_category"])
                   for r in rows)


def newest_workbook(manifest_rows):
    """Parse every monthly sheet of the newest cumulative .xls workbook."""
    newest = max((r for r in manifest_rows if r["type"] == "xls"),
                 key=lambda r: (int(r["report_year"]), int(r["report_month"])))
    path = RAW / newest["local_file"]
    xf = pd.ExcelFile(path, engine="xlrd")
    sheets, log = {}, []
    for name in xf.sheet_names:
        ym_t = sheet_month(name)
        if not ym_t:
            log.append(f"{path.name}: sheet {name!r} has no month; skipped")
            continue
        ym = f"{ym_t[0]}-{ym_t[1]:02d}"
        try:
            rows, warns, layout = parse_sheet(xf.parse(name, header=None), ym,
                                              path.name, name)
        except ValueError as e:
            log.append(f"{path.name}: sheet {name!r} unparsed ({e})")
            continue
        sheets[ym] = (rows, layout)
        log.extend(warns)
    return path.name, sheets, log


# --------------------------------------------------------------------------
def main():
    with open(HERE / "manifest.csv", newline="") as f:
        manifest = list(csv.DictReader(f))
    log, own, own_layout, failed = [], {}, {}, []
    listed = []
    for m in manifest:
        y, mo = int(m["report_year"]), int(m["report_month"])
        ym = f"{y}-{mo:02d}"
        listed.append(ym)
        if not m["local_file"]:
            continue
        try:
            rows, warns, layout = parse_report(RAW / m["local_file"], y, mo)
        except Exception as e:  # report and continue
            failed.append(f"{ym}: parse error in {m['local_file']}: {e}")
            continue
        if not rows:
            failed.append(f"{ym}: {m['local_file']} parsed but has no rows")
            continue
        own[ym], own_layout[ym] = rows, layout
        log.extend(warns)

    # Revisions: TLC re-posts every earlier month in each cumulative
    # workbook. The newest workbook's sheet for a month is used when it
    # exists (it carries later corrections, e.g. Jun 2026 $10,000 revised to
    # $100,000); otherwise the month's own report. Every own report is still
    # parsed and compared against the newest workbook below.
    wb_name, wb, wb_log = newest_workbook(manifest)
    log.extend(wb_log)
    primary, layouts, source = {}, {}, {}
    for ym in listed:
        if ym in wb:
            primary[ym], layouts[ym] = wb[ym]
            source[ym] = "newest workbook"
        elif ym in own:
            primary[ym], layouts[ym] = own[ym], own_layout[ym]
            source[ym] = "own report"
    missing = [ym for ym in listed if ym not in primary]
    for ym in missing:
        st = next(m["status"] for m in manifest
                  if f"{int(m['report_year'])}-{int(m['report_month']):02d}" == ym)
        failed.append(f"{ym}: no data ({st}; not in {wb_name} either)")
    extra = sorted(set(wb) - set(listed))
    if extra:
        log.append(f"{wb_name} also holds {extra}; outside the page's "
                   f"listed months, not used")

    exact, diffs = 0, []
    for ym in sorted(set(own) & set(wb)):
        a, b = signature(own[ym]), signature(wb[ym][0])
        if a == b:
            exact += 1
            continue
        diffs.append(
            f"{ym}: own report {sum(a.values())} rows, {wb_name} "
            f"{sum(b.values())} rows; only in own report {dict(a - b)}; only "
            f"in {wb_name} {dict(b - a)}"
        )
    pdf_checked = sorted(ym for ym in set(own) & set(wb)
                         if own_layout[ym] == "A")

    all_rows = [r for ym in listed if ym in primary for r in primary[ym]]
    df = pd.DataFrame(all_rows)
    df["n_medallions"] = df["n_medallions"].astype("Int64")
    df.to_csv(HERE / "transfers.csv", index=False)
    df["year"] = df["report_month"].str[:4].astype(int)
    months_by_year = Counter(int(ym[:4]) for ym in primary)

    full = df["transfer_category"] == "full_sale"
    distressed = (
        (df["sale_type"] == "asset sale")
        & df["transfer_category"].isin(["full_sale", "foreclosure", "bankruptcy"])
        & (df["price_per_medallion"] >= NOMINAL_FLOOR)
    )
    split_months = Counter(int(ym[:4]) for ym, lay in layouts.items()
                           if lay in ("A", "B"))
    out = {
        "source": "NYC Taxi & Limousine Commission monthly medallion transfer "
                  "reports, https://www.nyc.gov/site/tlc/businesses/"
                  "medallion-transfers.page",
        "unit": "US dollars per medallion, nominal",
        "year_basis": "report month (reports carry no transfer dates)",
        "statistic": "median and 25th/75th percentiles (linear interpolation) "
                     "of price_per_medallion over full_sale rows; n = number "
                     "of reported sales (a multi-medallion lot counts once)",
        "nominal_floor_per_medallion": NOMINAL_FLOOR,
        "months_missing": failed,
        "all_full_sales": annual(df, months_by_year, full),
        "by_class": {
            "note": "Reports distinguish independent (individual) from "
                    "corporate (minifleet) medallions only through Feb 2017. "
                    "From Mar 2017 they report Wheelchair Accessible / "
                    "Alternative Fuel / Unrestricted with a lot-size column, "
                    "so no consistent split exists after Feb 2017. 2017 "
                    "covers Jan-Feb only.",
            "individual": annual(
                df, split_months, full & (df["medallion_class"] == "individual")),
            "corporate": annual(
                df, split_months, full & (df["medallion_class"] == "corporate")),
        },
        "sensitivity_incl_distressed": {
            "note": "Asset sales at or above the floor whose note is blank, "
                    "Foreclosure or Bankruptcy (distressed sales are most of "
                    "the market from 2017 on).",
            "series": annual(df, months_by_year, distressed),
        },
    }
    # Same main series built from each month's report as first posted.
    fp_rows = [r for ym in listed for r in (own.get(ym) or
                                            (wb[ym][0] if ym in wb else []))]
    fp = pd.DataFrame(fp_rows)
    fp["year"] = fp["report_month"].str[:4].astype(int)
    out["sensitivity_first_published"] = {
        "note": "all_full_sales rules applied to each month's report as "
                "first posted instead of the newest workbook's revision.",
        "series": annual(fp, months_by_year,
                         fp["transfer_category"] == "full_sale"),
    }
    whole = [r for r in out["all_full_sales"]
             if not r["partial_year"] and r["median"] is not None]
    peak = max(whole, key=lambda r: r["median"])
    latest = max(whole, key=lambda r: r["year"])
    out["summary"] = {
        "coverage": f"{min(primary)} to {max(primary)}",
        "peak_year": peak["year"],
        "peak_median": peak["median"],
        "latest_full_year": latest["year"],
        "latest_median": latest["median"],
        "pct_change_peak_to_latest": round(
            100 * (latest["median"] / peak["median"] - 1), 1),
    }
    with open(HERE / "annual.json", "w") as f:
        json.dump(out, f, indent=2)

    cats = df.groupby(["transfer_category"]).size().to_dict()
    src_n = Counter(source.values())
    apr14 = df[(df.report_month == "2014-04")
               & (df.medallion_type.str.lower() == "independent unrestricted")
               & full]["price_per_medallion"].tolist()
    head = [
        f"months with data: {len(primary)} of {len(listed)} listed; "
        f"rows: {len(df)}",
        f"row source by month: {dict(src_n)}",
        f"report layouts used: {dict(Counter(layouts.values()))}",
        f"categories: {cats}",
        "months with no data: " + ("; ".join(failed) or "none"),
        f"own report vs {wb_name}, compared on (sale_type, price_total, "
        f"transfer_category): {exact} months identical, {len(diffs)} differ",
        *diffs,
        f"PDF months checked against {wb_name}: {pdf_checked}",
        f"spot-check 2014-04 independent unrestricted full sales: {apr14}",
        "--- parser warnings ---",
    ]
    (HERE / "validation.txt").write_text("\n".join(head + log) + "\n")
    print("\n".join(head[:8 + len(diffs)]))
    for r in out["all_full_sales"]:
        print(r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
