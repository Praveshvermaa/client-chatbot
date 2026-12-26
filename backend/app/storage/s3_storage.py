from functools import lru_cache
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import settings
from app.storage.base import StorageService


class S3StorageService(StorageService):
    """
    S3-compatible object storage implementation.

    Supports Neon Object Storage and other compatible providers.
    """

    def __init__(self) -> None:
        self.bucket_name = settings.aws_bucket_name

        self.client = boto3.client(
            service_name="s3",
            endpoint_url=settings.aws_endpoint_url_s3,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=(
                settings.aws_secret_access_key.get_secret_value()
            ),
            region_name=settings.aws_region,
            config=Config(
                signature_version="s3v4",
                connect_timeout=10,
                read_timeout=60,
                max_pool_connections=10,
                retries={
                    "total_max_attempts": 3,
                    "mode": "standard",
                },
                s3={
                    "addressing_style": "path",
                },
            ),
        )

    @staticmethod
    def _validate_object_key(object_key: str) -> None:
        if not isinstance(object_key, str):
            raise TypeError("Object key must be a string.")

        if not object_key.strip():
            raise ValueError("Object key cannot be empty.")

        if object_key.startswith("/"):
            raise ValueError("Object key cannot start with '/'.")

        if len(object_key.encode("utf-8")) > 1024:
            raise ValueError("Object key exceeds maximum length.")

    def upload_file(
        self,
        file_path: Path,
        object_key: str,
        content_type: str | None = None,
    ) -> None:

        self._validate_object_key(object_key)

        file_path = Path(file_path)

        if not file_path.is_file():
            raise FileNotFoundError(
                f"File not found: {file_path}"
            )

        extra_args = {}

        if content_type:
            extra_args["ContentType"] = content_type

        self.client.upload_file(
            Filename=str(file_path),
            Bucket=self.bucket_name,
            Key=object_key,
            ExtraArgs=extra_args,
        )

    def download_file(
        self,
        object_key: str,
        destination_path: Path,
    ) -> None:

        self._validate_object_key(object_key)

        destination_path = Path(destination_path)

        destination_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.client.download_file(
            Bucket=self.bucket_name,
            Key=object_key,
            Filename=str(destination_path),
        )

    def delete_file(
        self,
        object_key: str,
    ) -> None:

        self._validate_object_key(object_key)

        self.client.delete_object(
            Bucket=self.bucket_name,
            Key=object_key,
        )

    def file_exists(
        self,
        object_key: str,
    ) -> bool:

        self._validate_object_key(object_key)

        try:
            self.client.head_object(
                Bucket=self.bucket_name,
                Key=object_key,
            )

            return True

        except ClientError as exc:
            error_code = str(
                exc.response.get("Error", {}).get("Code", "")
            )

            if error_code in {"404", "NoSuchKey", "NotFound"}:
                return False

            raise

    def generate_presigned_url(
        self,
        object_key: str,
        expires_in: int = 300,
    ) -> str:

        self._validate_object_key(object_key)

        if (
            isinstance(expires_in, bool)
            or not isinstance(expires_in, int)
        ):
            raise TypeError("Expiry must be an integer.")

        if not 1 <= expires_in <= 3600:
            raise ValueError(
                "Expiry must be between 1 and 3600 seconds."
            )

        return self.client.generate_presigned_url(
            ClientMethod="get_object",
            Params={
                "Bucket": self.bucket_name,
                "Key": object_key,
            },
            ExpiresIn=expires_in,
            HttpMethod="GET",
        )


@lru_cache
def get_storage_service() -> StorageService:
    return S3StorageService()