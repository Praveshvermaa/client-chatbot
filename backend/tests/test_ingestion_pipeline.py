
from langchain_core.documents import Document

from app.rag.ingestion.pipeline import DocumentIngestionPipeline


def test_pipeline_ingests_txt_file(tmp_path):
    file_path = tmp_path / "sample.txt"

    file_path.write_text(
        "JEE classroom course fees are ₹95,000 per year.",
        encoding="utf-8",
    )

    pipeline = DocumentIngestionPipeline()

    chunks = pipeline.ingest(file_path)

    assert len(chunks) > 0
    assert isinstance(chunks[0], Document)

    assert "JEE classroom" in chunks[0].page_content
    assert chunks[0].metadata["source"] == "sample.txt"
    assert chunks[0].metadata["source_type"] == "txt"
    assert chunks[0].metadata["chunk_index"] == 0


def test_pipeline_rejects_unsupported_file(tmp_path):
    file_path = tmp_path / "sample.csv"
    file_path.write_text("some data", encoding="utf-8")

    pipeline = DocumentIngestionPipeline()

    import pytest

    with pytest.raises(ValueError):
        pipeline.ingest(file_path)
