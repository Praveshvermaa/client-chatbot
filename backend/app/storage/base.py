from abc import ABC, abstractmethod
from pathlib import Path


class StorageService(ABC):
    """
    Abstract interface for document object storage.

    Implementations are responsible for storing, retrieving,
    and deleting files from the underlying storage provider.
    """

    @abstractmethod
    def upload_file(
        self,
        file_path: Path,
        object_key: str,
        content_type: str | None = None,
    ) -> None:
        """
        Upload a local file to object storage.
        """
        raise NotImplementedError

    @abstractmethod
    def download_file(
        self,
        object_key: str,
        destination_path: Path,
    ) -> None:
        """
        Download an object to a local file.
        """
        raise NotImplementedError

    @abstractmethod
    def delete_file(
        self,
        object_key: str,
    ) -> None:
        """
        Delete an object from storage.
        """
        raise NotImplementedError

    @abstractmethod
    def file_exists(
        self,
        object_key: str,
    ) -> bool:
        """
        Check whether an object exists.

        Storage and permission errors must not be treated
        as missing objects.
        """
        raise NotImplementedError

    @abstractmethod
    def generate_presigned_url(
        self,
        object_key: str,
        expires_in: int = 300,
    ) -> str:
        """
        Generate a temporary URL for downloading a private object.

        expires_in is measured in seconds.
        """
        raise NotImplementedError