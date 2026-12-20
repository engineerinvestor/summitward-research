"""Download every NYC TLC monthly medallion transfer report into raw/.

Source page: https://www.nyc.gov/site/tlc/businesses/medallion-transfers.page

The page lists one paragraph of month links per year (2012 onward). Files are
PDFs for 2012-2014, .xlsx for 2015-2018 (and January 2019), .xls after. File
names are inconsistent in case and separators, so hrefs are scraped from the
page rather than built from a pattern.

Known defects on the page as of 2026-12-20, handled below:
  * 2016 Feb has no href and 2016 Mar has a broken href ("February href=").
  * 2020 Apr and May link to the medallion-transfers disclaimer PDF (COVID
    shutdown; no report posted). Not a report; skipped.
  * 2021 Dec is missing from the list.
  * 2023 "Jan" links to the February 2023 file.
For each listed month with no usable link we try a few file names built from
the naming styles the page uses around that year. A hit is recorded in
manifest.csv with source=guessed_url; a miss is recorded as missing.

Usage:  python3 -I fetch.py            (skips files already in raw/)
        python3 -I fetch.py --offline  (reuse raw/_page.html, no page refresh)

Downloaded files are untrusted data. This script only writes bytes to raw/ and
checks magic numbers; it never executes or imports anything from raw/.
Writes manifest.csv (one row per year-month) next to this script.
"""

