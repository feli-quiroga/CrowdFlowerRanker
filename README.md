# CrowdFlowerRanker

CrowdFlowerRanker is a command-line application for preparing and evaluating
product-search ranking experiments on the CrowdFlower dataset. It cleans
product titles and descriptions, groups products by query, and creates
50-query development and evaluation splits from the first 100 distinct
queries. It compares three rankers: S0 uses body-term matches, S1 adds a
weighted title feature, and S2 adds a query-term proximity feature. The CLI
tunes WT and LAMBDA on the development split, evaluates rankings with
nDCG@10 and MRR@10, exports detailed CSV reports, and lets you search for a
query or trace an individual product's score.

Run commands from the project root:

```powershell
python src\main.py prepare
python src\main.py verify-data
python src\main.py tune
python src\main.py evaluate
python src\main.py search --query-id E1 --system S2
python src\main.py trace --query-id E1 --doc-id 181 --system S2
python src\main.py trace-loading 181
python src\main.py run-all
```

`prepare` reads `data\raw\train.csv` by default. Supply another CSV with
`--input path\to\train.csv`. The loader selects the first 100 distinct queries
in file order, retains every row for those queries, and writes 50 query groups
to each of `data\processed\train.json` and `data\processed\eval.json`. The
train groups use IDs `D1` through `D50`; eval groups use `E1` through `E50`.
Paths are resolved from the project location, not the current working
directory.

`verify-data` checks the SHA-256 signatures in `data\raw\manifest.json`
against the raw CSV and both processed split files. It exits with a failure
status if a required signature is missing or any file differs. The manifest
does not hash itself or the generated frozen parameters. Before running the command, 
run `prepare` first to create the processed data.

## Tuning and evaluation

`tune` scores each WT choice for S1 across all 50 train query groups, then
scores each LAMBDA choice for S2 using the selected WT. Mean nDCG@10 selects
each parameter; exact ties prefer the smaller value. The selected parameters
are saved in `data\processed\frozen_parameters.json`, and the six development
trials are written to `evaluation\development_trials.csv`. S0 is also
evaluated as the unweighted baseline. Shared project paths, trial values,
metric cutoff, dataset label, and system names are centralized in
`utils\constants.py`.

`evaluate` requires frozen parameters from `tune`. It uses those parameters
for all three systems and writes rankings and per-query metrics for both the
final-development split (train) and evaluation split (eval). Summary metrics
and S1-S0/S2-S1 comparisons use the 50 evaluation queries. Comparisons count
per-query nDCG@10 wins, ties, and losses.

All CSV files are written to the project’s `evaluation` folder:

- `evaluation\rankings.csv`: one row per candidate and system, with the original
  unrounded ranking score and processed relevance label (source
  `median_relevance - 1`, values 0–3).
- `evaluation\per_query.csv`: 150 rows per split (50 queries × 3 systems), containing
  nDCG@10 and MRR@10.
- `evaluation\summary.csv`: one evaluation summary row per system.
- `evaluation\comparisons.csv`: evaluation win/tie/loss counts for S1 vs S0 and S2 vs S1.
- `evaluation\development_trials.csv`: three S1 WT trials and three S2 LAMBDA trials.

`search` accepts either an exact query ID or exact query text, and defaults to
S2. Its product results include the processed relevance label. `trace` shows
the candidate's processed relevance and explains B, T, proximity, and the
selected system's score; use `--system S0`, `S1`, or `S2` to choose the formula.

`trace-loading` accepts a raw CSV `doc_id` and displays its original CSV row,
cleaned title and description (HTML removed, trimmed, lowercased), then the
stored `body_length` and `body_hits` values produced by the loader. For example:
`python src\main.py trace-loading 181`.
