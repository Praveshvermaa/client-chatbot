
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


class DocumentChunker:

    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
    ):
        if not isinstance(chunk_size, int) or isinstance(chunk_size, bool) or chunk_size <= 0:
            raise ValueError("chunk_size must be a positive integer.")

        if not isinstance(chunk_overlap, int) or isinstance(chunk_overlap, bool) or chunk_overlap < 0:
            raise ValueError("chunk_overlap must be a non-negative integer.")

        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size.")

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
            length_function=len,
            is_separator_regex=False,
        )

    def chunk_documents(
        self,
        documents: list[Document],
    ) -> list[Document]:

        if not isinstance(documents, list):
            raise TypeError("Documents must be a list.")

        chunks = []

        for document_index, document in enumerate(documents):

            if not isinstance(document, Document):
                raise TypeError(
                    "Each document must be a LangChain Document object."
                )

            if not document.page_content.strip():
                continue

            document_chunks = self.splitter.split_documents([document])

            for chunk_index, chunk in enumerate(document_chunks):
                chunk.metadata["document_index"] = document_index
                chunk.metadata["chunk_index"] = chunk_index
                chunk.metadata["chunk_size"] = len(chunk.page_content)

                chunks.append(chunk)

        return chunks


document_chunker = DocumentChunker()
