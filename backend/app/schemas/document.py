from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.document import DocumentStatus


class DocumentResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID

    filename: str

    content_type: str

    file_size: int = Field(gt=0)

    status: DocumentStatus

    chunk_count: int = Field(ge=0)

    error_message: str | None = None

    created_at: datetime

    updated_at: datetime

    processed_at: datetime | None = None


class DocumentListResponse(BaseModel):

    documents: list[DocumentResponse]

    total: int = Field(ge=0)

    offset: int = Field(ge=0)

    limit: int = Field(ge=1, le=100)


class DocumentDownloadResponse(BaseModel):

    document_id: UUID

    filename: str

    download_url: str

    expires_in: int = Field(
        ge=1,
        le=3600,
    )