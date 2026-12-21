
from pathlib import Path

from docx import Document as DocxDocument
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P

from langchain_core.documents import Document

from app.rag.ingestion.loaders.base import BaseLoader


MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB


class DOCXLoader(BaseLoader):

    def load(self, file_path: Path) -> list[Document]:
        file_path = Path(file_path)

        if file_path.suffix.lower() != ".docx":
            raise ValueError(f"Unsupported file type: {file_path.suffix}")

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if not file_path.is_file():
            raise ValueError(f"Expected a file, received: {file_path}")

        if file_path.stat().st_size > MAX_FILE_SIZE:
            raise ValueError("DOCX file exceeds the maximum allowed size.")

        if file_path.stat().st_size == 0:
            raise ValueError("DOCX file is empty.")

        try:
            document = DocxDocument(str(file_path))
            documents = []

            for element in document.element.body.iterchildren():

                if isinstance(element, CT_P):
                    paragraph = Paragraph(element, document)
                    text = paragraph.text.strip()

                    if text:
                        documents.append(
                            Document(
                                page_content=text,
                                metadata={
                                    "source": file_path.name,
                                    "source_type": "docx",
                                    "content_type": "paragraph",
                                },
                            )
                        )

                elif isinstance(element, CT_Tbl):
                    table = Table(element, document)
                    rows = []

                    for row in table.rows:
                        cells = [
                            cell.text.strip()
                            for cell in row.cells
                        ]

                        if any(cells):
                            rows.append(" | ".join(cells))

                    if rows:
                        documents.append(
                            Document(
                                page_content="\n".join(rows),
                                metadata={
                                    "source": file_path.name,
                                    "source_type": "docx",
                                    "content_type": "table",
                                },
                            )
                        )

            if not documents:
                raise ValueError(
                    f"No extractable content found in DOCX: {file_path.name}"
                )

            return documents

        except (PackageNotFoundError, ValueError, KeyError) as exc:
            if isinstance(exc, ValueError) and str(exc).startswith(
                "No extractable content"
            ):
                raise

            raise ValueError(
                f"Invalid or corrupted DOCX file: {file_path.name}"
            ) from exc
