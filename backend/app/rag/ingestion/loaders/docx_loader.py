
from pathlib import Path

from docx import Document
from docx.opc.exceptions import PackageNotFoundError

from app.rag.ingestion.loaders.base import BaseLoader


class DOCXLoader(BaseLoader):

    MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB

    def load(self, file_path: Path) -> list[dict]:

        file_path = Path(file_path)

        # Validate file
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if not file_path.is_file():
            raise ValueError(f"Expected a file: {file_path}")

        if file_path.suffix.lower() != ".docx":
            raise ValueError(
                f"Unsupported file type: {file_path.suffix}"
            )

        file_size = file_path.stat().st_size

        if file_size == 0:
            raise ValueError("DOCX file is empty.")

        if file_size > self.MAX_FILE_SIZE:
            raise ValueError("DOCX exceeds maximum allowed size of 25 MB.")

        try:
            document = Document(str(file_path))

        except (PackageNotFoundError, ValueError, KeyError) as exc:
            raise ValueError(
                f"Unable to read DOCX file: {file_path.name}"
            ) from exc

        documents = []

        # Extract paragraphs and tables in their original order.
        from docx.table import Table
        from docx.text.paragraph import Paragraph
        from docx.oxml.table import CT_Tbl
        from docx.oxml.text.paragraph import CT_P

        for element in document.element.body.iterchildren():

            if isinstance(element, CT_P):
                paragraph = Paragraph(element, document)

                text = paragraph.text.strip()

                if text:
                    documents.append({
                        "text": text,
                        "metadata": {
                            "source": file_path.name,
                            "source_type": "docx",
                            "content_type": "paragraph"
                        }
                    })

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
                    documents.append({
                        "text": "\n".join(rows),
                        "metadata": {
                            "source": file_path.name,
                            "source_type": "docx",
                            "content_type": "table"
                        }
                    })

        if not documents:
            raise ValueError(
                f"No extractable content found: {file_path.name}"
            )

        return documents
