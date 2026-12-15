import math
from collections import Counter

def query_feature(q_dict: dict):
    query = q_dict.get("query", "")
    if query is not None:
        unique_query = set(query.lower().split())
        return list(unique_query)
    return []

def body_feature(q_dict: dict):
    Q = query_feature(q_dict)
    if Q == []:
        return -1
    B = 0
    body_hits = q_dict.get("body_hits", {})
    for term in Q:
        if term in body_hits:
            B += math.log(1+len(body_hits[term]))/(q_dict.get("body_length", 0)+500)
    return B

def title_feature(q_dict: dict):
    Q = query_feature(q_dict)
    if Q == []:
        return -1
    T = 0
    title = q_dict.get("title", "")
    if title is None:
        return T
    title_list = title.split()
    title_counter = Counter(title_list)

    for term in Q:
        if term in title_counter:
            T += math.log(1+title_counter[term])/(len(title_list)+10)
    return T