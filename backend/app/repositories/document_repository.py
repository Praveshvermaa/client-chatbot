from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentStatus


class DocumentRepository:
    """
    Handles PostgreSQL operations for the document registry.

    Transaction management is delegated to the service layer.
    """

    ALLOWED_TRANSITIONS = {
        DocumentStatus.PENDING: {
            DocumentStatus.PROCESSING,
            DocumentStatus.FAILED,
            DocumentStatus.DELETING,
        },
        DocumentStatus.PROCESSING: {
            DocumentStatus.COMPLETED,
            DocumentStatus.FAILED,
        },
        DocumentStatus.COMPLETED: {
            DocumentStatus.DELETING,
        },
        DocumentStatus.FAILED: {
            DocumentStatus.PROCESSING,
            DocumentStatus.DELETING,
        },
        DocumentStatus.DELETING: {
            DocumentStatus.DELETE_FAILED,
        },
        DocumentStatus.DELETE_FAILED: {
            DocumentStatus.DELETING,
        },
    }

    async def create_document(
        self,
        session: AsyncSession,
        document_id: UUID,
        filename: str,
        object_key: str,
        content_type: str,
        file_size: int,
        file_hash: str,
    ) -> Document:

        document = Document(
            id=document_id,
            filename=filename,
            object_key=object_key,
            content_type=content_type,
            file_size=file_size,
            file_hash=file_hash,
            status=DocumentStatus.PENDING.value,
            chunk_count=0,
        )

        session.add(document)

        await session.flush()

        return document

    async def get_document(
        self,
        session: AsyncSession,
        document_id: UUID,
    ) -> Document | None:

        return await session.get(Document, document_id)

    async def get_by_file_hash(
        self,
        session: AsyncSession,
        file_hash: str,
    ) -> Document | None:

        statement = select(Document).where(
            Document.file_hash == file_hash
        )

        return await session.scalar(statement)

    async def list_documents(
        self,
        session: AsyncSession,
        offset: int = 0,
        limit: int = 20,
        status: DocumentStatus | None = None,
    ) -> list[Document]:

        if (
            isinstance(offset, bool)
            or not isinstance(offset, int)
            or offset < 0
        ):
            raise ValueError("Offset must be a non-negative integer.")

        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or not 1 <= limit <= 100
        ):
            raise ValueError("Limit must be between 1 and 100.")

        statement = select(Document)

        if status is not None:
            statement = statement.where(
                Document.status == status.value
            )

        statement = (
            statement
            .order_by(
                Document.created_at.desc(),
                Document.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )

        result = await session.scalars(statement)

        return list(result.all())

    async def count_documents(
        self,
        session: AsyncSession,
        status: DocumentStatus | None = None,
    ) -> int:

        statement = select(func.count()).select_from(Document)

        if status is not None:
            statement = statement.where(
                Document.status == status.value
            )

        result = await session.scalar(statement)

        return int(result or 0)

    async def update_status(
        self,
        session: AsyncSession,
        document_id: UUID,
        status: DocumentStatus,
        chunk_count: int | None = None,
        error_message: str | None = None,
    ) -> Document:

        if not isinstance(status, DocumentStatus):
            raise TypeError("Invalid document status.")

        if chunk_count is not None and (
            isinstance(chunk_count, bool)
            or not isinstance(chunk_count, int)
            or chunk_count < 0
        ):
            raise ValueError(
                "Chunk count must be a non-negative integer."
            )

        statement = (
            select(Document)
            .where(Document.id == document_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        document = await session.scalar(statement)

        if document is None:
            raise LookupError("Document not found.")

        current_status = DocumentStatus(document.status)

        allowed_statuses = self.ALLOWED_TRANSITIONS.get(
            current_status,
            set(),
        )

        if status not in allowed_statuses:
            raise ValueError(
                f"Invalid status transition: "
                f"{current_status.value} -> {status.value}"
            )

        if status == DocumentStatus.COMPLETED:
            if chunk_count is None or chunk_count <= 0:
                raise ValueError(
                    "Completed documents must have indexed chunks."
                )

        if status in {
            DocumentStatus.FAILED,
            DocumentStatus.DELETE_FAILED,
        }:
            if not error_message or not error_message.strip():
                raise ValueError(
                    "Failed documents require an error message."
                )

        document.status = status.value
        document.updated_at = datetime.now(timezone.utc)

        if chunk_count is not None:
            document.chunk_count = chunk_count

        if status == DocumentStatus.PROCESSING:
            document.chunk_count = 0
            document.processed_at = None

        if status == DocumentStatus.COMPLETED:
            document.processed_at = datetime.now(timezone.utc)

        if status in {
            DocumentStatus.FAILED,
            DocumentStatus.DELETE_FAILED,
        }:
            document.error_message = error_message
        else:
            document.error_message = None

        await session.flush()

        return document

    async def delete_document(
        self,
        session: AsyncSession,
        document_id: UUID,
    ) -> bool:

        statement = (
            select(Document)
            .where(Document.id == document_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        document = await session.scalar(statement)

        if document is None:
            return False

        if document.status != DocumentStatus.DELETING.value:
            raise ValueError(
                "Document must be in deleting status."
            )

        await session.delete(document)

        await session.flush()

        return True


document_repository = DocumentRepository()