
from collections import defaultdict
from math import isfinite
from typing import Any


def reciprocal_rank_fusion(
    result_lists: list[list[dict[str, Any]]],
    weights: list[float] | None = None,
    k: int = 60,
    top_n: int = 10,
) -> list[dict[str, Any]]:

    if not isinstance(result_lists, list):
        raise TypeError("result_lists must be a list.")

    if isinstance(k, bool) or not isinstance(k, int):
        raise TypeError("k must be an integer.")

    if k <= 0:
        raise ValueError("k must be greater than zero.")

    if isinstance(top_n, bool) or not isinstance(top_n, int):
        raise TypeError("top_n must be an integer.")

    if top_n <= 0:
        raise ValueError("top_n must be greater than zero.")

    if weights is None:
        weights = [1.0] * len(result_lists)

    if not isinstance(weights, list):
        raise TypeError("weights must be a list.")

    if len(weights) != len(result_lists):
        raise ValueError("Weights and result lists must match.")

    for weight in weights:
        if isinstance(weight, bool) or not isinstance(weight, (int, float)):
            raise TypeError("Each weight must be numeric.")

        if not isfinite(weight) or weight < 0:
            raise ValueError("Weights must be finite and non-negative.")

    scores = defaultdict(float)
    documents = {}

    for results, weight in zip(result_lists, weights):

        if not isinstance(results, list):
            raise TypeError("Each result collection must be a list.")

        seen = set()

        for rank, doc in enumerate(results, start=1):

            if not isinstance(doc, dict):
                raise TypeError("Each retrieved document must be a dictionary.")

            doc_id = doc.get("id")

            if not isinstance(doc_id, str) or not doc_id.strip():
                raise ValueError("Each document must have a valid ID.")

            if doc_id in seen:
                continue

            seen.add(doc_id)

            scores[doc_id] += weight / (k + rank)

            documents.setdefault(doc_id, doc)

    ranked_ids = sorted(
        scores,
        key=scores.get,
        reverse=True,
    )[:top_n]

    return [
        {
            **documents[doc_id],
            "rrf_score": scores[doc_id],
        }
        for doc_id in ranked_ids
    ]
