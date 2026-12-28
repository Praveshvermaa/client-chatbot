import hashlib
import mimetypes
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from app.config import settings
from app.documents.exceptions import InvalidDocumentError
from app.rag.ingestion.loaders.registry import (
    LoaderRegistry,
    loader_registry,
)


@dataclass(frozen=True, slots=True)
class ValidatedDocument:
    filename: str
    content_type: str
    file_size: int
    file_hash: str


class DocumentValidator:

    HASH_CHUNK_SIZE = 1024 * 1024

    def __init__(
        self,
        registry: LoaderRegistry | None = None,
        max_file_size: int | None = None,
    ) -> None:

        self.registry = (
            registry
            if registry is not None
            else loader_registry
        )

        self.max_file_size = (
            max_file_size
            if max_file_size is not None
            else settings.max_document_size_bytes
        )

        if (
            isinstance(self.max_file_size, bool)
            or not isinstance(self.max_file_size, int)
            or self.max_file_size <= 0
        ):
            raise ValueError(
                "Maximum file size must be a positive integer."
            )

    def validate_filename(self, filename: str) -> str:

        if not isinstance(filename, str):
            raise InvalidDocumentError(
                "Filename must be a string."
            )

        filename = filename.strip()

        if not filename or filename in {".", ".."}:
            raise InvalidDocumentError(
                "Filename cannot be empty or invalid."
            )

        if len(filename) > 255:
            raise InvalidDocumentError(
                "Filename cannot exceed 255 characters."
            )

        if any(char in filename for char in '/\\:*?"<>|'):
            raise InvalidDocumentError(
                "Filename contains invalid characters."
            )

        if any(
            ord(char) < 32 or ord(char) == 127
            for char in filename
        ):
            raise InvalidDocumentError(
                "Filename contains control characters."
            )

        if filename.endswith("."):
            raise InvalidDocumentError(
                "Filename cannot end with a period."
            )

        try:
            self.registry.get_loader(Path(filename))

        except ValueError as exc:
            raise InvalidDocumentError(
                "Unsupported document format."
            ) from exc

        return filename

    def validate(
        self,
        file_path: Path,
        filename: str | None = None,
    ) -> ValidatedDocument:

        file_path = Path(file_path)

        filename = self.validate_filename(
            filename if filename is not None else file_path.name
        )

        if not file_path.is_file():
            raise InvalidDocumentError(
                "Document file does not exist or is not a file."
            )

        if file_path.suffix.lower() != Path(filename).suffix.lower():
            raise InvalidDocumentError(
                "Local file extension does not match "
                "the original filename."
            )

        try:
            file_size = file_path.stat().st_size

            self._validate_file_size(file_size)

            file_hash, actual_size = self._calculate_file_hash(
                file_path
            )

        except OSError as exc:
            raise InvalidDocumentError(
                "Unable to read document file."
            ) from exc

        if actual_size != file_size:
            raise InvalidDocumentError(
                "Document size changed during validation."
            )

        content_type = self._resolve_content_type(filename)

        return ValidatedDocument(
            filename=filename,
            content_type=content_type,
            file_size=actual_size,
            file_hash=file_hash,
        )

    def _validate_file_size(self, file_size: int) -> None:

        if file_size <= 0:
            raise InvalidDocumentError(
                "Document file cannot be empty."
            )

        if file_size > self.max_file_size:
            raise InvalidDocumentError(
                f"Document exceeds the maximum allowed size "
                f"of {self.max_file_size} bytes."
            )

    def _calculate_file_hash(
        self,
        file_path: Path,
    ) -> tuple[str, int]:

        sha256 = hashlib.sha256()
        total_bytes = 0

        with file_path.open("rb") as file:

            while chunk := file.read(self.HASH_CHUNK_SIZE):

                total_bytes += len(chunk)

                self._validate_file_size(total_bytes)

                sha256.update(chunk)

        self._validate_file_size(total_bytes)

        return sha256.hexdigest(), total_bytes

    @staticmethod
    def _resolve_content_type(filename: str) -> str:

        content_type, _ = mimetypes.guess_type(filename)

        return content_type or "application/octet-stream"

    def generate_object_key(
        self,
        document_id: UUID,
        filename: str,
    ) -> str:

        if not isinstance(document_id, UUID):
            raise TypeError(
                "document_id must be a UUID instance."
            )

        filename = self.validate_filename(filename)

        return f"knowledge/{document_id}/{filename}"


document_validator = DocumentValidator()