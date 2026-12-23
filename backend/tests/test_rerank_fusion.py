
import pytest

from app.rag.retrieval.rerank_fusion import reciprocal_rank_fusion


def test_rrf_combines_results():
    dense = [
        {"id": "A", "text": "Python"},
        {"id": "B", "text": "Java"},
    ]

    bm25 = [
        {"id": "B", "text": "Java"},
        {"id": "A", "text": "Python"},
    ]

    results = reciprocal_rank_fusion(
        [dense, bm25],
        k=60,
    )

    assert len(results) == 2
    assert results[0]["rrf_score"] == pytest.approx(
        1 / 61 + 1 / 62
    )
    assert results[1]["rrf_score"] == pytest.approx(
        1 / 62 + 1 / 61
    )


def test_rrf_does_not_double_count_duplicates():
    results = reciprocal_rank_fusion(
        [[
            {"id": "A", "text": "Python"},
            {"id": "A", "text": "Python duplicate"},
        ]],
        k=60,
    )

    assert len(results) == 1
    assert results[0]["rrf_score"] == pytest.approx(1 / 61)


def test_rrf_respects_top_n():
    results = reciprocal_rank_fusion(
        [[
            {"id": "A"},
            {"id": "B"},
            {"id": "C"},
        ]],
        top_n=2,
    )

    assert len(results) == 2


def test_rrf_supports_weights():
    results = reciprocal_rank_fusion(
        [
            [{"id": "A"}],
            [{"id": "B"}],
        ],
        weights=[2.0, 1.0],
    )

    assert results[0]["id"] == "A"


@pytest.mark.parametrize("k", [0, -1])
def test_rrf_rejects_invalid_k(k):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([], k=k)


@pytest.mark.parametrize("top_n", [0, -1])
def test_rrf_rejects_invalid_top_n(top_n):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([], top_n=top_n)


def test_rrf_rejects_mismatched_weights():
    with pytest.raises(ValueError):
        reciprocal_rank_fusion(
            [[{"id": "A"}]],
            weights=[1.0, 2.0],
        )


def test_rrf_rejects_missing_document_id():
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([[{"text": "Python"}]])


def test_rrf_empty_results():
    assert reciprocal_rank_fusion([[], []]) == []
