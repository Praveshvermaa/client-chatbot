
from pathlib import Path

from langchain_core.documents import Document

from app.rag.ingestion.loaders.base import BaseLoader
from app.rag.ingestion.loaders.text_loader import TextLoader
from app.rag.ingestion.loaders.pdf_loader import PDFLoader
from app.rag.ingestion.loaders.docx_loader import DOCXLoader
from app.rag.ingestion.loaders.excel_loader import ExcelLoader


class LoaderRegistry:

    def __init__(self):
        self._loaders: dict[str, BaseLoader] = {
            ".txt": TextLoader(),
            ".md": TextLoader(),
            ".pdf": PDFLoader(),
            ".docx": DOCXLoader(),
            ".xlsx": ExcelLoader(),
        }

    def get_loader(self, file_path: Path) -> BaseLoader:
        file_path = Path(file_path)
        extension = file_path.suffix.lower()

        loader = self._loaders.get(extension)

        if loader is None:
            raise ValueError(
                f"Unsupported file format: {extension or 'unknown'}"
            )

        return loader

    def load(self, file_path: Path) -> list[Document]:
        file_path = Path(file_path)
        loader = self.get_loader(file_path)

        return loader.load(file_path)


loader_registry = LoaderRegistry()
