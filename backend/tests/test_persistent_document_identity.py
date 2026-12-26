from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest

from app.rag.ingestion.pipeline import DocumentIngestionPipeline
from app.rag.ingestion.ingestion_service import DocumentIngestionService
from app.rag.vectorstore.pinecone_document_store import (
    PineconeDocumentRepository,
)
from app.rag.ingestion.record_id import (
    PineconeRecordIdGenerator,
)


@pytest.fixture
def sample_file(tmp_path: Path) -> Path:

    file_path = tmp_path / "temporary_download.txt"

    content = "\n\n".join(
        f"Chapter {i}: Sample Academy provides JEE and NEET "
        "coaching with experienced faculty, regular assessments, "
        "study materials and doubt-clearing sessions."
        for i in range(30)
    )

    file_path.write_text(content, encoding="utf-8")

    return file_path


@pytest.fixture
def pipeline() -> DocumentIngestionPipeline:
    return DocumentIngestionPipeline()


@pytest.fixture
def record_id_generator() -> PineconeRecordIdGenerator:
    return PineconeRecordIdGenerator()


def test_persistent_document_id(sample_file, pipeline):

    document_id = uuid4()

    chunks = pipeline.ingest(
        file_path=sample_file,
        document_id=document_id,
    )

    assert len(chunks) > 1

    assert all(
        chunk.metadata["document_id"] == str(document_id)
        for chunk in chunks
    )


def test_original_filename_preserved(sample_file, pipeline):

    original_filename = "sample_academy.txt"

    chunks = pipeline.ingest(
        file_path=sample_file,
        document_id=uuid4(),
        filename=original_filename,
    )

    assert chunks

    assert all(
        chunk.metadata["source"] == original_filename
        for chunk in chunks
    )


def test_stable_record_ids_across_retries(
    sample_file,
    pipeline,
    record_id_generator,
):

    document_id = uuid4()

    first_chunks = pipeline.ingest(
        file_path=sample_file,
        document_id=document_id,
        filename="sample_academy.txt",
    )

    second_chunks = pipeline.ingest(
        file_path=sample_file,
        document_id=document_id,
        filename="sample_academy.txt",
    )

    first_ids = [
        record_id_generator.generate(chunk)
        for chunk in first_chunks
    ]

    second_ids = [
        record_id_generator.generate(chunk)
        for chunk in second_chunks
    ]

    assert first_ids
    assert first_ids == second_ids
    assert len(first_ids) == len(set(first_ids))


def test_different_documents_have_different_record_ids(
    sample_file,
    pipeline,
    record_id_generator,
):

    first_chunks = pipeline.ingest(
        file_path=sample_file,
        document_id=uuid4(),
    )

    second_chunks = pipeline.ingest(
        file_path=sample_file,
        document_id=uuid4(),
    )

    first_ids = {
        record_id_generator.generate(chunk)
        for chunk in first_chunks
    }

    second_ids = {
        record_id_generator.generate(chunk)
        for chunk in second_chunks
    }

    assert first_ids
    assert second_ids
    assert first_ids.isdisjoint(second_ids)


def test_standalone_ingestion_generates_uuid(
    sample_file,
    pipeline,
):

    chunks = pipeline.ingest(sample_file)

    assert chunks

    document_ids = {
        chunk.metadata["document_id"]
        for chunk in chunks
    }

    assert len(document_ids) == 1

    document_id = next(iter(document_ids))

    assert str(UUID(document_id)) == document_id


def test_uuid_string_is_normalized(sample_file, pipeline):

    document_id = uuid4()

    chunks = pipeline.ingest(
        file_path=sample_file,
        document_id=str(document_id).upper(),
    )

    assert chunks

    assert all(
        chunk.metadata["document_id"] == str(document_id)
        for chunk in chunks
    )


@pytest.mark.parametrize(
    "invalid_document_id",
    [
        "invalid-uuid",
        "",
        "123456",
    ],
)
def test_invalid_document_id_rejected(
    sample_file,
    pipeline,
    invalid_document_id,
):

    with pytest.raises(ValueError):
        pipeline.ingest(
            file_path=sample_file,
            document_id=invalid_document_id,
        )


def test_ingestion_service_preserves_identity(
    sample_file,
    pipeline,
):

    repository = Mock(spec=PineconeDocumentRepository)

    repository.upsert_documents.side_effect = (
        lambda chunks: len(chunks)
    )

    service = DocumentIngestionService(
        pipeline=pipeline,
        repository=repository,
    )

    document_id = uuid4()
    original_filename = "sample_academy.txt"

    result = service.ingest_file(
        file_path=sample_file,
        document_id=document_id,
        filename=original_filename,
    )

    assert result["document_id"] == str(document_id)
    assert result["filename"] == original_filename
    assert result["chunks_created"] > 0

    assert (
        result["chunks_created"]
        == result["records_upserted"]
    )

    repository.upsert_documents.assert_called_once()

    upserted_chunks = (
        repository.upsert_documents.call_args.args[0]
    )

    assert len(upserted_chunks) == result["chunks_created"]

    assert all(
        chunk.metadata["document_id"] == str(document_id)
        and chunk.metadata["source"] == original_filename
        for chunk in upserted_chunks
    )


def test_standalone_ingestion_service(
    sample_file,
    pipeline,
):

    repository = Mock(spec=PineconeDocumentRepository)

    repository.upsert_documents.side_effect = (
        lambda chunks: len(chunks)
    )

    service = DocumentIngestionService(
        pipeline=pipeline,
        repository=repository,
    )

    result = service.ingest_file(sample_file)

    assert str(UUID(result["document_id"])) == result["document_id"]
    assert result["filename"] == sample_file.name
    assert result["chunks_created"] > 0

    assert (
        result["chunks_created"]
        == result["records_upserted"]
    )