from functools import lru_cache

from pinecone import Pinecone, SchemaBuilder

from app.config import settings


class PineconeDocumentStore:

    def __init__(self) -> None:
        self.client = Pinecone(
            api_key=settings.pinecone_api_key
        )

        self._index = None

    def create_index(self) -> None:

        index_name = settings.pinecone_document_index_name

        if self.client.indexes.exists(index_name):
            print(f"Index '{index_name}' already exists.")
            return

        schema = (
            SchemaBuilder()
            .add_dense_vector_field(
                "embedding",
                dimension=settings.embedding_dimension,
                metric="cosine",
            )
            .add_string_field(
                "chunk_text",
                full_text_search=True,
            )
            .build()
        )

        self.client.indexes.create(
            name=index_name,
            schema=schema,
        )

        print(f"Created document index: {index_name}")

    def connect(self):

        if self._index is None:
            self._index = self.client.Index(
                settings.pinecone_document_index_name
            )

        return self._index


@lru_cache
def get_vector_store() -> PineconeDocumentStore:
    return PineconeDocumentStore()