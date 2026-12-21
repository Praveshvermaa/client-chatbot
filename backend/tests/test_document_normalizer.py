
import pytest

from langchain_core.documents import Document

from app.rag.ingestion.document_normalizer import DocumentNormalizer


@pytest.fixture
def normalizer():
    return DocumentNormalizer()


def test_normalize_whitespace(normalizer):
    documents = [
        Document(
            page_content="  Sample   Academy  \r\n\r\n\r\n JEE   Coaching  ",
            metadata={"source": "sample.txt"},
        )
    ]

    result = normalizer.normalize(documents)

    assert result[0].page_content == "Sample Academy\n\nJEE Coaching"


def test_preserve_fees_and_symbols(normalizer):
    documents = [
        Document(
            page_content="JEE Classroom Fee: ₹95,000/year",
            metadata={"source": "fees.txt"},
        )
    ]

    result = normalizer.normalize(documents)

    assert result[0].page_content == "JEE Classroom Fee: ₹95,000/year"


def test_remove_null_characters(normalizer):
    documents = [
        Document(
            page_content="Sample\x00 Academy",
            metadata={"source": "sample.txt"},
        )
    ]

    result = normalizer.normalize(documents)

    assert result[0].page_content == "Sample Academy"


def test_skip_empty_documents(normalizer):
    documents = [
        Document(
            page_content="   \n  ",
            metadata={"source": "empty.txt"},
        )
    ]

    assert normalizer.normalize(documents) == []


def test_preserve_metadata(normalizer):
    documents = [
        Document(
            page_content="JEE course information",
            metadata={
                "source": "courses.pdf",
                "source_type": "pdf",
                "page": 3,
                "unused": None,
            },
        )
    ]

    result = normalizer.normalize(documents)

    assert result[0].metadata == {
        "source": "courses.pdf",
        "source_type": "pdf",
        "page": 3,
    }


def test_reject_invalid_document(normalizer):
    with pytest.raises(TypeError):
        normalizer.normalize(["not a Document"])


def test_reject_invalid_input(normalizer):
    with pytest.raises(TypeError):
        normalizer.normalize("not a list")
