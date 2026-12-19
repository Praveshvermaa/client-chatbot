from pinecone import Pinecone

from app.config import settings


class PineconeReranker:

    def __init__(self):
        self.client = Pinecone(
            api_key=settings.pinecone_api_key
        )

        self.model = "bge-reranker-v2-m3"

    def rerank(
        self,
        query: str,
        documents: list[dict],
        top_n: int = 5,
    ) -> list[dict]:

        if not query.strip() or not documents:
            return []

        response = self.client.inference.rerank(
            model=self.model,
            query=query,
            documents=[
                document["text"]
                for document in documents
            ],
            top_n=min(top_n, len(documents)),
        )

        reranked = []

        for result in response.data:
            document = documents[result.index].copy()

            document["rerank_score"] = float(
                result.score
            )

            reranked.append(document)

        return reranked