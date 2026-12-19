from collections import defaultdict


def reciprocal_rank_fusion(
    result_lists: list[list[dict]],
    weights: list[float] | None = None,
    k: int = 60,
    top_n: int = 10,
) -> list[dict]:

    if weights is None:
        weights = [1.0] * len(result_lists)

    if len(weights) != len(result_lists):
        raise ValueError("Weights and result lists must match.")

    scores = defaultdict(float)
    documents = {}

    for results, weight in zip(result_lists, weights):
        seen = set()

        for rank, doc in enumerate(results, start=1):
            doc_id = doc["id"]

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