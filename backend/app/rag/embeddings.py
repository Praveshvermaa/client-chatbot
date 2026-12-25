from __future__ import annotations

from openai import OpenAI
from langchain_core.embeddings import Embeddings

from app.config import settings


class EmbeddingService(Embeddings):


    def __init__(self) -> None:
        self._client = OpenAI(
            base_url=settings.pollinations_base_url,
            api_key=settings.openai_api_key,
        )

        self.model_name = settings.embedding_model
        self.dimension = settings.embedding_dimension

    def embed_documents(
        self,
        texts: list[str],
    ) -> list[list[float]]:

        if not texts:
            return []

        if any(not text.strip() for text in texts):
            raise ValueError("Document text cannot be empty.")

        response = self._client.embeddings.create(
            model=self.model_name,
            input=texts,
        )

        vectors = [
            item.embedding
            for item in sorted(
                response.data,
                key=lambda item: item.index,
            )
        ]

        self._validate_vectors(vectors)

        if len(vectors) != len(texts):
            raise ValueError("Embedding count does not match input count.")

        return vectors

    def embed_query(self, query: str) -> list[float]:

        if not query.strip():
            raise ValueError("Query cannot be empty.")

        response = self._client.embeddings.create(
            model=self.model_name,
            input=query,
        )

        vector = response.data[0].embedding

        self._validate_vectors([vector])

        return vector

    def _validate_vectors(
        self,
        vectors: list[list[float]],
    ) -> None:

        for vector in vectors:
            if len(vector) != self.dimension:
                raise ValueError(
                    f"Expected {self.dimension} dimensions, "
                    f"received {len(vector)}."
                )


embedding_service = EmbeddingService()