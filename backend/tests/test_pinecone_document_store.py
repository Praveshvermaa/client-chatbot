
from unittest.mock import MagicMock

import pytest
from langchain_core.documents import Document

from app.rag.vectorstore.pinecone_document_store import (
    PineconeBatchUpsertError,
    PineconeDocumentRepository,
)


@pytest.fixture
def mock_dependencies():
    store = MagicMock()
    embeddings = MagicMock()
    record_id_generator = MagicMock()

    store.connect.return_value = MagicMock()

    return store, embeddings, record_id_generator


@pytest.fixture
def repository(mock_dependencies):
    store, embeddings, record_id_generator = mock_dependencies

    return PineconeDocumentRepository(
        store=store,
        embeddings=embeddings,
        record_id_generator=record_id_generator,
    )


def create_document(content="Sample Academy offers Python courses.", **metadata):
    return Document(
        page_content=content,
        metadata=metadata,
    )


def test_upsert_documents_success(repository, mock_dependencies):
    store, embeddings, record_id_generator = mock_dependencies

    documents = [
        create_document(source="courses.pdf"),
        create_document(source="fees.pdf"),
    ]

    record_id_generator.generate.side_effect = ["record_1", "record_2"]

    embeddings.embed_documents.return_value = [
        [0.1, 0.2],
        [0.3, 0.4],
    ]

    index = store.connect.return_value
    index.documents.upsert.return_value.upserted_count = 2

    result = repository.upsert_documents(documents)

    assert result == 2

    embeddings.embed_documents.assert_called_once_with(
        [document.page_content for document in documents]
    )

    index.documents.upsert.assert_called_once()

    call_kwargs = index.documents.upsert.call_args.kwargs

    assert call_kwargs["namespace"]
    assert len(call_kwargs["documents"]) == 2

    first_record = call_kwargs["documents"][0]

    assert first_record["_id"] == "record_1"
    assert first_record["chunk_text"] == documents[0].page_content
    assert first_record["embedding"] == [0.1, 0.2]
    assert first_record["source"] == "courses.pdf"


def test_upsert_empty_documents_returns_zero(repository, mock_dependencies):
    store, embeddings, record_id_generator = mock_dependencies

    result = repository.upsert_documents([])

    assert result == 0
    embeddings.embed_documents.assert_not_called()
    store.connect.assert_not_called()
    record_id_generator.generate.assert_not_called()


def test_upsert_rejects_non_list_input(repository):
    with pytest.raises(TypeError):
        repository.upsert_documents("invalid")


def test_upsert_rejects_non_document_items(repository):
    with pytest.raises(TypeError):
        repository.upsert_documents(["not a Document"])


def test_upsert_rejects_empty_document_content(repository, mock_dependencies):
    _, embeddings, _ = mock_dependencies

    documents = [create_document(content="   ")]

    with pytest.raises(ValueError):
        repository.upsert_documents(documents)

    embeddings.embed_documents.assert_not_called()


def test_upsert_rejects_duplicate_record_ids(repository, mock_dependencies):
    _, embeddings, record_id_generator = mock_dependencies

    documents = [
        create_document(),
        create_document(),
    ]

    record_id_generator.generate.return_value = "duplicate_id"

    with pytest.raises(ValueError, match="Duplicate"):
        repository.upsert_documents(documents)

    embeddings.embed_documents.assert_not_called()


def test_upsert_rejects_embedding_count_mismatch(repository, mock_dependencies):
    _, embeddings, record_id_generator = mock_dependencies

    documents = [
        create_document(),
        create_document(),
    ]

    record_id_generator.generate.side_effect = ["record_1", "record_2"]
    embeddings.embed_documents.return_value = [[0.1, 0.2]]

    with pytest.raises(ValueError, match="Embedding count"):
        repository.upsert_documents(documents)


def test_upsert_rejects_invalid_batch_size(repository):
    documents = [create_document()]

    with pytest.raises(ValueError):
        repository.upsert_documents(documents, batch_size=0)

    with pytest.raises(ValueError):
        repository.upsert_documents(documents, batch_size=-1)

    with pytest.raises(ValueError):
        repository.upsert_documents(documents, batch_size=True)


def test_upsert_uses_multiple_batches(repository, mock_dependencies):
    store, embeddings, record_id_generator = mock_dependencies

    documents = [
        create_document(),
        create_document(),
        create_document(),
    ]

    record_id_generator.generate.side_effect = [
        "record_1",
        "record_2",
        "record_3",
    ]

    embeddings.embed_documents.return_value = [
        [0.1, 0.2],
        [0.3, 0.4],
        [0.5, 0.6],
    ]

    index = store.connect.return_value

    index.documents.upsert.side_effect = [
        MagicMock(upserted_count=2),
        MagicMock(upserted_count=1),
    ]

    result = repository.upsert_documents(
        documents,
        batch_size=2,
    )

    assert result == 3
    assert index.documents.upsert.call_count == 2


def test_upsert_reports_batch_failure(repository, mock_dependencies):
    store, embeddings, record_id_generator = mock_dependencies

    documents = [
        create_document(),
        create_document(),
        create_document(),
    ]

    record_id_generator.generate.side_effect = [
        "record_1",
        "record_2",
        "record_3",
    ]

    embeddings.embed_documents.return_value = [
        [0.1, 0.2],
        [0.3, 0.4],
        [0.5, 0.6],
    ]

    index = store.connect.return_value

    index.documents.upsert.side_effect = [
        MagicMock(upserted_count=2),
        RuntimeError("Pinecone unavailable"),
    ]

    with pytest.raises(PineconeBatchUpsertError) as exc_info:
        repository.upsert_documents(documents, batch_size=2)

    error = exc_info.value

    assert error.successful_records == 2
    assert error.failed_batch_start == 2
