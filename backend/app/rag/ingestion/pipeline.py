from pathlib import Path
from uuid import UUID

from langchain_core.documents import Document

from app.rag.ingestion.loaders.registry import LoaderRegistry
from app.rag.ingestion.document_normalizer import DocumentNormalizer
from app.rag.ingestion.chunker import DocumentChunker
from app.rag.ingestion.identity import DocumentIdentityManager
from app.rag.ingestion.metadata_enricher import ChunkMetadataEnricher


class DocumentIngestionPipeline:

    def __init__(
        self,
        loader_registry: LoaderRegistry | None = None,
        normalizer: DocumentNormalizer | None = None,
        chunker: DocumentChunker | None = None,
        identity_manager: DocumentIdentityManager | None = None,
        metadata_enricher: ChunkMetadataEnricher | None = None,
    ):
        self.loader_registry = (
            loader_registry if loader_registry is not None
            else LoaderRegistry()
        )

        self.normalizer = (
            normalizer if normalizer is not None
            else DocumentNormalizer()
        )

        self.chunker = (
            chunker if chunker is not None
            else DocumentChunker()
        )

        self.identity_manager = (
            identity_manager if identity_manager is not None
            else DocumentIdentityManager()
        )

        self.metadata_enricher = (
            metadata_enricher if metadata_enricher is not None
            else ChunkMetadataEnricher()
        )

    def ingest(
        self,
        file_path: Path,
        *,
        document_id: UUID | str | None = None,
        filename: str | None = None,
    ) -> list[Document]:

        file_path = Path(file_path)

        # 1. Resolve and validate document identity.
        identity = self.identity_manager.create_identity(
            file_path=file_path,
            document_id=document_id,
            filename=filename,
        )

        # 2. Load original documents.
        documents = self.loader_registry.load(file_path)

        # 3. Normalize extracted content.
        normalized_documents = self.normalizer.normalize(
            documents
        )

        # 4. Split documents into chunks.
        chunks = self.chunker.chunk_documents(
            normalized_documents
        )

        # 5. Attach document metadata.
        enriched_chunks = self.metadata_enricher.enrich(
            chunks=chunks,
            identity=identity,
        )

        return enriched_chunks


ingestion_pipeline = DocumentIngestionPipeline()