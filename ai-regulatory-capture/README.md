# ai-regulatory-capture

Supports https://summitward.com/learn/ai-regulatory-capture ("Does AI
Regulation Protect the Incumbents?").

Standard library only. Run each script with `python3 -I`.

## open_closed_frontier.py: best open-weight vs. best closed model

Input: `data/epoch_benchmarked_models.csv`, Epoch AI's benchmarked-models file
(https://epoch.ai/data/charts/open-closed-eci-gap/benchmarked_models.csv,
CC BY 4.0), downloaded December 20, 2026 (643 rows).

The script classifies a model as **open** when its `Accessibility` is one of the
three "Open weights" values (unrestricted, restricted use, non-commercial) and as
**closed** when it is "API access" or "Hosted access (no API)". Rows with no
access label and unreleased models are dropped, leaving 379 models with an
Epoch Capabilities Index (ECI) score. For each group it builds a running record:
the highest ECI reached by any model released on or before each date.

```bash
python3 -I open_closed_frontier.py
```

Outputs:

- `output/open_closed_frontier.json`: every record-setting model in each group,
  and the lag from the newest open record to the first closed model that scored
  at least as high.
- `output/site_open_closed.json`: monthly points from April 2023 plus the final
  release date, copied unchanged to the site as
  `web/src/data/ai-open-closed-frontier.json`.

Results as of the download:

| Item | Value |
|---|---|
| Newest open-weight record | Kimi K2.6 (Moonshot), April 20, 2026, ECI 151.6 |
| First closed model at or above it | Gemini 3 Pro Preview (Google DeepMind), November 18, 2025, ECI 153.4 |
| Lag | 5.0 months |
| Newest closed record | GPT-5.5 Pro (xhigh), April 23, 2026, ECI 159.3 |
| Best US open-weight model | gpt-oss-120b, August 5, 2025, ECI 140.8 |

Every open-weight record set since January 2025 came from DeepSeek, Alibaba
(Qwen) or Moonshot.

The record-lag figure is a single comparison at one date. Epoch's own estimate
of the typical lag (about four months, or six under a stricter match) uses its
own method and is the figure the article quotes as the general result.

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