import csv
import hashlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
PAGE_URL = "https://www.nyc.gov/site/tlc/businesses/medallion-transfers.page"
BASE = "https://www.nyc.gov"
REPORT_DIR = "/assets/tlc/downloads/excel/medallion_transfer_report/"
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
MONTHS = [
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
]
# Month tokens seen in file names (sep/sept/oct/nov/dec abbreviations appear).
MONTH_TOKENS = {m: i + 1 for i, m in enumerate(MONTHS)}
MONTH_TOKENS.update({"sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12})
LINK_TEXT = {m[:3]: i + 1 for i, m in enumerate(MONTHS)}


def get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read()


def sniff(data):
    """File type from magic bytes; '' if it is not a spreadsheet or PDF."""
    if data[:4] == b"%PDF":
        return "pdf"
    if data[:2] == b"PK":
        return "xlsx"
    if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return "xls"
    return ""


def month_from_filename(fn):
    m = re.match(r"([A-Za-z]+)[ _-]+(\d{4})", urllib.parse.unquote(fn))
    if not m:
        return None, None
    tok = m.group(1).lower()
    return int(m.group(2)), MONTH_TOKENS.get(tok)


def parse_page(html):
    """Return {(year, month): href} plus a list of notes about skipped links.

    Walks the HTML in order, tracking the most recent four-digit year heading,
    and reads anchors inside paragraphs that link to the report folder. The
    month comes from the file name when the file name carries one (it is more
    reliable than the link text: 2023 "Jan" points at the February file),
    otherwise from the link text.
    """
    found, notes = {}, []
    year = None
    token_re = re.compile(
        r"<(h\d|strong|b)[^>]*>\s*(20\d\d)\s*</\1>|<p>(.*?)</p>", re.S | re.I
    )
    for m in token_re.finditer(html):
        if m.group(2):
            year = int(m.group(2))
            continue
        para = m.group(3)
        if REPORT_DIR not in para or year is None:
            continue
        for attrs, text in re.findall(r"<a([^>]*)>([^<]*)</a>", para):
            text = text.strip()
            h = re.search(r'href="([^"]*)"', attrs)
            href = h.group(1) if h else None
            if not href or REPORT_DIR not in href:
                notes.append(f"{year} {text}: no report href ({href})")
                continue
            fn = href.rsplit("/", 1)[-1]
            if not re.search(r"\.(pdf|xlsx?|csv)$", fn, re.I):
                notes.append(f"{year} {text}: broken href {href!r}")
                continue
            fy, fm = month_from_filename(fn)
            if fy is not None and fy != year:
                notes.append(f"{year} {text}: file year {fy} differs ({fn})")
            mon = fm or LINK_TEXT.get(text[:3].lower())
            key = (fy or year, mon)
            if key in found and found[key] != href:
                notes.append(f"{key}: two hrefs, keeping first ({fn})")
                continue
            if key in found:
                notes.append(f"{year} {text}: duplicate link to {fn}")
                continue
            found[key] = href
    return found, notes


def candidate_names(year, month):
    """File names to try for a month the page does not link correctly."""
    full = MONTHS[month - 1]
    short = {9: ["sep", "sept"], 10: ["oct"], 11: ["nov"], 12: ["dec"]}
    toks = [full, *short.get(month, [])]
    names = []
    for t in toks:
        for T in (t, t.capitalize()):
            names += [
                f"{T} {year}_medallion_price_list.xlsx",
                f"{T}_{year}_medallion_price_list.xls",
                f"{T}_{year}_medallion_price_list.xlsx",
                f"{T}-{year}-medallion-price-list.xls",
            ]
    seen, out = set(), []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def local_name(year, month, kind):
    return f"{year}-{month:02d}.{kind}"


def download(href):
    url = BASE + urllib.parse.quote(href, safe="/:")
    try:
        status, ctype, data = get(url)
    except urllib.error.HTTPError as e:
        return url, e.code, b""
    except urllib.error.URLError as e:
        return url, f"error: {e.reason}", b""
    return url, status, data


def main():
    offline = "--offline" in sys.argv
    RAW.mkdir(exist_ok=True)
    page_path = RAW / "_page.html"
    if not offline:
        try:
            _, _, html = get(PAGE_URL)
            page_path.write_bytes(html)
        except Exception as e:  # keep the last saved copy
            print(f"page download failed ({e}); using saved copy")
    html = page_path.read_text(encoding="utf-8", errors="replace")
    found, notes = parse_page(html)
    for n in notes:
        print("note:", n)

    years = sorted({y for y, _ in found})
    last = max(found)  # latest listed year-month
    rows = []
    for y in years:
        for mo in range(1, 13):
            if (y, mo) > last:
                break
            existing = sorted(RAW.glob(f"{y}-{mo:02d}.*"))
            href = found.get((y, mo))
            source = "page"
            row = {"report_year": y, "report_month": mo, "source": "",
                   "href": "", "url": "", "local_file": "", "type": "",
                   "bytes": "", "sha256": "", "status": ""}
            if existing:
                data = existing[0].read_bytes()
                row.update(local_file=existing[0].name, type=sniff(data),
                           bytes=len(data),
                           sha256=hashlib.sha256(data).hexdigest(),
                           status="present")
                row["source"] = "page" if href else "guessed_url"
                row["href"] = href or ""
                row["url"] = (BASE + urllib.parse.quote(href, safe="/:")) if href else ""
                rows.append(row)
                continue
            tries = [href] if href else [
                REPORT_DIR + n for n in candidate_names(y, mo)
            ]
            if not href:
                source = "guessed_url"
            got = False
            for h in tries:
                url, status, data = download(h)
                time.sleep(0.3)
                kind = sniff(data) if status == 200 else ""
                if kind:
                    out = RAW / local_name(y, mo, kind)
                    out.write_bytes(data)
                    row.update(source=source, href=h, url=url,
                               local_file=out.name, type=kind,
                               bytes=len(data),
                               sha256=hashlib.sha256(data).hexdigest(),
                               status="downloaded")
                    print(f"{y}-{mo:02d} {source}: {h.rsplit('/', 1)[-1]}")
                    got = True
                    break
                if href:
                    row.update(source=source, href=h, url=url,
                               status=f"failed ({status})")
            if not got and not href:
                row.update(source="none", status="missing (no link; guesses failed)")
            if not got:
                print(f"{y}-{mo:02d}: {row['status']}")
            rows.append(row)

    with open(HERE / "manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ok = sum(1 for r in rows if r["local_file"])
    print(f"{ok} of {len(rows)} listed months have a file in raw/")


if __name__ == "__main__":
    main()
