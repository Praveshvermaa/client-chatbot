
import re
import unicodedata

from langchain_core.documents import Document


class DocumentNormalizer:

    def normalize(self, documents: list[Document]) -> list[Document]:

        if not isinstance(documents, list):
            raise TypeError("Documents must be a list.")

        normalized_documents = []

        for document in documents:

            if not isinstance(document, Document):
                raise TypeError(
                    "Each document must be a LangChain Document object."
                )

            text = document.page_content
            metadata = document.metadata

            if not isinstance(text, str):
                raise ValueError("Document page_content must be a string.")

            if not isinstance(metadata, dict):
                raise ValueError("Document metadata must be a dictionary.")

            # Unicode normalization
            text = unicodedata.normalize("NFC", text)

            # Remove null characters
            text = text.replace("\x00", "")

            # Normalize line endings
            text = text.replace("\r\n", "\n").replace("\r", "\n")

            # Normalize spaces and tabs
            lines = []

            for line in text.split("\n"):
                line = re.sub(r"[ \t]+", " ", line)
                lines.append(line.strip())

            text = "\n".join(lines)

            # Remove excessive blank lines
            text = re.sub(r"\n{3,}", "\n\n", text)

            text = text.strip()

            # Skip empty documents
            if not text:
                continue

            # Preserve existing metadata
            normalized_documents.append(
                Document(
                    page_content=text,
                    metadata={
                        key: value
                        for key, value in metadata.items()
                        if value is not None
                    },
                )
            )

        return normalized_documents


document_normalizer = DocumentNormalizer()
