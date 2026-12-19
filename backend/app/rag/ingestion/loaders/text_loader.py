
from pathlib import Path

from app.rag.ingestion.loaders.base import BaseLoader


class TextLoader(BaseLoader):

    def load(self, file_path: Path) -> list[dict]:
        if not file_path.exists():
            raise FileNotFoundError(
                f"File not found: {file_path}"
            )

        if not file_path.is_file():
            raise ValueError(
                f"Expected a file, received: {file_path}"
            )

        if file_path.suffix.lower() not in {".txt", ".md"}:
            raise ValueError(
                f"Unsupported file type: {file_path.suffix}"
            )

        try:
            text = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(
                f"Unable to decode file as UTF-8: {file_path.name}"
            ) from exc

        if not text.strip():
            raise ValueError(
                f"File is empty: {file_path.name}"
            )

        return [
            {
                "text": text,
                "metadata": {
                    "source": file_path.name,
                    "source_type": file_path.suffix.lower().lstrip("."),
                },
            }
        ]
