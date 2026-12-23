
from pathlib import Path

from app.rag.ingestion.pipeline import (
    DocumentIngestionPipeline,
    ingestion_pipeline,
)
from app.rag.vectorstore.pinecone_document_store import (
    PineconeDocumentRepository,
)


class DocumentIngestionService:

    def __init__(
        self,
        pipeline: DocumentIngestionPipeline | None = None,
        repository: PineconeDocumentRepository | None = None,
    ) -> None:
        self.pipeline = pipeline or ingestion_pipeline
        self.repository = repository or PineconeDocumentRepository()

    def ingest_file(self, file_path: Path) -> dict:
        file_path = Path(file_path)

        chunks = self.pipeline.ingest(file_path)

        if not chunks:
            return {
                "filename": file_path.name,
                "chunks_created": 0,
                "records_upserted": 0,
            }

        records_upserted = self.repository.upsert_documents(chunks)

        return {
            "filename": file_path.name,
            "chunks_created": len(chunks),
            "records_upserted": records_upserted,
        }


document_ingestion_service = DocumentIngestionService()
