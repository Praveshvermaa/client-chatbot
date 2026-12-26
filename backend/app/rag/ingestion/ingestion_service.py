from pathlib import Path
from uuid import UUID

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

        self.pipeline = (
            pipeline
            if pipeline is not None
            else ingestion_pipeline
        )

        self.repository = (
            repository
            if repository is not None
            else PineconeDocumentRepository()
        )

    def ingest_file(
        self,
        file_path: Path,
        *,
        document_id: UUID | str | None = None,
        filename: str | None = None,
    ) -> dict:

        file_path = Path(file_path)

        chunks = self.pipeline.ingest(
            file_path=file_path,
            document_id=document_id,
            filename=filename,
        )

        if not chunks:
            return {
                "document_id": (
                    str(document_id)
                    if document_id is not None
                    else None
                ),
                "filename": (
                    filename
                    if filename is not None
                    else file_path.name
                ),
                "chunks_created": 0,
                "records_upserted": 0,
            }

        resolved_document_id = chunks[0].metadata["document_id"]

        records_upserted = self.repository.upsert_documents(chunks)

        return {
            "document_id": resolved_document_id,
            "filename": (
                filename
                if filename is not None
                else file_path.name
            ),
            "chunks_created": len(chunks),
            "records_upserted": records_upserted,
        }


document_ingestion_service = DocumentIngestionService()