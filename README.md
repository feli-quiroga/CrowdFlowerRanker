# CrowdFlowerRanker

CLI for preparing the CrowdFlower product-ranking data, tuning the ranker
parameters, evaluating S0/S1/S2, and inspecting ranked products and score
contributions. Run commands from the project root:

```powershell
python src\main.py prepare
python src\main.py tune
python src\main.py evaluate
python src\main.py search --query-id E1 --system S2
python src\main.py trace --query-id E1 --doc-id 181 --system S2
python src\main.py run-all
```

`prepare` reads `data\raw\train.csv` by default. Supply another CSV with
`--input path\to\train.csv`. The loader selects the first 100 distinct queries
in file order, retains every row for those queries, and writes 50 query groups
to each of `data\processed\train.json` and `data\processed\eval.json`. The
train groups use IDs `D1` through `D50`; eval groups use `E1` through `E50`.
Paths are resolved from the project location, not the current working
directory.

## Tuning and evaluation

`tune` scores each WT choice for S1 across all 50 train query groups, then
scores each LAMBDA choice for S2 using the selected WT. Mean nDCG@10 selects
each parameter; exact ties prefer the smaller value. The selected parameters
are saved in `data\processed\frozen_parameters.json`, and the six development
trials are written to `evaluation\development_trials.csv`. S0 is also
evaluated as the unweighted baseline. The `wa` trial column is blank because
this assignment uses WT and LAMBDA only. Shared project paths, trial values,
metric cutoff, dataset label, and system names are centralized in
`utils\constants.py`.

`evaluate` requires frozen parameters from `tune`. It uses those parameters
for all three systems and writes rankings and per-query metrics for both the
final-development split (train) and evaluation split (eval). Summary metrics
and S1-S0/S2-S1 comparisons use the 50 evaluation queries. Comparisons count
per-query nDCG@10 wins, ties, and losses.

All CSV files are written to the project’s `evaluation` folder:

- `evaluation\rankings.csv`: one row per candidate and system, with the original
  unrounded ranking score.
- `evaluation\per_query.csv`: 150 rows per split (50 queries × 3 systems), containing
  nDCG@10 and MRR@10.
- `evaluation\summary.csv`: one evaluation summary row per system.
- `evaluation\comparisons.csv`: evaluation win/tie/loss counts for S1 vs S0 and S2 vs S1.
- `evaluation\development_trials.csv`: three S1 WT trials and three S2 LAMBDA trials.

`search` accepts either an exact query ID or exact query text, and defaults to
S2. `trace` explains B, T, proximity, and the selected system's score for one
candidate; use `--system S0`, `S1`, or `S2` to choose the formula.
