
from langchain_core.documents import Document


class PineconeRecordIdGenerator:

    def generate(self, chunk: Document) -> str:

        if not isinstance(chunk, Document):
            raise TypeError("chunk must be a LangChain Document.")

        document_id = chunk.metadata.get("document_id")
        document_index = chunk.metadata.get("document_index")
        chunk_index = chunk.metadata.get("chunk_index")

        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("Missing or invalid document_id.")

        if (
            not isinstance(document_index, int)
            or isinstance(document_index, bool)
            or document_index < 0
        ):
            raise ValueError("Invalid document_index.")

        if (
            not isinstance(chunk_index, int)
            or isinstance(chunk_index, bool)
            or chunk_index < 0
        ):
            raise ValueError("Invalid chunk_index.")

        return f"{document_id}_{document_index}_{chunk_index}"


pinecone_record_id_generator = PineconeRecordIdGenerator()
