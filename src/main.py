import argparse
import csv
import json
import math
import sys
from pathlib import Path

for search_path in (
    str(Path(__file__).resolve().parent.parent),
    str(Path(__file__).resolve().parent),
):
    if search_path not in sys.path:
        sys.path.insert(0, search_path)

import data_loader
import data_integrity
import features
import metrics
import proximity
import rankers
from utils.constants import (
    DATASET,
    K,
    LAMBDA,
    PARAMETERS_PATH,
    PROCESSED_DIR,
    PROCESSED_EVAL_PATH,
    PROCESSED_TRAIN_PATH,
    RAW_DATA_PATH,
    REPORT_PATHS,
    SYSTEMS,
    WT,
)


def _read_splits():
    splits = {}
    split_paths = {
        "train": PROCESSED_TRAIN_PATH,
        "eval": PROCESSED_EVAL_PATH,
    }
    for split_name, split_path in split_paths.items():
        with split_path.open("r", encoding="utf-8") as file:
            groups = json.load(file)
        if not isinstance(groups, list) or any(
            not isinstance(group, list) or not group for group in groups
        ):
            raise ValueError(f"{split_path} must contain a list of non-empty query lists")
        if len(groups) != 50:
            raise ValueError(f"{split_path} must contain 50 query groups; found {len(groups)}")
        for group in groups:
            query_id = group[0].get("query_id")
            if not query_id or any(row.get("query_id") != query_id for row in group):
                raise ValueError(f"{split_path} contains a query group with inconsistent query_id")
        splits[split_name] = groups
    return splits


def _rank(system, query_rows, wt, lambda_):
    if system == "S0":
        return rankers.S0(query_rows)
    if system == "S1":
        return rankers.S1(query_rows, wt)
    return rankers.S2(query_rows, wt, lambda_)


def _write_csv(path, fieldnames, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def prepare(input_path=RAW_DATA_PATH):
    data_loader.load_data(input_path)
    _read_splits()
    print(f"Prepared 50 train and 50 eval queries from {input_path}.")


def tune():
    splits = _read_splits()
    train_groups = splits["train"]
    baseline_ndcg = metrics.mean_ndcg(
        [rankers.S0(group) for group in train_groups],
        K,
    )

    wt_trials = []
    for wt in sorted(WT):
        mean_score = metrics.mean_ndcg(
            [rankers.S1(group, wt) for group in train_groups],
            K,
        )
        wt_trials.append((wt, mean_score))
    best_wt, best_wt_score = min(wt_trials, key=lambda trial: (-trial[1], trial[0]))

    lambda_trials = []
    for lambda_ in sorted(LAMBDA):
        mean_score = metrics.mean_ndcg(
            [rankers.S2(group, best_wt, lambda_) for group in train_groups],
            K,
        )
        lambda_trials.append((lambda_, mean_score))
    best_lambda, best_lambda_score = min(
        lambda_trials,
        key=lambda trial: (-trial[1], trial[0]),
    )

    trial_rows = [
        {
            "dataset": DATASET,
            "system": "S1",
            "wt": wt,
            "wa": "",
            "lambda": "",
            "mean_ndcg_at_10": mean_score,
        }
        for wt, mean_score in wt_trials
    ]
    trial_rows.extend(
        {
            "dataset": DATASET,
            "system": "S2",
            "wt": best_wt,
            "wa": "",
            "lambda": lambda_,
            "mean_ndcg_at_10": mean_score,
        }
        for lambda_, mean_score in lambda_trials
    )
    _write_csv(
        REPORT_PATHS["development_trials"],
        ("dataset", "system", "wt", "wa", "lambda", "mean_ndcg_at_10"),
        trial_rows,
    )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    with PARAMETERS_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            {
                "dataset": DATASET,
                "wt": best_wt,
                "lambda": best_lambda,
                "selection_metric": "mean_ndcg_at_10",
                "development_query_count": len(train_groups),
            },
            file,
            indent=2,
        )
        file.write("\n")

    print(f"S0 baseline mean nDCG@10: {baseline_ndcg:.6f}")
    print(f"Selected WT={best_wt} (mean nDCG@10={best_wt_score:.6f})")
    print(
        f"Selected LAMBDA={best_lambda} "
        f"(mean nDCG@10={best_lambda_score:.6f})"
    )
    print(f"Saved frozen parameters to {PARAMETERS_PATH}")
    print(f"Saved 3 S1 and 3 S2 trials to {REPORT_PATHS['development_trials']}")


