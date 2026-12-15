# In this file the Rankers S0, S1, and S2 are defined
import features
import proximity

def S0(querries_list: list[dict]):
    querries_list_B = [query.copy() for query in querries_list]

    # Calculate the B score for each query and add it to the dict object to be sorted
    for query in querries_list_B:
        B = features.body_feature(query)
        query["score"] = B
    return sorted(querries_list_B, key=lambda x: (-x["score"], x["doc_id"]))

def S1(querries_list: list[dict], wt: float):
    querries_list_S1 = [query.copy() for query in querries_list]

    # Calculate the B and T scores for each query and add them to the dict object to be sorted
    for query in querries_list_S1:
        B = features.body_feature(query)
        T = features.title_feature(query)
        S1_score = B + wt*T
        query["score"] = S1_score
    return sorted(querries_list_S1, key=lambda x: (-x["score"], x["doc_id"]))

def S2(querries_list: list[dict], wt: float, lambda_: float):
    querries_list_S2 = [query.copy() for query in querries_list]

    # Calculate the B and T scores for each query and add them to the dict object to be sorted
    for query in querries_list_S2:
        S1_score = features.body_feature(query) + wt*features.title_feature(query)
        C = proximity.proximity(features.query_feature(query), query.get("body_hits", {}))
        if C == float('inf'):
            C = 0
        S2_score = S1_score + (1+lambda_*C)
        query["score"] = S2_score
    return sorted(querries_list_S2, key=lambda x: (-x["score"], x["doc_id"]))