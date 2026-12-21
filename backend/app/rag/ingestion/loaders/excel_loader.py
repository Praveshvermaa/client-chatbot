
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from langchain_core.documents import Document

from app.rag.ingestion.loaders.base import BaseLoader


MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB


class ExcelLoader(BaseLoader):

    def load(self, file_path: Path) -> list[Document]:
        file_path = Path(file_path)

        if file_path.suffix.lower() != ".xlsx":
            raise ValueError(f"Unsupported file type: {file_path.suffix}")

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if not file_path.is_file():
            raise ValueError(f"Expected a file, received: {file_path}")

        if file_path.stat().st_size > MAX_FILE_SIZE:
            raise ValueError("Excel file exceeds the maximum allowed size.")

        if file_path.stat().st_size == 0:
            raise ValueError("Excel file is empty.")

        workbook = None

        try:
            workbook = load_workbook(
                filename=file_path,
                read_only=True,
                data_only=True,
            )

            documents = []

            for worksheet in workbook.worksheets:
                rows = []
                headers = None

                for row in worksheet.iter_rows(values_only=True):
                    values = [
                        str(value).strip() if value is not None else ""
                        for value in row
                    ]

                    if not any(values):
                        continue

                    if headers is None:
                        headers = values
                        continue

                    row_data = []

                    for header, value in zip(headers, values):
                        if value:
                            column_name = header or "Column"
                            row_data.append(f"{column_name}: {value}")

                    if row_data:
                        rows.append(" | ".join(row_data))

                if rows:
                    documents.append(
                        Document(
                            page_content=(
                                f"Sheet: {worksheet.title}\n"
                                + "\n".join(rows)
                            ),
                            metadata={
                                "source": file_path.name,
                                "source_type": "xlsx",
                                "sheet_name": worksheet.title,
                            },
                        )
                    )

            if not documents:
                raise ValueError(
                    f"No extractable content found in Excel: {file_path.name}"
                )

            return documents

        except (InvalidFileException, OSError, ValueError, KeyError) as exc:
            if isinstance(exc, ValueError) and str(exc).startswith(
                "No extractable content"
            ):
                raise

            raise ValueError(
                f"Invalid or corrupted Excel file: {file_path.name}"
            ) from exc

        finally:
            if workbook is not None:
                workbook.close()
