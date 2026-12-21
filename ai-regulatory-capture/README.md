# ai-regulatory-capture

Supports https://summitward.com/learn/ai-regulatory-capture ("Does AI
Regulation Protect the Incumbents?").

Standard library only. Run each script with `python3 -I`.

## open_closed_frontier.py: best open-weight vs. best closed model

Input: `data/epoch_eci_scores.csv`, Epoch AI's Capabilities Index scores
(https://epoch.ai/data/eci_scores.csv, CC BY 4.0, "Updated Dec. 21, 2026"),
downloaded December 20, 2026: 273 models released February 24, 2023 to
December 17, 2026.

The script classifies a model as **open** when its `Model accessibility` is one
of the three "Open weights" values (unrestricted, restricted use,
non-commercial) and as **closed** when it is "API access" or "Hosted access (no
API)". Models labeled "Unknown" (17) or "Unreleased" (2) are dropped, leaving
254. For each group it builds a running record: the highest ECI reached by any
model released on or before each date.

```bash
python3 -I open_closed_frontier.py
```

Outputs:

- `output/open_closed_frontier.json`: every record-setting model in each group,
  the lag from the newest open record to the first closed model that scored at
  least as high, and the same lag measured at the file's last release date.
- `output/site_open_closed.json`: monthly points from April 2023 plus the final
  release date, copied unchanged to the site as
  `web/src/data/ai-open-closed-frontier.json`.

Results as of the download:

| Item | Value |
|---|---|
| Newest open-weight record | Kimi K3.1 Pro (Moonshot), October 23, 2026, ECI 161.1 |
| First closed model at or above it | GPT-5.5 Pro (OpenAI), April 23, 2026, ECI 162.8 |
| Lag at the open record's release | 6.0 months |
| Lag at December 17, 2026 (no newer open record) | 7.8 months |
| Newest closed record | GPT-6.3 Astra (OpenAI), December 11, 2026, ECI 174.7 |

Every open-weight record set from January 2025 through December 2026 came from
DeepSeek, Alibaba (Qwen), Moonshot or Zhipu AI. The lag at each open record
since July 2025 ranged from 3.8 to 7.5 months.

Epoch refits ECI as it adds models (anchored at Claude 3.5 Sonnet = 130 and
GPT-5 = 150), so these scores are not comparable with its May 2026
benchmarked-models file (for example, GPT-5.5 Pro scored 159.3 there and 162.8
here). The record lags are single comparisons at one date. Epoch's own
published estimates use its own method: about four months in May 2026, and
six to seven months on cybersecurity tasks in October 2026.

## medallion/: New York City taxi medallion prices

See `medallion/README.md`. `fetch.py` downloads the NYC Taxi & Limousine
Commission's monthly medallion transfer reports (January 2012 to November 2026),
and `build.py` parses them into `transfers.csv` and `annual.json`. The site
chart uses the `all_full_sales` series (median price per medallion, excluding
foreclosure, bankruptcy and estate transfers): $1,000,000 in 2014 and $105,000 in
2025.

## lobbying/: federal lobbying spending

`lobbying/lda_lobbying.py` sums each company's self-reported lobbying expenses
from Lobbying Disclosure Act quarterly reports for 2024, 2025 and the first three
quarters of 2026, keeping the latest report or amendment for each quarter. A
self-filer's expenses already include its payments to outside lobbying firms, so
outside-firm income from the same client is reported separately and not added.
All issues are included. Data come from the LDA API at https://lda.gov/api/.

```bash
python3 -I lobbying/lda_lobbying.py      # writes lobbying/output/lda_lobbying.json
```

Figures change when companies amend past reports.
