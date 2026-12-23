
import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.rag.retrieval.pinecone_retriever import PineconeRetriever


@pytest.fixture
def retriever():
    with patch(
        "app.rag.retrieval.pinecone_retriever.get_vector_store"
    ) as mock_store, patch(
        "app.rag.retrieval.pinecone_retriever.PineconeReranker"
    ) as mock_reranker:

        store = MagicMock()
        index = MagicMock()

        mock_store.return_value = store
        store.connect.return_value = index

        instance = PineconeRetriever()

        yield instance, index, mock_reranker.return_value


def make_match(
    record_id="record_1",
    text="Python course",
    score=0.95,
):
    return SimpleNamespace(
        id=record_id,
        chunk_text=text,
        score=score,
        document_id="doc_123",
        source="courses.pdf",
        document_index=0,
        chunk_index=1,
    )


def test_dense_search_success(retriever):
    instance, index, _ = retriever

    index.documents.search.return_value.matches = [
        make_match()
    ]

    with patch(
        "app.rag.retrieval.pinecone_retriever.embedding_service"
    ) as embeddings:

        embeddings.embed_query.return_value = [0.1, 0.2]

        results = instance.dense_search("Python course")

    assert len(results) == 1
    assert results[0]["id"] == "record_1"
    assert results[0]["text"] == "Python course"

    assert results[0]["metadata"]["document_id"] == "doc_123"
    assert results[0]["metadata"]["source"] == "courses.pdf"

    embeddings.embed_query.assert_called_once_with("Python course")
    index.documents.search.assert_called_once()


def test_bm25_search_success(retriever):
    instance, index, _ = retriever

    index.documents.search.return_value.matches = [
        make_match()
    ]

    results = instance.bm25_search("Python course")

    assert len(results) == 1
    assert results[0]["text"] == "Python course"

    call_kwargs = index.documents.search.call_args.kwargs

    assert call_kwargs["namespace"]
    assert call_kwargs["top_k"] > 0


def test_dense_search_empty_query_rejected(retriever):
    instance, index, _ = retriever

    with pytest.raises(ValueError):
        instance.dense_search("   ")

    index.documents.search.assert_not_called()


def test_bm25_search_empty_query_rejected(retriever):
    instance, index, _ = retriever

    with pytest.raises(ValueError):
        instance.bm25_search("   ")

    index.documents.search.assert_not_called()


@pytest.mark.parametrize("top_k", [0, -1])
def test_dense_search_rejects_invalid_top_k(retriever, top_k):
    instance, index, _ = retriever

    with pytest.raises(ValueError):
        instance.dense_search("Python", top_k=top_k)

    index.documents.search.assert_not_called()


def test_dense_search_rejects_invalid_query_type(retriever):
    instance, index, _ = retriever

    with pytest.raises(TypeError):
        instance.dense_search(None)

    index.documents.search.assert_not_called()


def test_hybrid_search_success(retriever):
    instance, _, reranker = retriever

    dense_results = [
        {"id": "record_1", "text": "Python course", "score": 0.9}
    ]

    bm25_results = [
        {"id": "record_1", "text": "Python course", "score": 0.8}
    ]

    expected_results = [
        {"id": "record_1", "text": "Python course", "rerank_score": 0.99}
    ]

    with patch.object(
        instance,
        "dense_search",
        return_value=dense_results,
    ) as dense_search, patch.object(
        instance,
        "bm25_search",
        return_value=bm25_results,
    ) as bm25_search:

        reranker.rerank.return_value = expected_results

        results = asyncio.run(
            instance.hybrid_search(
                query="Python course",
                top_n=1,
            )
        )

    assert results == expected_results

    dense_search.assert_called_once_with("Python course")
    bm25_search.assert_called_once_with("Python course")

    reranker.rerank.assert_called_once()


def test_hybrid_search_empty_results(retriever):
    instance, _, reranker = retriever

    with patch.object(
        instance,
        "dense_search",
        return_value=[],
    ), patch.object(
        instance,
        "bm25_search",
        return_value=[],
    ):

        results = asyncio.run(
            instance.hybrid_search("Python course")
        )

    assert results == []
    reranker.rerank.assert_not_called()


def test_hybrid_search_rejects_invalid_top_n(retriever):
    instance, _, _ = retriever

    with pytest.raises(ValueError):
        asyncio.run(
            instance.hybrid_search("Python course", top_n=0)
        )