def _load_frozen_parameters():
    with PARAMETERS_PATH.open("r", encoding="utf-8") as file:
        parameters = json.load(file)
    if parameters.get("dataset") != DATASET:
        raise ValueError(f"{PARAMETERS_PATH} does not contain frozen {DATASET} parameters")
    try:
        wt = float(parameters["wt"])
        lambda_ = float(parameters["lambda"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{PARAMETERS_PATH} must contain numeric wt and lambda values") from error
    return wt, lambda_


def _build_reports(wt, lambda_):
    splits = _read_splits()
    ranking_rows = []
    per_query_rows = []
    by_query_system = {}
    for source_split, groups in splits.items():
        report_split = "final-development" if source_split == "train" else "evaluation"
        for group in groups:
            query_id = group[0]["query_id"]
            for system in SYSTEMS:
                ranked = _rank(system, group, wt, lambda_)
                for position, row in enumerate(ranked, start=1):
                    ranking_rows.append(
                        {
                            "dataset": DATASET,
                            "split": report_split,
                            "query_id": query_id,
                            "system": system,
                            "rank": position,
                            "doc_id": row["doc_id"],
                            "relevance": row["relevance"],
                            "score": row["score"],
                        }
                    )

                ndcg_at_10 = metrics.ndcg(ranked, K)
                mrr_at_10 = metrics.reciprocal_rank(ranked, K)
                per_query_rows.append(
                    {
                        "dataset": DATASET,
                        "split": report_split,
                        "query_id": query_id,
                        "system": system,
                        "ndcg_at_10": ndcg_at_10,
                        "mrr_at_10": mrr_at_10,
                    }
                )
                by_query_system[(report_split, query_id, system)] = (
                    ndcg_at_10,
                    mrr_at_10,
                )

    evaluation_metrics = {
        system: [
            row
            for row in per_query_rows
            if row["split"] == "evaluation" and row["system"] == system
        ]
        for system in SYSTEMS
    }
    summary_rows = [
        {
            "dataset": DATASET,
            "system": system,
            "evaluation_query_count": len(evaluation_metrics[system]),
            "mean_ndcg_at_10": sum(
                row["ndcg_at_10"] for row in evaluation_metrics[system]
            ) / len(evaluation_metrics[system]),
            "mean_mrr_at_10": sum(
                row["mrr_at_10"] for row in evaluation_metrics[system]
            ) / len(evaluation_metrics[system]),
        }
        for system in SYSTEMS
    ]

    comparison_rows = []
    for comparison, better_system, baseline_system in (
        ("S1-S0", "S1", "S0"),
        ("S2-S1", "S2", "S1"),
    ):
        wins = ties = losses = 0
        for group in splits["eval"]:
            query_id = group[0]["query_id"]
            better_score = by_query_system[
                ("evaluation", query_id, better_system)
            ][0]
            baseline_score = by_query_system[
                ("evaluation", query_id, baseline_system)
            ][0]
            if math.isclose(better_score, baseline_score, rel_tol=1e-12, abs_tol=1e-12):
                ties += 1
            elif better_score > baseline_score:
                wins += 1
            else:
                losses += 1
        comparison_rows.append(
            {
                "dataset": DATASET,
                "comparison": comparison,
                "wins": wins,
                "ties": ties,
                "losses": losses,
            }
        )

    _write_csv(
        REPORT_PATHS["rankings"],
        (
            "dataset",
            "split",
            "query_id",
            "system",
            "rank",
            "doc_id",
            "relevance",
            "score",
        ),
        ranking_rows,
    )
    _write_csv(
        REPORT_PATHS["per_query"],
        (
            "dataset",
            "split",
            "query_id",
            "system",
            "ndcg_at_10",
            "mrr_at_10",
        ),
        per_query_rows,
    )
    _write_csv(
        REPORT_PATHS["summary"],
        (
            "dataset",
            "system",
            "evaluation_query_count",
            "mean_ndcg_at_10",
            "mean_mrr_at_10",
        ),
        summary_rows,
    )
    _write_csv(
        REPORT_PATHS["comparisons"],
        ("dataset", "comparison", "wins", "ties", "losses"),
        comparison_rows,
    )
    return summary_rows


def evaluate():
    wt, lambda_ = _load_frozen_parameters()
    summary_rows = _build_reports(wt, lambda_)
    for row in summary_rows:
        print(
            f"{row['system']}: evaluation n={row['evaluation_query_count']}, "
            f"mean nDCG@10={row['mean_ndcg_at_10']:.6f}, "
            f"mean MRR@10={row['mean_mrr_at_10']:.6f}"
        )
    for report_name in ("rankings", "per_query", "summary", "comparisons"):
        print(f"Saved {REPORT_PATHS[report_name]}")


def _find_query(groups, query_id=None, query_text=None):
    matches = []
    for group in groups:
        if query_id is not None and group[0].get("query_id") == query_id:
            matches.append(group)
        elif query_text is not None and group[0].get("query") == query_text:
            matches.append(group)
    if not matches:
        selection = f"query_id {query_id!r}" if query_id else f"query {query_text!r}"
        raise ValueError(f"No processed query matches {selection}")
    if len(matches) > 1:
        raise ValueError("Query selection is ambiguous; use its query_id instead")
    return matches[0]


def search(query_id=None, query_text=None, system="S2"):
    wt, lambda_ = _load_frozen_parameters()
    splits = _read_splits()
    matches = []
    for split_name, groups in splits.items():
        for group in groups:
            if (
                (query_id is not None and group[0].get("query_id") == query_id)
                or (query_text is not None and group[0].get("query") == query_text)
            ):
                matches.append((split_name, group))
    if not matches:
        raise ValueError("No processed query matches the supplied query selection")
    if len(matches) > 1:
        raise ValueError("Query selection is ambiguous; use its query_id instead")
    split_name, group = matches[0]
    ranked = _rank(system, group, wt, lambda_)
    print(f"{group[0]['query_id']}: {group[0]['query']} ({system})")
    for position, row in enumerate(ranked, start=1):
        print(
            f"{position:>3}. doc_id={row['doc_id']} "
            f"relevance={row['relevance']} "
            f"score={row['score']:.12g} title={row.get('title', '')}"
        )


def trace(query_id, doc_id, system="S2"):
    wt, lambda_ = _load_frozen_parameters()
    splits = _read_splits()
    group = _find_query(
        [group for groups in splits.values() for group in groups],
        query_id=query_id,
    )
    product = next((row for row in group if str(row["doc_id"]) == str(doc_id)), None)
    if product is None:
        raise ValueError(f"Document {doc_id!r} is not a candidate for query {query_id!r}")

    body_score = features.body_feature(product)
    title_score = features.title_feature(product)
    proximity_score = proximity.proximity(
        features.query_feature(product),
        product.get("body_hits", {}),
    )
    if math.isinf(proximity_score):
        proximity_score = 0.0
    s1_score = body_score + wt * title_score
    score = {
        "S0": body_score,
        "S1": s1_score,
        "S2": s1_score + (1 + lambda_ * proximity_score),
    }[system]
    print(f"Query: {query_id} ({product['query']})")
    print(f"Document: {doc_id} ({product.get('title', '')})")
    print(f"Relevance: {product['relevance']}")
    print(f"Body feature B: {body_score:.12g}")
    if system != "S0":
        print(f"Title feature T: {title_score:.12g}")
        print(f"WT: {wt}")
    if system == "S2":
        print(f"Proximity C: {proximity_score:.12g}")
        print(f"LAMBDA: {lambda_}")
    print(f"{system} score: {score:.12g}")


def trace_loading(doc_id, input_path=RAW_DATA_PATH):
    input_path = Path(input_path)
    if not input_path.is_absolute():
        input_path = Path(__file__).resolve().parent.parent / input_path

    matches = []
    with input_path.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            if row.get("id") == str(doc_id):
                matches.append(row)

    if not matches:
        raise ValueError(f"No raw CSV row found for doc_id {doc_id!r} in {input_path}")
    if len(matches) > 1:
        raise ValueError(f"Multiple raw CSV rows found for doc_id {doc_id!r}")

    raw_row = matches[0]
    query = raw_row["query"]
    raw_title = raw_row["product_title"]
    raw_description = raw_row["product_description"]
    cleaned_title = data_loader.clean_title(raw_title)
    cleaned_description = (
        data_loader.myHTMLParser().parse(raw_description).strip().lower()
    )
    body_length, body_hits = data_loader.clean_body(query, raw_description)

    print(f"Raw CSV row for doc_id {doc_id}:")
    print(json.dumps(raw_row, ensure_ascii=False, indent=2))
    print("\nCleaned text (HTML removed, trimmed, lowercased):")
    print(json.dumps(
        {
            "title": cleaned_title,
            "product_description": cleaned_description,
        },
        ensure_ascii=False,
        indent=2,
    ))
    print("\nStored body features:")
    print(json.dumps(
        {
            "body_length": body_length,
            "body_hits": body_hits,
        },
        ensure_ascii=False,
        indent=2,
    ))


def build_parser():
    parser = argparse.ArgumentParser(
        description="Prepare and run the CrowdFlower product-ranking experiment."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    prepare_parser = commands.add_parser("prepare", help="load, clean, and split train.csv")
    prepare_parser.add_argument(
        "--input",
        type=Path,
        default=RAW_DATA_PATH,
        help="raw CrowdFlower CSV (default: data/raw/train.csv)",
    )

    commands.add_parser("tune", help="tune WT and LAMBDA on the 50 development queries")
    commands.add_parser("evaluate", help="evaluate frozen parameters and write CSV reports")
    commands.add_parser("verify-data", help="check raw and processed data against manifest SHA-256")

    search_parser = commands.add_parser("search", help="rank products for one query")
    search_selection = search_parser.add_mutually_exclusive_group(required=True)
    search_selection.add_argument("--query-id", help="processed query id such as E1")
    search_selection.add_argument("--query", help="exact query text")
    search_parser.add_argument("--system", choices=SYSTEMS, default="S2")

    trace_parser = commands.add_parser("trace", help="explain one product's ranking score")
    trace_parser.add_argument("--query-id", required=True)
    trace_parser.add_argument("--doc-id", required=True)
    trace_parser.add_argument("--system", choices=SYSTEMS, default="S2")

    trace_loading_parser = commands.add_parser(
        "trace-loading",
        help="show the raw CSV, cleaned text, and stored body features for a doc_id",
    )
    trace_loading_parser.add_argument("doc_id", help="document id from the raw CSV")

    commands.add_parser("run-all", help="prepare, tune, evaluate, and write all reports")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "prepare":
        prepare(args.input)
    elif args.command == "tune":
        tune()
    elif args.command == "evaluate":
        evaluate()
    elif args.command == "verify-data":
        if not data_integrity.verify_manifest():
            raise SystemExit(1)
    elif args.command == "search":
        search(
            query_id=args.query_id,
            query_text=args.query,
            system=args.system,
        )
    elif args.command == "trace":
        trace(args.query_id, args.doc_id, args.system)
    elif args.command == "trace-loading":
        trace_loading(args.doc_id)
    elif args.command == "run-all":
        prepare()
        tune()
        if not data_integrity.verify_manifest():
            raise SystemExit(1)
        evaluate()


if __name__ == "__main__":
    main()
