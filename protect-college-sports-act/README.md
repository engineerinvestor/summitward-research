# protect-college-sports-act

Supports https://summitward.com/learn/protect-college-sports-act and its
school lookup.

Section 125 of the Protect College Sports Act (S. 4668, 119th Congress) ties a
school's duty to keep scholarships and roster spots in non-revenue sports to
its annual athletics revenue: nine years at $80 million or more, four years at
$50 million up to $80 million, and no added duty below that. `school_tiers.py`
sorts every Division I school using the revenue each one reported to the
Department of Education for 2024-25.

```
python3 school_tiers.py path/to/instLevel.xlsx path/to/schools.xlsx
```

Get both files from the zip at
https://ope.ed.gov/athletics/api/dataFiles/file?fileName=EADA_2024-2025.zip
(public domain, 12 MB, not committed here). The script needs only the Python
standard library.

Results, in `output/summary.json`:

| Revenue tier | Schools | Share of athletes |
| --- | --- | --- |
| $80 million or more (nine years) | 74 | 25.8% |
| $50 million to under $80 million (four years) | 32 | 10.3% |
| Under $50 million (no added floor) | 255 | 63.9% |

The 255 schools with no added floor have 63.4% of women athletes, counting each
athlete once. They also have 65.2% of roster spots outside football and men's
basketball, where an athlete on two teams counts twice.

The Act's full pay ceiling for 2026-27, $49.08 million ($21.58 million base
plus $22.5 million for retention plus $5 million tied to other sports), is
larger than total reported athletics revenue at 252 of the 361 schools.

`output/schools.csv` lists every school. `output/pcsa-schools.json` is the
file the web lookup reads.

## Limits

- The Act uses the academic year before it takes effect, which is probably
  2025-26. That file isn't out, so some schools near a line will change tier.
- Reported revenue includes student fees and university support. 271 of the
  361 schools report revenue exactly equal to expenses.
- Army, Navy and Air Force don't report. The file codes three Division I
  schools some other way, and they are added back: Florida International
  ("Independent"), Presbyterian ("Other") and Southern Indiana (Division II,
  though it has played in the Ohio Valley Conference since 2022). Schools that
  joined Division I after 2024-25 aren't included.
- Conference labels are 2026-27 football membership, entered by hand. The four
  conferences are the ones whose fiscal 2025 Form 990 shows more than $600
  million of revenue: Big Ten $1,468.5M, SEC $1,108.9M, ACC $826.5M, Big 12
  $610.9M (ProPublica Nonprofit Explorer).
