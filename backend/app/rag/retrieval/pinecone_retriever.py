
from __future__ import annotations

from typing import Any

from pinecone import DenseVectorQuery, TextQuery

from app.config import settings
from app.rag.embeddings import embedding_service
from app.rag.vectorstore.pinecone_client import get_vector_store
import asyncio
from app.rag.retrieval.rerank_fusion import reciprocal_rank_fusion
from app.rag.retrieval.reranker import PineconeReranker

class PineconeRetriever:

    def __init__(self) -> None:
        self.store = get_vector_store()
        self.reranker = PineconeReranker()

    def upsert_chunks(
        self,
        chunks: list[dict[str, Any]],
        namespace: str | None = None,
        batch_size: int = 50,
    ) -> int:
        """
        Each chunk must contain:
        id, text, and optional metadata.
        """

        if not chunks:
            return 0

        namespace = namespace or settings.pinecone_namespace
        index = self.store.connect()

        texts = [chunk["text"] for chunk in chunks]

        embeddings = embedding_service.embed_documents(texts)

        documents = []

        for chunk, embedding in zip(chunks, embeddings):
            metadata = chunk.get("metadata", {})

            documents.append({
                "_id": chunk["id"],
                "embedding": embedding,
                "chunk_text": chunk["text"],
                **metadata,
            })

        total_upserted = 0

        for start in range(0, len(documents), batch_size):
            batch = documents[start:start + batch_size]

            response = index.documents.upsert(
                namespace=namespace,
                documents=batch,
            )

            total_upserted += response.upserted_count

        return total_upserted

    @staticmethod
    def _format_results(response) -> list[dict[str, Any]]:
        results = []

        for match in response.matches:
            results.append({
                "id": match.id,
                "score": match.score,
                "text": match.chunk_text,
                "metadata": {
                    "source_id": getattr(match, "source_id", None),
                    "source_name": getattr(match, "source_name", None),
                    "source_type": getattr(match, "source_type", None),
                    "chunk_index": getattr(match, "chunk_index", None),
                    "course": getattr(match, "course", None),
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

        if not query.strip():
            return []

        index = self.store.connect()

        query_embedding = embedding_service.embed_query(query)

        response = index.documents.search(
            namespace=namespace or settings.pinecone_namespace,
            top_k=top_k or settings.dense_retrieval_k,
            score_by=[
                DenseVectorQuery(
                    field="embedding",
                    values=query_embedding,
                )
            ],
            include_fields=[
                "chunk_text",
                "source_id",
                "source_name",
                "source_type",
                "chunk_index",
                "course",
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

        if not query.strip():
            return []

        index = self.store.connect()

        response = index.documents.search(
            namespace=namespace or settings.pinecone_namespace,
            top_k=top_k or settings.bm25_retrieval_k,
            score_by=[
                TextQuery(
                    query=query,
                    fields=["chunk_text"],
                )
            ],
            include_fields=[
                "chunk_text",
                "source_id",
                "source_name",
                "source_type",
                "chunk_index",
                "course",
            ],
            filter=filter,
        )

        return self._format_results(response)

    async def hybrid_search(
    self,
    query: str,
    top_n: int = 5,
) -> list[dict]:

        dense_results, bm25_results = await asyncio.gather(
        asyncio.to_thread(self.dense_search, query),
        asyncio.to_thread(self.bm25_search, query),
    )

        fused_results = reciprocal_rank_fusion(
        result_lists=[dense_results, bm25_results],
        top_n=20,
    )

        reranked_results = await asyncio.to_thread(
        self.reranker.rerank,
        query,
        fused_results,
        top_n,
    )

        return reranked_results