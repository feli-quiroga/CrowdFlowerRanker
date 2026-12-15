
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET = "CF"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw" / "train.csv"
PARAMETERS_PATH = PROCESSED_DIR / "frozen_parameters.json"
EVALUATION_DIR = PROJECT_ROOT / "evaluation"
REPORT_PATHS = {
    "rankings": EVALUATION_DIR / "rankings.csv",
    "per_query": EVALUATION_DIR / "per_query.csv",
    "summary": EVALUATION_DIR / "summary.csv",
    "comparisons": EVALUATION_DIR / "comparisons.csv",
    "development_trials": EVALUATION_DIR / "development_trials.csv",
}
K = 10
SYSTEMS = ("S0", "S1", "S2")
WT = [0.5, 1, 2]
LAMBDA = [0, 0.5, 1]