from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from sqlalchemy.exc import IntegrityError

from app.documents.exceptions import (
    DuplicateDocumentError,
    DocumentNotFoundError,
    DocumentConflictError,
    DocumentProcessingError,
    DocumentDeletionError,
    DocumentFileUnavailableError,
    InvalidDocumentError,
)

from app.documents.service import DocumentManagementService
from app.documents.validators import DocumentValidator
from app.models.document import DocumentStatus
from app.repositories.document_repository import DocumentRepository
from app.storage.base import StorageService

from app.rag.ingestion.ingestion_service import (
    DocumentIngestionService,
)

from app.rag.vectorstore.pinecone_document_store import (
    PineconeDocumentRepository,
)


class FakeSessionFactory:

    def __init__(self):
        self.session = Mock()

    @asynccontextmanager
    async def begin(self):
        yield self.session

    @asynccontextmanager
    async def __call__(self):
        yield self.session


@pytest.fixture
def sample_file(tmp_path: Path) -> Path:

    file_path = tmp_path / "sample.txt"

    file_path.write_text(
        "Sample Academy provides JEE and NEET coaching.",
        encoding="utf-8",
    )

    return file_path


@pytest.fixture
def dependencies(sample_file):

    validator = DocumentValidator(
        max_file_size=1024 * 1024,
    )

    validated = validator.validate(sample_file)

    document_id = uuid4()

    document = SimpleNamespace(
        id=document_id,
        filename=validated.filename,
        content_type=validated.content_type,
        file_size=validated.file_size,
        file_hash=validated.file_hash,
        object_key=validator.generate_object_key(
            document_id=document_id,
            filename=validated.filename,
        ),
        status=DocumentStatus.PENDING.value,
        chunk_count=0,
        error_message=None,
    )

    repository = Mock(spec=DocumentRepository)

    repository.get_by_file_hash = AsyncMock(
        return_value=None,
    )

    repository.get_document = AsyncMock(
        return_value=document,
    )

    repository.create_document = AsyncMock(
        return_value=document,
    )

    repository.list_documents = AsyncMock(
        return_value=[document],
    )

    repository.count_documents = AsyncMock(
        return_value=1,
    )

    repository.delete_document = AsyncMock(
        return_value=True,
    )

    async def update_status(
        session,
        document_id,
        status,
        chunk_count=None,
        error_message=None,
    ):

        document.status = status.value
        document.error_message = error_message

        if chunk_count is not None:
            document.chunk_count = chunk_count

        return document

    repository.update_status = AsyncMock(
        side_effect=update_status,
    )

    storage = Mock(spec=StorageService)

    storage.file_exists.return_value = True

    storage.generate_presigned_url.return_value = (
        "https://example.com/private-document"
    )

    def download_file(
        object_key,
        destination_path,
    ):

        destination_path.write_bytes(
            sample_file.read_bytes()
        )

    storage.download_file.side_effect = download_file

    vector_repository = Mock(
        spec=PineconeDocumentRepository,
    )

    ingestion_service = Mock(
        spec=DocumentIngestionService,
    )

    def ingest_file(
        file_path,
        *,
        document_id,
        filename,
    ):

        return {
            "document_id": str(document_id),
            "filename": filename,
            "chunks_created": 3,
            "records_upserted": 3,
        }

    ingestion_service.ingest_file.side_effect = ingest_file

    session_factory = FakeSessionFactory()

    service = DocumentManagementService(
        repository=repository,
        validator=validator,
        storage=storage,
        ingestion_service=ingestion_service,
        vector_repository=vector_repository,
        session_factory=session_factory,
    )

    return SimpleNamespace(
        service=service,
        repository=repository,
        storage=storage,
        ingestion_service=ingestion_service,
        vector_repository=vector_repository,
        session_factory=session_factory,
        document=document,
    )


