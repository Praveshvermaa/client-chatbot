
import pytest

from langchain_core.documents import Document

from app.rag.ingestion.chunker import DocumentChunker


def test_chunks_long_document():
    chunker = DocumentChunker(
        chunk_size=100,
        chunk_overlap=20,
    )

    documents = [
        Document(
            page_content="This is a sample sentence. " * 30,
            metadata={"source": "sample.txt"},
        )
    ]

    chunks = chunker.chunk_documents(documents)

    assert len(chunks) > 1

    for chunk in chunks:
        assert isinstance(chunk, Document)
        assert len(chunk.page_content) <= 100
        assert chunk.metadata["source"] == "sample.txt"
        assert "chunk_index" in chunk.metadata
        assert "chunk_size" in chunk.metadata


def test_preserves_metadata():
    chunker = DocumentChunker(chunk_size=100, chunk_overlap=10)

    documents = [
        Document(
            page_content="JEE classroom course information.",
            metadata={
                "source": "fees.pdf",
                "page": 2,
                "source_type": "pdf",
            },
        )
    ]

    chunks = chunker.chunk_documents(documents)

    assert chunks[0].metadata["source"] == "fees.pdf"
    assert chunks[0].metadata["page"] == 2
    assert chunks[0].metadata["source_type"] == "pdf"


def test_empty_document_list():
    chunker = DocumentChunker()

    assert chunker.chunk_documents([]) == []


def test_skips_empty_documents():
    chunker = DocumentChunker()

    documents = [
        Document(page_content="   ", metadata={"source": "empty.txt"})
    ]

    assert chunker.chunk_documents(documents) == []


def test_invalid_chunk_size():
    with pytest.raises(ValueError):
        DocumentChunker(chunk_size=0)


def test_invalid_overlap():
    with pytest.raises(ValueError):
        DocumentChunker(chunk_size=100, chunk_overlap=100)


def test_rejects_invalid_document():
    chunker = DocumentChunker()

    with pytest.raises(TypeError):
        chunker.chunk_documents(["not a document"])
