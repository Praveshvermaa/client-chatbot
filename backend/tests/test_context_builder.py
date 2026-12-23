import pytest

from app.rag.generation.context_builder import (
    ContextBuilder,
    ContextBuildResult,
)


def make_document(
    record_id="doc1_0_0",
    text="JEE course fee is Rs. 45,000.",
    source="fees.pdf",
    score=0.95,
):
    return {
        "id": record_id,
        "text": text,
        "metadata": {
            "document_id": "doc1",
            "source": source,
            "document_index": 0,
            "chunk_index": 0,
        },
        "rerank_score": score,
    }


def test_build_context():

    builder = ContextBuilder()

    result = builder.build([make_document()])

    assert isinstance(result, ContextBuildResult)
    assert "[S1]" in result.context
    assert "Source: fees.pdf" in result.context
    assert "JEE course fee" in result.context
    assert len(result.sources) == 1


def test_empty_documents():

    result = ContextBuilder().build([])

    assert result.context == ""
    assert result.sources == []


def test_preserves_retrieval_order():

    documents = [
        make_document("id1", "First document", score=0.95),
        make_document("id2", "Second document", score=0.85),
        make_document("id3", "Third document", score=0.75),
    ]

    result = ContextBuilder().build(documents)

    assert [source["record_id"] for source in result.sources] == [
        "id1",
        "id2",
        "id3",
    ]


def test_duplicate_record_ids():

    documents = [
        make_document("id1", "First document"),
        make_document("id1", "Another document"),
    ]

    result = ContextBuilder().build(documents)

    assert len(result.sources) == 1
    assert "Another document" not in result.context


def test_duplicate_text():

    documents = [
        make_document("id1", "Same document"),
        make_document("id2", "Same document"),
    ]

    result = ContextBuilder().build(documents)

    assert len(result.sources) == 1


def test_duplicate_text_with_whitespace():

    documents = [
        make_document("id1", "JEE course details"),
        make_document("id2", "JEE   course\n details"),
    ]

    result = ContextBuilder().build(documents)

    assert len(result.sources) == 1


def test_max_chunks():

    builder = ContextBuilder(max_chunks=2)

    documents = [
        make_document(f"id{i}", f"Document {i}")
        for i in range(5)
    ]

    result = builder.build(documents)

    assert len(result.sources) == 2
    assert "[S3]" not in result.context


def test_context_character_limit():

    builder = ContextBuilder(max_context_chars=100)

    documents = [
        make_document(f"id{i}", "x" * 40 + str(i))
        for i in range(5)
    ]

    result = builder.build(documents)

    assert len(result.context) <= 100
    assert len(result.sources) == 1


def test_skip_oversized_document():

    builder = ContextBuilder(max_context_chars=100)

    documents = [
        make_document("id1", "x" * 200),
        make_document("id2", "Admission is open."),
    ]

    result = builder.build(documents)

    assert len(result.sources) == 1
    assert result.sources[0]["record_id"] == "id2"
    assert result.sources[0]["reference"] == "S1"


def test_source_references():

    documents = [
        make_document("id1", "Course fees"),
        make_document("id2", "Course duration"),
    ]

    result = ContextBuilder().build(documents)

    assert result.sources[0]["reference"] == "S1"
    assert result.sources[1]["reference"] == "S2"


def test_preserves_metadata():

    document = make_document()

    result = ContextBuilder().build([document])

    source = result.sources[0]

    assert source["metadata"] == document["metadata"]
    assert source["metadata"] is not document["metadata"]
    assert source["rerank_score"] == 0.95
    assert source["record_id"] == document["id"]


def test_missing_source():

    document = make_document()
    document["metadata"] = {}

    result = ContextBuilder().build([document])

    assert "Source: Unknown" in result.context


@pytest.mark.parametrize(
    "document",
    [
        {"text": "Valid text"},
        {"id": "", "text": "Valid text"},
        {"id": "id1", "text": ""},
        {"id": "id1", "text": "   "},
        {"id": "id1", "text": None},
    ],
)
def test_invalid_document(document):

    with pytest.raises(ValueError):
        ContextBuilder().build([document])


def test_invalid_documents_type():

    with pytest.raises(TypeError):
        ContextBuilder().build("invalid")


def test_invalid_document_type():

    with pytest.raises(TypeError):
        ContextBuilder().build(["invalid"])


def test_invalid_metadata():

    document = make_document()
    document["metadata"] = "invalid"

    with pytest.raises(TypeError):
        ContextBuilder().build([document])


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "10"])
def test_invalid_max_chunks(value):

    with pytest.raises(ValueError):
        ContextBuilder(max_chunks=value)


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "100"])
def test_invalid_context_limit(value):

    with pytest.raises(ValueError):
        ContextBuilder(max_context_chars=value)