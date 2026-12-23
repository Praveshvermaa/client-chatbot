
from __future__ import annotations

from math import isfinite
from typing import Any

from pinecone import Pinecone

from app.config import settings


class PineconeReranker:

    def __init__(self) -> None:
        self.client = Pinecone(
            api_key=settings.pinecone_api_key
        )

        self.model = "bge-reranker-v2-m3"

    def rerank(
        self,
        query: str,
        documents: list[dict[str, Any]],
        top_n: int = 5,
    ) -> list[dict[str, Any]]:

        if not isinstance(query, str):
            raise TypeError("Query must be a string.")

        query = query.strip()

        if not query:
            raise ValueError("Query cannot be empty.")

        if not isinstance(documents, list):
            raise TypeError("Documents must be a list.")

        if isinstance(top_n, bool) or not isinstance(top_n, int):
            raise TypeError("top_n must be an integer.")

        if top_n <= 0:
            raise ValueError("top_n must be greater than zero.")

        if not documents:
            return []

        texts = []

        for document in documents:

            if not isinstance(document, dict):
                raise TypeError("Each document must be a dictionary.")

            text = document.get("text")

            if not isinstance(text, str) or not text.strip():
                raise ValueError(
                    "Each document must contain non-empty text."
                )

            texts.append(text)

        response = self.client.inference.rerank(
            model=self.model,
            query=query,
            documents=texts,
            top_n=min(top_n, len(documents)),
        )

        reranked = []

        for result in response.data:

            index = result.index
            score = float(result.score)

            if (
                isinstance(index, bool)
                or not isinstance(index, int)
                or not 0 <= index < len(documents)
            ):
                raise ValueError(
                    "Reranker returned an invalid document index."
                )

            if not isfinite(score):
                raise ValueError(
                    "Reranker returned an invalid relevance score."
                )

            document = documents[index].copy()
            document["rerank_score"] = score

            reranked.append(document)

        return reranked
