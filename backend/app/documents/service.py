import asyncio
import logging

from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.database.session import AsyncSessionLocal

from app.models.document import Document, DocumentStatus

from app.repositories.document_repository import (
    DocumentRepository,
    document_repository,
)

from app.documents.validators import (
    DocumentValidator,
    ValidatedDocument,
    document_validator,
)

from app.documents.exceptions import (
    DuplicateDocumentError,
    DocumentNotFoundError,
    DocumentConflictError,
    DocumentProcessingError,
    DocumentDeletionError,
    DocumentFileUnavailableError,
)

from app.storage.base import StorageService
from app.storage.s3_storage import get_storage_service

from app.rag.ingestion.ingestion_service import (
    DocumentIngestionService,
    document_ingestion_service,
)

from app.rag.vectorstore.pinecone_document_store import (
    PineconeDocumentRepository,
)


logger = logging.getLogger(__name__)


class DocumentManagementService:

    def __init__(
        self,
        repository: DocumentRepository | None = None,
        validator: DocumentValidator | None = None,
        storage: StorageService | None = None,
        ingestion_service: DocumentIngestionService | None = None,
        vector_repository: PineconeDocumentRepository | None = None,
        session_factory=None,
    ) -> None:

        self.repository = (
            repository
            if repository is not None
            else document_repository
        )

        self.validator = (
            validator
            if validator is not None
            else document_validator
        )

        self.storage = (
            storage
            if storage is not None
            else get_storage_service()
        )

        self.ingestion_service = (
            ingestion_service
            if ingestion_service is not None
            else document_ingestion_service
        )

        self.vector_repository = (
            vector_repository
            if vector_repository is not None
            else self.ingestion_service.repository
        )

        self.session_factory = (
            session_factory
            if session_factory is not None
            else AsyncSessionLocal
        )

    # ---------------------------------------------------------
    # Upload document
    # ---------------------------------------------------------

    async def upload_document(
        self,
        file_path: Path,
        filename: str | None = None,
    ) -> Document:

        file_path = Path(file_path)

        validated = await asyncio.to_thread(
            self.validator.validate,
            file_path=file_path,
            filename=filename,
        )

        document_id = uuid4()

        object_key = self.validator.generate_object_key(
            document_id=document_id,
            filename=validated.filename,
        )

        document = await self._register_document(
            document_id=document_id,
            object_key=object_key,
            validated=validated,
        )

        try:

            await asyncio.to_thread(
                self.storage.upload_file,
                file_path=file_path,
                object_key=document.object_key,
                content_type=document.content_type,
            )

            return await self._process_document(
                document=document,
                file_path=file_path,
            )

        except Exception as exc:

            await self._handle_processing_failure(
                document_id=document_id,
                error=exc,
            )

            raise DocumentProcessingError(
                f"Failed to process document: {document_id}"
            ) from exc

    # ---------------------------------------------------------
    # Register document and claim processing
    # ---------------------------------------------------------

    async def _register_document(
        self,
        document_id: UUID,
        object_key: str,
        validated: ValidatedDocument,
    ) -> Document:

        try:

            async with self.session_factory.begin() as session:

                existing = await self.repository.get_by_file_hash(
                    session=session,
                    file_hash=validated.file_hash,
                )

                if existing is not None:
                    raise DuplicateDocumentError(existing.id)

                await self.repository.create_document(
                    session=session,
                    document_id=document_id,
                    filename=validated.filename,
                    object_key=object_key,
                    content_type=validated.content_type,
                    file_size=validated.file_size,
                    file_hash=validated.file_hash,
                )

                document = await self.repository.update_status(
                    session=session,
                    document_id=document_id,
                    status=DocumentStatus.PROCESSING,
                )

            return document

        except IntegrityError:

            # Another request may have registered identical
            # content after our initial duplicate check.

            async with self.session_factory() as session:

                existing = await self.repository.get_by_file_hash(
                    session=session,
                    file_hash=validated.file_hash,
                )

                if existing is not None:
                    raise DuplicateDocumentError(existing.id)

            # Do not classify unrelated database constraint
            # violations as duplicate document errors.
            raise

    # ---------------------------------------------------------
    # Process document
    # ---------------------------------------------------------

    async def _process_document(
        self,
        document: Document,
        file_path: Path,
    ) -> Document:

        result = await asyncio.to_thread(
            self.ingestion_service.ingest_file,
            file_path=file_path,
            document_id=document.id,
            filename=document.filename,
        )

        chunk_count = result["chunks_created"]
        records_upserted = result["records_upserted"]

        if result["document_id"] != str(document.id):
            raise DocumentProcessingError(
                "Ingestion document identity mismatch."
            )

        if chunk_count <= 0:
            raise DocumentProcessingError(
                "No indexable content found in document."
            )

        if records_upserted != chunk_count:
            raise DocumentProcessingError(
                "Not all document chunks were upserted."
            )

        async with self.session_factory.begin() as session:

            completed_document = await self.repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.COMPLETED,
                chunk_count=chunk_count,
            )

        logger.info(
            "Document processing completed | "
            "document_id=%s | chunks=%s",
            document.id,
            chunk_count,
        )

        return completed_document

    # ---------------------------------------------------------
    # Get document
    # ---------------------------------------------------------

    async def get_document(
        self,
        document_id: UUID,
    ) -> Document:

        async with self.session_factory() as session:

            document = await self.repository.get_document(
                session=session,
                document_id=document_id,
            )

            if document is None:
                raise DocumentNotFoundError(document_id)

            return document

    # ---------------------------------------------------------
    # List documents
    # ---------------------------------------------------------

    async def list_documents(
        self,
        offset: int = 0,
        limit: int = 20,
        status: DocumentStatus | None = None,
    ) -> tuple[list[Document], int]:

        async with self.session_factory() as session:

            documents = await self.repository.list_documents(
                session=session,
                offset=offset,
                limit=limit,
                status=status,
            )

            total = await self.repository.count_documents(
                session=session,
                status=status,
            )

            return documents, total

    # ---------------------------------------------------------
    # Retry failed document
    # ---------------------------------------------------------

    async def retry_document(
        self,
        document_id: UUID,
    ) -> Document:

        document = await self._claim_document(
            document_id=document_id,
            allowed_statuses={DocumentStatus.FAILED},
            target_status=DocumentStatus.PROCESSING,
        )

        try:

            exists = await asyncio.to_thread(
                self.storage.file_exists,
                object_key=document.object_key,
            )

            if not exists:
                raise DocumentFileUnavailableError(
                    "Original document is missing from storage."
                )

            with TemporaryDirectory(
                prefix="document_retry_"
            ) as temp_dir:

                suffix = Path(document.filename).suffix.lower()

                file_path = (
                    Path(temp_dir) / f"document{suffix}"
                )

                await asyncio.to_thread(
                    self.storage.download_file,
                    object_key=document.object_key,
                    destination_path=file_path,
                )

                validated = await asyncio.to_thread(
                    self.validator.validate,
                    file_path=file_path,
                    filename=document.filename,
                )

                if (
                    validated.file_hash != document.file_hash
                    or validated.file_size != document.file_size
                ):
                    raise DocumentProcessingError(
                        "Stored document integrity check failed."
                    )

                # Remove records from previous failed attempts.

                await asyncio.to_thread(
                    self.vector_repository.delete_document,
                    document_id=str(document.id),
                )

                return await self._process_document(
                    document=document,
                    file_path=file_path,
                )

        except Exception as exc:

            await self._handle_processing_failure(
                document_id=document_id,
                error=exc,
            )

            if isinstance(exc, DocumentFileUnavailableError):
                raise

            raise DocumentProcessingError(
                f"Failed to retry document: {document_id}"
            ) from exc

    # ---------------------------------------------------------
    # Delete document
    # ---------------------------------------------------------

    async def delete_document(
        self,
        document_id: UUID,
    ) -> None:

        document = await self._claim_document(
            document_id=document_id,
            allowed_statuses={
                DocumentStatus.PENDING,
                DocumentStatus.COMPLETED,
                DocumentStatus.FAILED,
                DocumentStatus.DELETE_FAILED,
            },
            target_status=DocumentStatus.DELETING,
        )

        try:

            # 1. Remove searchable knowledge.

            await asyncio.to_thread(
                self.vector_repository.delete_document,
                document_id=str(document.id),
            )

            # 2. Remove the original file.

            await asyncio.to_thread(
                self.storage.delete_file,
                object_key=document.object_key,
            )

            # 3. Remove the PostgreSQL registry entry.

            async with self.session_factory.begin() as session:

                deleted = await self.repository.delete_document(
                    session=session,
                    document_id=document_id,
                )

                if not deleted:
                    raise DocumentDeletionError(
                        "Document registry entry could not be deleted."
                    )

            logger.info(
                "Document deleted | document_id=%s",
                document_id,
            )

        except Exception as exc:

            await self._record_failure(
                document_id=document_id,
                status=DocumentStatus.DELETE_FAILED,
                error=exc,
            )

            raise DocumentDeletionError(
                f"Failed to delete document: {document_id}"
            ) from exc

    # ---------------------------------------------------------
    # Generate temporary download URL
    # ---------------------------------------------------------

    async def get_download_url(
        self,
        document_id: UUID,
        expires_in: int = 300,
    ) -> str:

        document = await self.get_document(document_id)

        if DocumentStatus(document.status) not in {
            DocumentStatus.COMPLETED,
            DocumentStatus.FAILED,
        }:
            raise DocumentConflictError(
                "Document is not available for download "
                "in its current status."
            )

        exists = await asyncio.to_thread(
            self.storage.file_exists,
            object_key=document.object_key,
        )

        if not exists:
            raise DocumentFileUnavailableError(
                "Original document is missing from storage."
            )

        return await asyncio.to_thread(
            self.storage.generate_presigned_url,
            object_key=document.object_key,
            expires_in=expires_in,
        )

    # ---------------------------------------------------------
    # Claim document for an operation
    # ---------------------------------------------------------

    async def _claim_document(
        self,
        document_id: UUID,
        allowed_statuses: set[DocumentStatus],
        target_status: DocumentStatus,
    ) -> Document:

        async with self.session_factory.begin() as session:

            document = await self.repository.get_document(
                session=session,
                document_id=document_id,
            )

            if document is None:
                raise DocumentNotFoundError(document_id)

            current_status = DocumentStatus(document.status)

            if current_status not in allowed_statuses:
                raise DocumentConflictError(
                    f"Cannot transition document from "
                    f"{current_status.value} "
                    f"to {target_status.value}."
                )

            try:

                claimed_document = (
                    await self.repository.update_status(
                        session=session,
                        document_id=document_id,
                        status=target_status,
                    )
                )

            except LookupError as exc:
                raise DocumentNotFoundError(
                    document_id
                ) from exc

            except ValueError as exc:
                raise DocumentConflictError(
                    "Document status changed or the "
                    "requested operation is not allowed."
                ) from exc

        return claimed_document

    # ---------------------------------------------------------
    # Handle processing failure
    # ---------------------------------------------------------

    async def _handle_processing_failure(
        self,
        document_id: UUID,
        error: Exception,
    ) -> None:

        # Best-effort cleanup of partially indexed records.

        try:

            await asyncio.to_thread(
                self.vector_repository.delete_document,
                document_id=str(document_id),
            )

        except Exception:

            logger.exception(
                "Failed to clean up Pinecone records | "
                "document_id=%s",
                document_id,
            )

        await self._record_failure(
            document_id=document_id,
            status=DocumentStatus.FAILED,
            error=error,
        )

    # ---------------------------------------------------------
    # Persist failure status
    # ---------------------------------------------------------

    async def _record_failure(
        self,
        document_id: UUID,
        status: DocumentStatus,
        error: Exception,
    ) -> None:

        logger.error(
            "Document operation failed | "
            "document_id=%s | status=%s",
            document_id,
            status.value,
            exc_info=(
                type(error),
                error,
                error.__traceback__,
            ),
        )

        # Avoid exposing provider credentials, request URLs
        # or sensitive internal errors through document APIs.

        error_message = (
            "Document processing failed."
            if status == DocumentStatus.FAILED
            else "Document deletion failed."
        )

        try:

            async with self.session_factory.begin() as session:

                await self.repository.update_status(
                    session=session,
                    document_id=document_id,
                    status=status,
                    error_message=error_message,
                )

        except Exception:

            logger.exception(
                "Failed to persist document failure status | "
                "document_id=%s",
                document_id,
            )


@lru_cache
def get_document_management_service() -> DocumentManagementService:

    return DocumentManagementService()