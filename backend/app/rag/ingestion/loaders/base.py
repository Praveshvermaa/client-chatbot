from abc import ABC, abstractmethod
from pathlib import Path


class BaseLoader(ABC):

    @abstractmethod
    def load(self, file_path: Path) -> list[dict]:
        """
        Load a file and return normalized documents.

        Each document should contain:
        - text: extracted content
        - metadata: source information
        """
        pass