# ---------------------------------------------------------
# Upload tests
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_upload_document_success(
    dependencies,
    sample_file,
    monkeypatch,
):

    deps = dependencies

    monkeypatch.setattr(
        "app.documents.service.uuid4",
        lambda: deps.document.id,
    )

    result = await deps.service.upload_document(
        file_path=sample_file,
    )

    assert result.status == DocumentStatus.COMPLETED.value
    assert result.chunk_count == 3

    deps.repository.create_document.assert_awaited_once()

    deps.storage.upload_file.assert_called_once_with(
        file_path=sample_file,
        object_key=deps.document.object_key,
        content_type=deps.document.content_type,
    )

    deps.ingestion_service.ingest_file.assert_called_once_with(
        file_path=sample_file,
        document_id=deps.document.id,
        filename=deps.document.filename,
    )

    statuses = [
        call.kwargs["status"]
        for call in deps.repository.update_status.await_args_list
    ]

    assert statuses == [
        DocumentStatus.PROCESSING,
        DocumentStatus.COMPLETED,
    ]


@pytest.mark.asyncio
async def test_duplicate_document_rejected(
    dependencies,
    sample_file,
):

    deps = dependencies

    deps.repository.get_by_file_hash.return_value = (
        deps.document
    )

    with pytest.raises(DuplicateDocumentError):

        await deps.service.upload_document(sample_file)

    deps.repository.create_document.assert_not_awaited()
    deps.storage.upload_file.assert_not_called()
    deps.ingestion_service.ingest_file.assert_not_called()


@pytest.mark.asyncio
async def test_concurrent_duplicate_document(
    dependencies,
    sample_file,
):

    deps = dependencies

    deps.repository.get_by_file_hash.side_effect = [
        None,
        deps.document,
    ]

    deps.repository.create_document.side_effect = (
        IntegrityError(
            "INSERT",
            {},
            Exception("Unique constraint violation"),
        )
    )

    with pytest.raises(DuplicateDocumentError):

        await deps.service.upload_document(sample_file)

    deps.storage.upload_file.assert_not_called()
    deps.ingestion_service.ingest_file.assert_not_called()


@pytest.mark.asyncio
async def test_invalid_file_rejected(
    dependencies,
    tmp_path,
):

    deps = dependencies

    file_path = tmp_path / "invalid.exe"
    file_path.write_bytes(b"invalid")

    with pytest.raises(InvalidDocumentError):

        await deps.service.upload_document(file_path)

    deps.repository.create_document.assert_not_awaited()
    deps.storage.upload_file.assert_not_called()


@pytest.mark.asyncio
async def test_storage_upload_failure(
    dependencies,
    sample_file,
):

    deps = dependencies

    deps.storage.upload_file.side_effect = RuntimeError(
        "Storage unavailable"
    )

    with pytest.raises(DocumentProcessingError):

        await deps.service.upload_document(sample_file)

    assert deps.document.status == DocumentStatus.FAILED.value

    deps.ingestion_service.ingest_file.assert_not_called()

    deps.vector_repository.delete_document.assert_called_once()


@pytest.mark.asyncio
async def test_ingestion_failure(
    dependencies,
    sample_file,
):

    deps = dependencies

    deps.ingestion_service.ingest_file.side_effect = (
        RuntimeError("Embedding API unavailable")
    )

    with pytest.raises(DocumentProcessingError):

        await deps.service.upload_document(sample_file)

    assert deps.document.status == DocumentStatus.FAILED.value

    deps.vector_repository.delete_document.assert_called_once()

    # Original document must remain available for retry.
    deps.storage.delete_file.assert_not_called()


@pytest.mark.asyncio
async def test_empty_ingestion_result(
    dependencies,
    sample_file,
):

    deps = dependencies

    def empty_ingestion(
        file_path,
        *,
        document_id,
        filename,
    ):

        return {
            "document_id": str(document_id),
            "filename": filename,
            "chunks_created": 0,
            "records_upserted": 0,
        }

    deps.ingestion_service.ingest_file.side_effect = (
        empty_ingestion
    )

    with pytest.raises(DocumentProcessingError):

        await deps.service.upload_document(sample_file)

    assert deps.document.status == DocumentStatus.FAILED.value


