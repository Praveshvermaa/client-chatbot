
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4


@dataclass(frozen=True, slots=True)
class DocumentIdentity:
    document_id: str
    filename: str


class DocumentIdentityManager:

    def create_identity(
        self,
        file_path: Path,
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

        return DocumentIdentity(
            document_id=str(uuid4()),
            filename=file_path.name,
        )


document_identity_manager = DocumentIdentityManager()
