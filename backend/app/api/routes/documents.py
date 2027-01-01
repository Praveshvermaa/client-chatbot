import asyncio
import logging

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)


from app.api.dependencies import (
    get_current_admin,
    require_trusted_origin,
)
from app.config import settings

from app.documents.exceptions import (
    DocumentError,
    InvalidDocumentError,
    DuplicateDocumentError,
    DocumentNotFoundError,
    DocumentConflictError,
    DocumentProcessingError,
    DocumentDeletionError,
    DocumentFileUnavailableError,
)

from app.documents.service import (
    DocumentManagementService,
    get_document_management_service,
)

from app.documents.validators import document_validator

from app.models.document import DocumentStatus

from app.schemas.document import (
    DocumentResponse,
    DocumentListResponse,
    DocumentDownloadResponse,
)


logger = logging.getLogger(__name__)


documents_router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
    dependencies=[
        Depends(get_current_admin),
        Depends(require_trusted_origin),
    ],
)

DocumentServiceDependency = Annotated[
    DocumentManagementService,
    Depends(get_document_management_service),
]


UPLOAD_CHUNK_SIZE = 1024 * 1024


# ---------------------------------------------------------
# Exception mapping
# ---------------------------------------------------------


def map_document_error(
    exc: DocumentError,
) -> HTTPException:

    if isinstance(exc, InvalidDocumentError):
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    if isinstance(exc, DuplicateDocumentError):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Document already exists.",
                "document_id": str(exc.document_id),
            },
        )

    if isinstance(exc, DocumentNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )

    if isinstance(
        exc,
        (
            DocumentConflictError,
            DocumentFileUnavailableError,
        ),
    ):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    if isinstance(exc, DocumentProcessingError):
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        )

    if isinstance(exc, DocumentDeletionError):
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        )

    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Document operation failed.",
    )


# ---------------------------------------------------------
# Save uploaded file
# ---------------------------------------------------------


async def save_uploaded_file(
    upload: UploadFile,
    destination: Path,
) -> None:

    total_bytes = 0

    await upload.seek(0)

    with destination.open("wb") as output:

        while chunk := await upload.read(UPLOAD_CHUNK_SIZE):

            total_bytes += len(chunk)

            if total_bytes > settings.max_document_size_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=(
                        "Document exceeds the maximum allowed "
                        f"size of {settings.max_document_size_mb} MB."
                    ),
                )

            await asyncio.to_thread(
                output.write,
                chunk,
            )

    if total_bytes == 0:
        raise InvalidDocumentError(
            "Document file cannot be empty."
        )


# ---------------------------------------------------------
# Upload document
# ---------------------------------------------------------


@documents_router.post(
    "",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    service: DocumentServiceDependency,
    file: UploadFile = File(...),
) -> DocumentResponse:

    try:

        filename = document_validator.validate_filename(
            file.filename or ""
        )

        if (
            file.size is not None
            and file.size > settings.max_document_size_bytes
        ):
            raise HTTPException(
                status_code=413,
                detail=(
                    "Document exceeds the maximum allowed "
                    f"size of {settings.max_document_size_mb} MB."
                ),
            )

        with TemporaryDirectory(
            prefix="document_upload_"
        ) as temp_dir:

            suffix = Path(filename).suffix.lower()

            file_path = (
                Path(temp_dir) / f"document{suffix}"
            )

            await save_uploaded_file(
                upload=file,
                destination=file_path,
            )

            document = await service.upload_document(
                file_path=file_path,
                filename=filename,
            )

            return DocumentResponse.model_validate(document)

    except DocumentError as exc:

        raise map_document_error(exc) from exc

    finally:

        await file.close()


# ---------------------------------------------------------
# List documents
# ---------------------------------------------------------


@documents_router.get(
    "",
    response_model=DocumentListResponse,
)
async def list_documents(
    service: DocumentServiceDependency,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    document_status: Annotated[
        DocumentStatus | None,
        Query(alias="status"),
    ] = None,
) -> DocumentListResponse:

    try:

        documents, total = await service.list_documents(
            offset=offset,
            limit=limit,
            status=document_status,
        )

        return DocumentListResponse(
            documents=[
                DocumentResponse.model_validate(document)
                for document in documents
            ],
            total=total,
            offset=offset,
            limit=limit,
        )

    except DocumentError as exc:

        raise map_document_error(exc) from exc


# ---------------------------------------------------------
# Get document
# ---------------------------------------------------------


@documents_router.get(
    "/{document_id}",
    response_model=DocumentResponse,
)
async def get_document(
    document_id: UUID,
    service: DocumentServiceDependency,
) -> DocumentResponse:

    try:

        document = await service.get_document(
            document_id=document_id,
        )

        return DocumentResponse.model_validate(document)

    except DocumentError as exc:

        raise map_document_error(exc) from exc


# ---------------------------------------------------------
# Retry document
# ---------------------------------------------------------


@documents_router.post(
    "/{document_id}/retry",
    response_model=DocumentResponse,
)
async def retry_document(
    document_id: UUID,
    service: DocumentServiceDependency,
) -> DocumentResponse:

    try:

        document = await service.retry_document(
            document_id=document_id,
        )

        return DocumentResponse.model_validate(document)

    except DocumentError as exc:

        raise map_document_error(exc) from exc


# ---------------------------------------------------------
# Delete document
# ---------------------------------------------------------


@documents_router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def delete_document(
    document_id: UUID,
    service: DocumentServiceDependency,
) -> Response:

    try:

        await service.delete_document(
            document_id=document_id,
        )

        return Response(
            status_code=status.HTTP_204_NO_CONTENT,
        )

    except DocumentError as exc:

        raise map_document_error(exc) from exc


# ---------------------------------------------------------
# Generate document download URL
# ---------------------------------------------------------


@documents_router.get(
    "/{document_id}/download",
    response_model=DocumentDownloadResponse,
)
async def download_document(
    document_id: UUID,
    service: DocumentServiceDependency,
    response: Response,
    expires_in: Annotated[
        int,
        Query(ge=1, le=3600),
    ] = 300,
) -> DocumentDownloadResponse:

    try:

        document = await service.get_document(
            document_id=document_id,
        )

        download_url = await service.get_download_url(
            document_id=document_id,
            expires_in=expires_in,
        )

        response.headers["Cache-Control"] = "no-store"

        return DocumentDownloadResponse(
            document_id=document.id,
            filename=document.filename,
            download_url=download_url,
            expires_in=expires_in,
        )

    except DocumentError as exc:

        raise map_document_error(exc) from exc