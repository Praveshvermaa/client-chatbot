
from langchain_core.documents import Document

from app.config import settings
from app.rag.embeddings import embedding_service
from app.rag.ingestion.record_id import (
    PineconeRecordIdGenerator,
    pinecone_record_id_generator,
)
from app.rag.vectorstore.pinecone_client import get_vector_store


class PineconeBatchUpsertError(RuntimeError):

    def __init__(
        self,
        message: str,
        successful_records: int,
        failed_batch_start: int,
    ):
        super().__init__(message)

        self.successful_records = successful_records
        self.failed_batch_start = failed_batch_start


class PineconeDocumentRepository:

    def __init__(
        self,
        store=None,
        embeddings=None,
        record_id_generator: PineconeRecordIdGenerator | None = None,
    ):
        self.store = (
            store if store is not None
            else get_vector_store()
        )

        self.embeddings = (
            embeddings if embeddings is not None
            else embedding_service
        )

        self.record_id_generator = (
            record_id_generator
            if record_id_generator is not None
            else pinecone_record_id_generator
        )

    def upsert_documents(
        self,
        documents: list[Document],
        namespace: str | None = None,
        batch_size: int = 50,
    ) -> int:

        if not isinstance(documents, list):
            raise TypeError("documents must be a list.")

        if not documents:
            return 0

        if (
            not isinstance(batch_size, int)
            or isinstance(batch_size, bool)
            or batch_size <= 0
        ):
            raise ValueError("batch_size must be a positive integer.")

        namespace = namespace or settings.pinecone_namespace

        if not namespace.strip():
            raise ValueError("namespace cannot be empty.")

        # 1. Validate documents and generate deterministic IDs.
        record_ids = []
        texts = []

        for document in documents:

            if not isinstance(document, Document):
                raise TypeError(
                    "Every item must be a LangChain Document."
                )

            if not document.page_content.strip():
                raise ValueError(
                    "Document content cannot be empty."
                )

            record_id = self.record_id_generator.generate(
                document
            )

            record_ids.append(record_id)
            texts.append(document.page_content)

        if len(record_ids) != len(set(record_ids)):
            raise ValueError(
                "Duplicate record IDs found in documents."
            )

        # 2. Generate embeddings.
        vectors = self.embeddings.embed_documents(texts)

        if len(vectors) != len(documents):
            raise ValueError(
                "Embedding count does not match document count."
            )

        # 3. Prepare Pinecone records.
        records = []

        for document, record_id, vector in zip(
            documents,
            record_ids,
            vectors,
        ):
            records.append({
                **document.metadata,
                "_id": record_id,
                "embedding": vector,
                "chunk_text": document.page_content,
            })

        # 4. Persist records in batches.
        index = self.store.connect()

        total_upserted = 0

        for start in range(0, len(records), batch_size):

            batch = records[start:start + batch_size]

            try:
                response = index.documents.upsert(
                    namespace=namespace,
                    documents=batch,
                )

                batch_upserted = response.upserted_count

                if batch_upserted != len(batch):
                    raise RuntimeError(
                        f"Expected {len(batch)} records, "
                        f"but Pinecone reported {batch_upserted}."
                    )

                total_upserted += batch_upserted

            except Exception as exc:
                raise PineconeBatchUpsertError(
                    message=(
                        f"Pinecone upsert failed at batch "
                        f"starting at index {start}. "
                        f"{total_upserted} records were confirmed "
                        f"upserted before failure."
                    ),
                    successful_records=total_upserted,
                    failed_batch_start=start,
                ) from exc

        return total_upserted

    
    def delete_document(
       self,
       document_id: str,
       namespace: str | None = None,
        ) -> None:
       if not isinstance(document_id, str) or not document_id.strip():
        raise ValueError("document_id must be a non-empty string.")

       if namespace is None:
        namespace = settings.pinecone_namespace

       if not isinstance(namespace, str) or not namespace.strip():
        raise ValueError("namespace must be a non-empty string.")

       index = self.store.connect()

       index.documents.delete(
        namespace=namespace.strip(),
        filter={
            "document_id": {
                "$eq": document_id.strip()
            }
        },
        )


        
