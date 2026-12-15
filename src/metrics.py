# Given a list of queries and their corresponding scores, calculates nDCG, Reciprocal rank, and aggregate metrics

import math


def ndcg(querries_scored: list[dict], k: int):
    # Ranking order comes from the ranker; gain comes from human relevance labels.
    dcg = 0.0
    for i, query in enumerate(querries_scored[:k]):
        rel_i = query.get("relevance", 0)
        dcg += (2 ** rel_i - 1) / (math.log2(i + 2))  # i + 2 because i is 0-indexed
    # Calculate IDCG for the ideal ranking
    ideal_ranking = sorted(
        querries_scored,
        key=lambda x: (-x.get("relevance", 0), str(x.get("doc_id", ""))),
    )
    idcg = 0.0
    for i, query in enumerate(ideal_ranking[:k]):
        rel_i = query.get("relevance", 0)
        idcg += (2 ** rel_i - 1) / (math.log2(i + 2))  # i + 2 because i is 0-indexed
    # Calculate nDCG
    if idcg == 0:
        return 0.0
    return dcg / idcg

def reciprocal_rank(querries_scored: list[dict], k:int):
    # Calculate MRR for the given list of queries and their scores
    for i, query in enumerate(querries_scored[:k]):
        if query.get("relevance", 0) > 0:
            return 1 / (i + 1)  # i + 1 because i is 0-indexed
    return 0.0

def mean_ndcg(querries_scored_list: list[list[dict]], k:int):
    # Calculate mean nDCG for the given list of queries and their scores
    total_ndcg = 0.0
    for querries_scored in querries_scored_list:
        total_ndcg += ndcg(querries_scored, k)
    return total_ndcg / len(querries_scored_list)

def mean_reciprocal_rank(querries_scored_list: list[list[dict]], k:int):
    # Calculate mean MRR for the given list of queries and their scores
    total_mrr = 0.0
    for querries_scored in querries_scored_list:
        total_mrr += reciprocal_rank(querries_scored, k)
    return total_mrr / len(querries_scored_list)