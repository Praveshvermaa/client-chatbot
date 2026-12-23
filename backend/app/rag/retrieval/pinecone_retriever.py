
from __future__ import annotations

import asyncio
from typing import Any

from pinecone import DenseVectorQuery, TextQuery

from app.config import settings
from app.rag.embeddings import embedding_service
from app.rag.vectorstore.pinecone_client import get_vector_store
from app.rag.retrieval.rerank_fusion import reciprocal_rank_fusion
from app.rag.retrieval.reranker import PineconeReranker


class PineconeRetriever:

    def __init__(self) -> None:
        self.store = get_vector_store()
        self.reranker = PineconeReranker()

    @staticmethod
    def _validate_query(query: str) -> str:
        if not isinstance(query, str):
            raise TypeError("Query must be a string.")

        query = query.strip()

        if not query:
            raise ValueError("Query cannot be empty.")

        return query

    @staticmethod
    def _resolve_top_k(top_k: int | None, default: int) -> int:
        if top_k is None:
            top_k = default

        if isinstance(top_k, bool) or not isinstance(top_k, int):
            raise TypeError("top_k must be an integer.")

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero.")

        return top_k

    @staticmethod
    def _resolve_namespace(namespace: str | None) -> str:
        if namespace is None:
            namespace = settings.pinecone_namespace

        if not isinstance(namespace, str) or not namespace.strip():
            raise ValueError("Namespace must be a non-empty string.")

        return namespace.strip()

    @staticmethod
    def _format_results(response) -> list[dict[str, Any]]:
        results = []

        for match in response.matches:
            results.append({
                "id": match.id,
                "score": match.score,
                "text": match.chunk_text,
                "metadata": {
                    "document_id": getattr(match, "document_id", None),
                    "source": getattr(match, "source", None),
                    "document_index": getattr(match, "document_index", None),
                    "chunk_index": getattr(match, "chunk_index", None),
                },
            })

        return results

    def dense_search(
        self,
        query: str,
        top_k: int | None = None,
        namespace: str | None = None,
        filter: dict | None = None,
    ) -> list[dict[str, Any]]:

        query = self._validate_query(query)
        top_k = self._resolve_top_k(
            top_k,
            settings.dense_retrieval_k,
        )
        namespace = self._resolve_namespace(namespace)

        index = self.store.connect()

        query_embedding = embedding_service.embed_query(query)

        response = index.documents.search(
            namespace=namespace,
            top_k=top_k,
            score_by=[
                DenseVectorQuery(
                    field="embedding",
                    values=query_embedding,
                )
            ],
            include_fields=[
                "chunk_text",
                "document_id",
                "source",
                "document_index",
                "chunk_index",
            ],
            filter=filter,
        )

        return self._format_results(response)

    def bm25_search(
        self,
        query: str,
        top_k: int | None = None,
        namespace: str | None = None,
        filter: dict | None = None,
    ) -> list[dict[str, Any]]:

        query = self._validate_query(query)
        top_k = self._resolve_top_k(
            top_k,
            settings.bm25_retrieval_k,
        )
        namespace = self._resolve_namespace(namespace)

        index = self.store.connect()

        response = index.documents.search(
            namespace=namespace,
            top_k=top_k,
            score_by=[
                TextQuery(
                    query=query,
                    fields=["chunk_text"],
                )
            ],
            include_fields=[
                "chunk_text",
                "document_id",
                "source",
                "document_index",
                "chunk_index",
            ],
            filter=filter,
        )

        return self._format_results(response)

    async def hybrid_search(
        self,
        query: str,
        top_n: int = 5,
    ) -> list[dict[str, Any]]:

        query = self._validate_query(query)

        if isinstance(top_n, bool) or not isinstance(top_n, int):
            raise TypeError("top_n must be an integer.")

        if top_n <= 0:
            raise ValueError("top_n must be greater than zero.")

        dense_results, bm25_results = await asyncio.gather(
            asyncio.to_thread(self.dense_search, query),
            asyncio.to_thread(self.bm25_search, query),
        )

        fused_results = reciprocal_rank_fusion(
            result_lists=[dense_results, bm25_results],
            top_n=20,
        )

        if not fused_results:
            return []

        reranked_results = await asyncio.to_thread(
            self.reranker.rerank,
            query,
            fused_results,
            top_n,
        )

        return reranked_results