@pytest.mark.asyncio
async def test_partial_upsert_failure(
    dependencies,
    sample_file,
):

    deps = dependencies

    def partial_ingestion(
        file_path,
        *,
        document_id,
        filename,
    ):

        return {
            "document_id": str(document_id),
            "filename": filename,
            "chunks_created": 5,
            "records_upserted": 3,
        }

    deps.ingestion_service.ingest_file.side_effect = (
        partial_ingestion
    )

    with pytest.raises(DocumentProcessingError):

        await deps.service.upload_document(sample_file)

    assert deps.document.status == DocumentStatus.FAILED.value

    deps.vector_repository.delete_document.assert_called_once()


@pytest.mark.asyncio
async def test_ingestion_identity_mismatch(
    dependencies,
    sample_file,
):

    deps = dependencies

    deps.ingestion_service.ingest_file.side_effect = None

    deps.ingestion_service.ingest_file.return_value = {
        "document_id": str(uuid4()),
        "filename": sample_file.name,
        "chunks_created": 3,
        "records_upserted": 3,
    }

    with pytest.raises(DocumentProcessingError):

        await deps.service.upload_document(sample_file)

    assert deps.document.status == DocumentStatus.FAILED.value


# ---------------------------------------------------------
# Read operations
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_get_document(dependencies):

    deps = dependencies

    result = await deps.service.get_document(
        deps.document.id
    )

    assert result.id == deps.document.id


@pytest.mark.asyncio
async def test_get_missing_document(dependencies):

    deps = dependencies

    deps.repository.get_document.return_value = None

    with pytest.raises(DocumentNotFoundError):

        await deps.service.get_document(uuid4())


@pytest.mark.asyncio
async def test_list_documents(dependencies):

    deps = dependencies

    documents, total = await deps.service.list_documents(
        offset=0,
        limit=20,
    )

    assert len(documents) == 1
    assert total == 1

    deps.repository.list_documents.assert_awaited_once_with(
        session=deps.session_factory.session,
        offset=0,
        limit=20,
        status=None,
    )


# ---------------------------------------------------------
# Retry operations
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_retry_document_success(dependencies):

    deps = dependencies

    deps.document.status = DocumentStatus.FAILED.value

    result = await deps.service.retry_document(
        deps.document.id
    )

    assert result.status == DocumentStatus.COMPLETED.value
    assert result.chunk_count == 3

    deps.storage.download_file.assert_called_once()

    deps.vector_repository.delete_document.assert_called_once_with(
        document_id=str(deps.document.id),
    )

    ingestion_kwargs = (
        deps.ingestion_service.ingest_file.call_args.kwargs
    )

    assert ingestion_kwargs["document_id"] == deps.document.id

    # Temporary file should have been removed.
    assert not ingestion_kwargs["file_path"].exists()


@pytest.mark.asyncio
async def test_retry_completed_document_rejected(
    dependencies,
):

    deps = dependencies

    deps.document.status = DocumentStatus.COMPLETED.value

    with pytest.raises(DocumentConflictError):

        await deps.service.retry_document(
            deps.document.id
        )

    deps.storage.download_file.assert_not_called()


@pytest.mark.asyncio
async def test_retry_missing_original_file(
    dependencies,
):

    deps = dependencies

    deps.document.status = DocumentStatus.FAILED.value

    deps.storage.file_exists.return_value = False

    with pytest.raises(DocumentFileUnavailableError):

        await deps.service.retry_document(
            deps.document.id
        )

    assert deps.document.status == DocumentStatus.FAILED.value

    deps.ingestion_service.ingest_file.assert_not_called()


@pytest.mark.asyncio
async def test_retry_corrupted_original_file(
    dependencies,
):

    deps = dependencies

    deps.document.status = DocumentStatus.FAILED.value

    def corrupted_download(
        object_key,
        destination_path,
    ):

        destination_path.write_bytes(
            b"Modified document content."
        )

    deps.storage.download_file.side_effect = corrupted_download

    with pytest.raises(DocumentProcessingError):

        await deps.service.retry_document(
            deps.document.id
        )

    assert deps.document.status == DocumentStatus.FAILED.value

    deps.ingestion_service.ingest_file.assert_not_called()


