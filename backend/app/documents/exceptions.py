from uuid import UUID


class DocumentError(Exception):
    """Base exception for document management errors."""


class InvalidDocumentError(DocumentError):
    """Raised when an uploaded document fails validation."""


class DuplicateDocumentError(DocumentError):
    """Raised when identical document content already exists."""

    def __init__(self, document_id: UUID) -> None:
        self.document_id = document_id

        super().__init__(
            f"A document with identical content already exists: "
            f"{document_id}"
        )


class DocumentNotFoundError(DocumentError):
    """Raised when a document does not exist."""

    def __init__(self, document_id: UUID) -> None:
        self.document_id = document_id

        super().__init__(
            f"Document not found: {document_id}"
        )


class DocumentConflictError(DocumentError):
    """Raised when the current document state prevents an operation."""


class DocumentProcessingError(DocumentError):
    """Raised when document processing fails."""


class DocumentDeletionError(DocumentError):
    """Raised when document deletion fails."""


class DocumentFileUnavailableError(DocumentError):
    """Raised when the original document file is unavailable."""