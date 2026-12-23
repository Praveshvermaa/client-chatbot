
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from app.rag.ingestion.ingestion_service import DocumentIngestionService
from langchain_core.documents import Document


@pytest.fixture
def mock_dependencies():
    pipeline = MagicMock()
    repository = MagicMock()

    service = DocumentIngestionService(
        pipeline=pipeline,
        repository=repository,
    )

    return service, pipeline, repository


def test_ingest_file_success(mock_dependencies):
    service, pipeline, repository = mock_dependencies

    file_path = Path("uploads/courses.pdf")

    chunks = [
        Document(page_content="Python course"),
        Document(page_content="Data Science course"),
    ]

    pipeline.ingest.return_value = chunks
    repository.upsert_documents.return_value = 2

    result = service.ingest_file(file_path)

    pipeline.ingest.assert_called_once_with(file_path)
    repository.upsert_documents.assert_called_once_with(chunks)

    assert result == {
        "filename": "courses.pdf",
        "chunks_created": 2,
        "records_upserted": 2,
    }


def test_ingest_empty_chunks(mock_dependencies):
    service, pipeline, repository = mock_dependencies

    pipeline.ingest.return_value = []

    result = service.ingest_file(Path("uploads/empty.pdf"))

    repository.upsert_documents.assert_not_called()

    assert result == {
        "filename": "empty.pdf",
        "chunks_created": 0,
        "records_upserted": 0,
    }


def test_ingest_propagates_pipeline_error(mock_dependencies):
    service, pipeline, repository = mock_dependencies

    pipeline.ingest.side_effect = ValueError("Unsupported file")

    with pytest.raises(ValueError, match="Unsupported file"):
        service.ingest_file(Path("uploads/file.xyz"))

    repository.upsert_documents.assert_not_called()


def test_ingest_propagates_repository_error(mock_dependencies):
    service, pipeline, repository = mock_dependencies

    chunks = [Document(page_content="Python course")]

    pipeline.ingest.return_value = chunks
    repository.upsert_documents.side_effect = RuntimeError(
        "Pinecone unavailable"
    )

    with pytest.raises(RuntimeError, match="Pinecone unavailable"):
        service.ingest_file(Path("uploads/courses.pdf"))


def test_ingest_converts_string_path_to_path(mock_dependencies):
    service, pipeline, repository = mock_dependencies

    pipeline.ingest.return_value = []
    
    service.ingest_file("uploads/courses.pdf")

    pipeline.ingest.assert_called_once_with(
        Path("uploads/courses.pdf")
    )
