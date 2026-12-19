
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from app.rag.ingestion.loaders.base import BaseLoader


class ExcelLoader(BaseLoader):

    MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB

    def load(self, file_path: Path) -> list[dict]:

        file_path = Path(file_path)

        # 1. Validate file
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if not file_path.is_file():
            raise ValueError(f"Expected a file: {file_path}")

        if file_path.suffix.lower() != ".xlsx":
            raise ValueError(
                f"Unsupported file type: {file_path.suffix}"
            )

        file_size = file_path.stat().st_size

        if file_size == 0:
            raise ValueError("Excel file is empty.")

        if file_size > self.MAX_FILE_SIZE:
            raise ValueError(
                "Excel file exceeds maximum allowed size of 25 MB."
            )

        try:
            workbook = load_workbook(
                filename=file_path,
                read_only=True,
                data_only=True
            )

            documents = []

            for worksheet in workbook.worksheets:

                rows = worksheet.iter_rows(values_only=True)

                # First non-empty row is treated as the header.
                headers = None
                extracted_rows = []

                for row in rows:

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

                    for index, value in enumerate(values):

                        if not value:
                            continue

                        column_name = (
                            headers[index]
                            if index < len(headers) and headers[index]
                            else f"Column_{index + 1}"
                        )

                        row_data.append(f"{column_name}: {value}")

                    if row_data:
                        extracted_rows.append(
                            " | ".join(row_data)
                        )

                if extracted_rows:

                    text = (
                        f"Sheet: {worksheet.title}\n"
                        + "\n".join(extracted_rows)
                    )

                    documents.append({
                        "text": text,
                        "metadata": {
                            "source": file_path.name,
                            "source_type": "xlsx",
                            "sheet_name": worksheet.title
                        }
                    })

            workbook.close()

        except (InvalidFileException, OSError, ValueError, KeyError) as exc:
            raise ValueError(
                f"Unable to read Excel file: {file_path.name}"
            ) from exc

        if not documents:
            raise ValueError(
                f"No extractable data found: {file_path.name}"
            )

        return documents