# ---------------------------------------------------------
# Deletion operations
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_delete_document_success(dependencies):

    deps = dependencies

    deps.document.status = DocumentStatus.COMPLETED.value

    await deps.service.delete_document(
        deps.document.id
    )

    deps.vector_repository.delete_document.assert_called_once_with(
        document_id=str(deps.document.id),
    )

    deps.storage.delete_file.assert_called_once_with(
        object_key=deps.document.object_key,
    )

    deps.repository.delete_document.assert_awaited_once_with(
        session=deps.session_factory.session,
        document_id=deps.document.id,
    )


@pytest.mark.asyncio
async def test_delete_processing_document_rejected(
    dependencies,
):

    deps = dependencies

    deps.document.status = DocumentStatus.PROCESSING.value

    with pytest.raises(DocumentConflictError):

        await deps.service.delete_document(
            deps.document.id
        )

    deps.vector_repository.delete_document.assert_not_called()
    deps.storage.delete_file.assert_not_called()


@pytest.mark.asyncio
async def test_pinecone_deletion_failure(
    dependencies,
):

    deps = dependencies

    deps.document.status = DocumentStatus.COMPLETED.value

    deps.vector_repository.delete_document.side_effect = (
        RuntimeError("Pinecone unavailable")
    )

    with pytest.raises(DocumentDeletionError):

        await deps.service.delete_document(
            deps.document.id
        )

    assert (
        deps.document.status
        == DocumentStatus.DELETE_FAILED.value
    )

    deps.storage.delete_file.assert_not_called()
    deps.repository.delete_document.assert_not_awaited()


@pytest.mark.asyncio
async def test_storage_deletion_failure(
    dependencies,
):

    deps = dependencies

    deps.document.status = DocumentStatus.COMPLETED.value

    deps.storage.delete_file.side_effect = RuntimeError(
        "Storage unavailable"
    )

    with pytest.raises(DocumentDeletionError):

        await deps.service.delete_document(
            deps.document.id
        )

    assert (
        deps.document.status
        == DocumentStatus.DELETE_FAILED.value
    )

    deps.vector_repository.delete_document.assert_called_once()

    deps.repository.delete_document.assert_not_awaited()


@pytest.mark.asyncio
async def test_retry_failed_deletion(dependencies):

    deps = dependencies

    deps.document.status = DocumentStatus.DELETE_FAILED.value

    await deps.service.delete_document(
        deps.document.id
    )

    deps.vector_repository.delete_document.assert_called_once()
    deps.storage.delete_file.assert_called_once()
    deps.repository.delete_document.assert_awaited_once()


# ---------------------------------------------------------
# Download operations
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_generate_download_url(dependencies):

    deps = dependencies

    deps.document.status = DocumentStatus.COMPLETED.value

    url = await deps.service.get_download_url(
        document_id=deps.document.id,
        expires_in=300,
    )

    assert url == "https://example.com/private-document"

    deps.storage.generate_presigned_url.assert_called_once_with(
        object_key=deps.document.object_key,
        expires_in=300,
    )


@pytest.mark.asyncio
async def test_download_missing_file(dependencies):

    deps = dependencies

    deps.document.status = DocumentStatus.COMPLETED.value

    deps.storage.file_exists.return_value = False

    with pytest.raises(DocumentFileUnavailableError):

        await deps.service.get_download_url(
            deps.document.id
        )

    deps.storage.generate_presigned_url.assert_not_called()


@pytest.mark.asyncio
async def test_download_processing_document_rejected(
    dependencies,
):

    deps = dependencies

    deps.document.status = DocumentStatus.PROCESSING.value

    with pytest.raises(DocumentConflictError):

        await deps.service.get_download_url(
            deps.document.id
        )

    deps.storage.generate_presigned_url.assert_not_called()