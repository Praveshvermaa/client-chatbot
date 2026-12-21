
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from langchain_core.documents import Document

from app.rag.ingestion.loaders.base import BaseLoader


MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB
MAX_PAGES = 500


class PDFLoader(BaseLoader):

    def load(self, file_path: Path) -> list[Document]:
        file_path = Path(file_path)

        if file_path.suffix.lower() != ".pdf":
            raise ValueError(f"Unsupported file type: {file_path.suffix}")

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if not file_path.is_file():
            raise ValueError(f"Expected a file, received: {file_path}")

        if file_path.stat().st_size > MAX_FILE_SIZE:
            raise ValueError("PDF file exceeds the maximum allowed size.")

        if file_path.stat().st_size == 0:
            raise ValueError("PDF file is empty.")

        try:
            reader = PdfReader(str(file_path), strict=False)

            if reader.is_encrypted:
                raise ValueError("Encrypted PDF files are not supported.")

            if len(reader.pages) > MAX_PAGES:
                raise ValueError("PDF exceeds the maximum allowed page count.")

            documents = []

            for page_number, page in enumerate(reader.pages, start=1):
                text = page.extract_text()

                if not text or not text.strip():
                    continue

                documents.append(
                    Document(
                        page_content=text.strip(),
                        metadata={
                            "source": file_path.name,
                            "source_type": "pdf",
                            "page": page_number,
                        },
                    )
                )

            if not documents:
                raise ValueError(
                    "No extractable text found in PDF. "
                    "Scanned PDFs may require OCR."
                )

            return documents

        except PdfReadError as exc:
            raise ValueError(f"Invalid or corrupted PDF: {file_path.name}") from exc
