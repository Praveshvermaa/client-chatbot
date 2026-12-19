
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.rag.ingestion.loaders.base import BaseLoader


class PDFLoader(BaseLoader):

    MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB
    MAX_PAGES = 500

    def load(self, file_path: Path) -> list[dict]:

        file_path = Path(file_path)

        # 1. Validate file existence
        if not file_path.exists():
            raise FileNotFoundError(
                f"File not found: {file_path}"
            )

        if not file_path.is_file():
            raise ValueError(
                f"Expected a file: {file_path}"
            )

        # 2. Validate extension
        if file_path.suffix.lower() != ".pdf":
            raise ValueError(
                f"Unsupported file type: {file_path.suffix}"
            )

        # 3. Validate file size
        file_size = file_path.stat().st_size

        if file_size == 0:
            raise ValueError("PDF file is empty.")

        if file_size > self.MAX_FILE_SIZE:
            raise ValueError(
                "PDF exceeds maximum allowed size of 25 MB."
            )

        try:
            # 4. Read PDF
            reader = PdfReader(str(file_path), strict=False)

            if reader.is_encrypted:
                raise ValueError(
                    f"Encrypted PDF is not supported: {file_path.name}"
                )

            # 5. Validate page count
            if len(reader.pages) > self.MAX_PAGES:
                raise ValueError(
                    f"PDF exceeds maximum allowed pages: {self.MAX_PAGES}"
                )

            documents = []

            # 6. Extract text page by page
            for page_number, page in enumerate(
                reader.pages, start=1
            ):

                text = page.extract_text()

                if not text or not text.strip():
                    continue

                documents.append({
                    "text": text.strip(),
                    "metadata": {
                        "source": file_path.name,
                        "source_type": "pdf",
                        "page": page_number
                    }
                })

            if not documents:
                raise ValueError(
                    f"No extractable text found in PDF: {file_path.name}. "
                    "The PDF may be scanned or image-based."
                )

            return documents

        except PdfReadError as exc:
            raise ValueError(
                f"Unable to read PDF: {file_path.name}"
            ) from exc
