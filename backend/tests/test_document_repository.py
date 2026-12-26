import asyncio
import hashlib
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError

from app.database.session import AsyncSessionLocal, engine
from app.models.document import Document, DocumentStatus
from app.repositories.document_repository import document_repository


@pytest_asyncio.fixture
async def create_document():
    created_ids = []

    async def factory(file_hash: str | None = None):
        document_id = uuid4()

        if file_hash is None:
            file_hash = hashlib.sha256(
                str(document_id).encode()
            ).hexdigest()

        created_ids.append(document_id)

        async with AsyncSessionLocal() as session:
            async with session.begin():
                document = await document_repository.create_document(
                    session=session,
                    document_id=document_id,
                    filename="sample.txt",
                    object_key=f"tests/{document_id}/sample.txt",
                    content_type="text/plain",
                    file_size=100,
                    file_hash=file_hash,
                )

        return document

    try:
        yield factory

    finally:
        try:
            async with AsyncSessionLocal() as session:
                async with session.begin():
                    if created_ids:
                        await session.execute(
                            delete(Document).where(
                                Document.id.in_(created_ids)
                            )
                        )
        finally:
            await engine.dispose()


@pytest.mark.asyncio
async def test_create_document(create_document):
    document = await create_document()

    assert document.id is not None
    assert document.filename == "sample.txt"
    assert document.status == DocumentStatus.PENDING.value
    assert document.chunk_count == 0
    assert document.created_at is not None


@pytest.mark.asyncio
async def test_get_document(create_document):
    document = await create_document()

    async with AsyncSessionLocal() as session:
        result = await document_repository.get_document(
            session=session,
            document_id=document.id,
        )

        assert result is not None
        assert result.id == document.id
        assert result.filename == document.filename


@pytest.mark.asyncio
async def test_get_by_file_hash(create_document):
    document = await create_document()

    async with AsyncSessionLocal() as session:
        result = await document_repository.get_by_file_hash(
            session=session,
            file_hash=document.file_hash,
        )

        assert result is not None
        assert result.id == document.id


@pytest.mark.asyncio
async def test_duplicate_file_hash(create_document):
    document = await create_document()

    with pytest.raises(IntegrityError):
        await create_document(file_hash=document.file_hash)


@pytest.mark.asyncio
async def test_list_documents(create_document):
    await create_document()
    await create_document()
    await create_document()

    async with AsyncSessionLocal() as session:
        first_page = await document_repository.list_documents(
            session=session,
            offset=0,
            limit=2,
        )

        second_page = await document_repository.list_documents(
            session=session,
            offset=2,
            limit=2,
        )

        assert len(first_page) == 2
        assert len(second_page) >= 1

        first_ids = {document.id for document in first_page}
        second_ids = {document.id for document in second_page}

        assert first_ids.isdisjoint(second_ids)


@pytest.mark.asyncio
async def test_count_documents(create_document):
    async with AsyncSessionLocal() as session:
        initial_count = await document_repository.count_documents(
            session=session,
        )

    await create_document()
    await create_document()

    async with AsyncSessionLocal() as session:
        final_count = await document_repository.count_documents(
            session=session,
        )

        assert final_count == initial_count + 2


@pytest.mark.asyncio
async def test_successful_ingestion(create_document):
    document = await create_document()

    async with AsyncSessionLocal() as session:
        async with session.begin():
            result = await document_repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.PROCESSING,
            )

            assert result.status == DocumentStatus.PROCESSING.value

    async with AsyncSessionLocal() as session:
        async with session.begin():
            result = await document_repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.COMPLETED,
                chunk_count=5,
            )

            assert result.status == DocumentStatus.COMPLETED.value
            assert result.chunk_count == 5
            assert result.processed_at is not None
            assert result.error_message is None


@pytest.mark.asyncio
async def test_failed_ingestion_and_retry(create_document):
    document = await create_document()

    async with AsyncSessionLocal() as session:
        async with session.begin():
            await document_repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.PROCESSING,
            )

            result = await document_repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.FAILED,
                error_message="Embedding generation failed.",
            )

            assert result.status == DocumentStatus.FAILED.value
            assert result.error_message is not None

    async with AsyncSessionLocal() as session:
        async with session.begin():
            result = await document_repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.PROCESSING,
            )

            assert result.status == DocumentStatus.PROCESSING.value
            assert result.error_message is None
            assert result.chunk_count == 0


@pytest.mark.asyncio
async def test_invalid_status_transition(create_document):
    document = await create_document()

    with pytest.raises(ValueError, match="Invalid status transition"):
        async with AsyncSessionLocal() as session:
            async with session.begin():
                await document_repository.update_status(
                    session=session,
                    document_id=document.id,
                    status=DocumentStatus.COMPLETED,
                    chunk_count=5,
                )


@pytest.mark.asyncio
async def test_completed_requires_chunks(create_document):
    document = await create_document()

    async with AsyncSessionLocal() as session:
        async with session.begin():
            await document_repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.PROCESSING,
            )

    with pytest.raises(ValueError, match="indexed chunks"):
        async with AsyncSessionLocal() as session:
            async with session.begin():
                await document_repository.update_status(
                    session=session,
                    document_id=document.id,
                    status=DocumentStatus.COMPLETED,
                    chunk_count=0,
                )


@pytest.mark.asyncio
async def test_concurrent_processing(create_document):
    document = await create_document()

    async def start_processing():
        try:
            async with AsyncSessionLocal() as session:
                async with session.begin():
                    await document_repository.update_status(
                        session=session,
                        document_id=document.id,
                        status=DocumentStatus.PROCESSING,
                    )

            return True

        except ValueError as exc:
            if "Invalid status transition" not in str(exc):
                raise

            return False

    results = await asyncio.gather(
        start_processing(),
        start_processing(),
    )

    assert results.count(True) == 1
    assert results.count(False) == 1

    async with AsyncSessionLocal() as session:
        result = await document_repository.get_document(
            session=session,
            document_id=document.id,
        )

        assert result is not None
        assert result.status == DocumentStatus.PROCESSING.value


@pytest.mark.asyncio
async def test_delete_requires_deleting_status(create_document):
    document = await create_document()

    with pytest.raises(ValueError, match="deleting status"):
        async with AsyncSessionLocal() as session:
            async with session.begin():
                await document_repository.delete_document(
                    session=session,
                    document_id=document.id,
                )


@pytest.mark.asyncio
async def test_delete_document(create_document):
    document = await create_document()

    async with AsyncSessionLocal() as session:
        async with session.begin():
            await document_repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.DELETING,
            )

            deleted = await document_repository.delete_document(
                session=session,
                document_id=document.id,
            )

            assert deleted is True

    async with AsyncSessionLocal() as session:
        result = await document_repository.get_document(
            session=session,
            document_id=document.id,
        )

        assert result is None


@pytest.mark.asyncio
async def test_delete_failure_and_retry(create_document):
    document = await create_document()

    async with AsyncSessionLocal() as session:
        async with session.begin():
            await document_repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.DELETING,
            )

            result = await document_repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.DELETE_FAILED,
                error_message="Object storage deletion failed.",
            )

            assert result.status == DocumentStatus.DELETE_FAILED.value

    async with AsyncSessionLocal() as session:
        async with session.begin():
            result = await document_repository.update_status(
                session=session,
                document_id=document.id,
                status=DocumentStatus.DELETING,
            )

            assert result.status == DocumentStatus.DELETING.value
            assert result.error_message is None