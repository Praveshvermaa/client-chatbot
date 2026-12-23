
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.rag.retrieval.reranker import PineconeReranker


@pytest.fixture
def reranker():
    with patch(
        "app.rag.retrieval.reranker.Pinecone"
    ) as mock_pinecone:

        instance = PineconeReranker()
        yield instance, mock_pinecone.return_value


def test_rerank_success(reranker):
    instance, client = reranker

    documents = [
        {"id": "A", "text": "Python course", "source": "a.pdf"},
        {"id": "B", "text": "Java course", "source": "b.pdf"},
    ]

    client.inference.rerank.return_value.data = [
        SimpleNamespace(index=1, score=0.99),
        SimpleNamespace(index=0, score=0.85),
    ]

    results = instance.rerank("Which course teaches Java?", documents)

    assert results[0]["id"] == "B"
    assert results[0]["rerank_score"] == 0.99
    assert results[1]["id"] == "A"
    assert results[0]["source"] == "b.pdf"

    client.inference.rerank.assert_called_once()


def test_rerank_limits_top_n(reranker):
    instance, client = reranker

    documents = [
        {"id": "A", "text": "Python"},
        {"id": "B", "text": "Java"},
    ]

    client.inference.rerank.return_value.data = [
        SimpleNamespace(index=0, score=0.9)
    ]

    instance.rerank("courses", documents, top_n=1)

    assert client.inference.rerank.call_args.kwargs["top_n"] == 1


def test_rerank_empty_documents(reranker):
    instance, client = reranker

    assert instance.rerank("courses", []) == []

    client.inference.rerank.assert_not_called()


def test_rerank_rejects_empty_query(reranker):
    instance, client = reranker

    with pytest.raises(ValueError):
        instance.rerank("  ", [{"id": "A", "text": "Python"}])

    client.inference.rerank.assert_not_called()


def test_rerank_rejects_invalid_top_n(reranker):
    instance, client = reranker

    with pytest.raises(ValueError):
        instance.rerank(
            "courses",
            [{"id": "A", "text": "Python"}],
            top_n=0,
        )

    client.inference.rerank.assert_not_called()


def test_rerank_rejects_invalid_document_text(reranker):
    instance, client = reranker

    with pytest.raises(ValueError):
        instance.rerank("courses", [{"id": "A", "text": ""}])

    client.inference.rerank.assert_not_called()


def test_rerank_rejects_invalid_result_index(reranker):
    instance, client = reranker

    client.inference.rerank.return_value.data = [
        SimpleNamespace(index=5, score=0.9)
    ]

    with pytest.raises(ValueError, match="invalid document index"):
        instance.rerank("courses", [{"id": "A", "text": "Python"}])
