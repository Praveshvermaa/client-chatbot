from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4


@dataclass(frozen=True, slots=True)
class DocumentIdentity:
    document_id: str
    filename: str


class DocumentIdentityManager:

    def create_identity(
        self,
        file_path: Path,
        document_id: UUID | str | None = None,
        filename: str | None = None,
    ) -> DocumentIdentity:

        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(
                f"File not found: {file_path}"
            )

        if not file_path.is_file():
            raise ValueError(
                "Provided path must be a file."
            )

        if document_id is None:
            resolved_id = uuid4()

        elif isinstance(document_id, UUID):
            resolved_id = document_id

        elif isinstance(document_id, str):
            try:
                resolved_id = UUID(document_id)
            except ValueError as exc:
                raise ValueError(
                    "Invalid document UUID."
                ) from exc

        else:
            raise TypeError(
                "Document ID must be a UUID or string."
            )

        resolved_filename = (
            file_path.name if filename is None else filename
        )

        if not isinstance(resolved_filename, str):
            raise TypeError("Filename must be a string.")

        if not resolved_filename.strip():
            raise ValueError("Filename cannot be empty.")

        if (
            "/" in resolved_filename
            or "\\" in resolved_filename
            or "\x00" in resolved_filename
            or resolved_filename in {".", ".."}
        ):
            raise ValueError("Invalid filename.")

        if len(resolved_filename) > 255:
            raise ValueError(
                "Filename cannot exceed 255 characters."
            )

        return DocumentIdentity(
            document_id=str(resolved_id),
            filename=resolved_filename,
        )


document_identity_manager = DocumentIdentityManager()