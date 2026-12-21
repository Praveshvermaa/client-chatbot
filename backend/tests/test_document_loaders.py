
from pathlib import Path

import pytest
from docx import Document
from openpyxl import Workbook
from pypdf import PdfWriter

from app.rag.ingestion.loaders.text_loader import TextLoader
from app.rag.ingestion.loaders.docx_loader import DOCXLoader
from app.rag.ingestion.loaders.excel_loader import ExcelLoader
from app.rag.ingestion.loaders.pdf_loader import PDFLoader


def test_text_loader(tmp_path):
    file_path = tmp_path / "sample.txt"
    file_path.write_text(
        "Sample Academy provides JEE coaching.",
        encoding="utf-8"
    )

    documents = TextLoader().load(file_path)

    assert len(documents) == 1
    assert "JEE coaching" in documents[0].page_content
    assert documents[0].metadata["source"] == "sample.txt"
    assert documents[0].metadata["source_type"] == "txt"


def test_docx_loader(tmp_path):
    file_path = tmp_path / "sample.docx"

    document = Document()
    document.add_paragraph("Sample Academy")
    document.add_paragraph("JEE Classroom Fee: ₹95,000")

    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Course"
    table.rows[0].cells[1].text = "Fee"

    row = table.add_row()
    row.cells[0].text = "NEET"
    row.cells[1].text = "85000"

    document.save(file_path)

    documents = DOCXLoader().load(file_path)

    assert len(documents) == 3

    assert "JEE Classroom Fee" in documents[1].page_content
    assert documents[1].metadata["content_type"] == "paragraph"

    assert "Course | Fee" in documents[2].page_content
    assert documents[2].metadata["content_type"] == "table"
    

def test_excel_loader(tmp_path):
    file_path = tmp_path / "sample.xlsx"

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Course Fees"

    sheet.append(["Course", "Fee"])
    sheet.append(["JEE", 95000])
    sheet.append(["NEET", 85000])

    workbook.save(file_path)

    documents = ExcelLoader().load(file_path)

    assert len(documents) == 1
    assert "Course: JEE" in documents[0].page_content
    assert "Fee: 95000" in documents[0].page_content
    assert documents[0].metadata["sheet_name"] == "Course Fees"
    


def test_pdf_loader_rejects_empty_pdf(tmp_path):
    file_path = tmp_path / "empty.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)

    with file_path.open("wb") as file:
        writer.write(file)

    with pytest.raises(ValueError, match="No extractable text"):
        PDFLoader().load(file_path)


@pytest.mark.parametrize(
    "loader,file_name",
    [
        (TextLoader(), "missing.txt"),
        (PDFLoader(), "missing.pdf"),
        (DOCXLoader(), "missing.docx"),
        (ExcelLoader(), "missing.xlsx"),
    ],
)
def test_missing_file(loader, tmp_path, file_name):
    with pytest.raises(FileNotFoundError):
        loader.load(tmp_path / file_name)


@pytest.mark.parametrize(
    "loader,file_name",
    [
        (TextLoader(), "sample.pdf"),
        (PDFLoader(), "sample.txt"),
        (DOCXLoader(), "sample.pdf"),
        (ExcelLoader(), "sample.csv"),
    ],
)
def test_unsupported_extension(loader, tmp_path, file_name):
    file_path = tmp_path / file_name

    with pytest.raises(ValueError, match="Unsupported file type"):
        loader.load(file_path)
