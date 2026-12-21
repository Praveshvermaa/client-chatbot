
from langchain_core.documents import Document

from app.rag.ingestion.identity import DocumentIdentity


class ChunkMetadataEnricher:

    def enrich(
        self,
        chunks: list[Document],
        identity: DocumentIdentity,
    ) -> list[Document]:

        if not isinstance(chunks, list):
            raise TypeError("chunks must be a list.")

        if not isinstance(identity, DocumentIdentity):
            raise TypeError(
                "identity must be a DocumentIdentity instance."
            )

        enriched_chunks = []

        for chunk in chunks:
            if not isinstance(chunk, Document):
                raise TypeError(
                    "Every chunk must be a LangChain Document."
                )

            metadata = {
                **chunk.metadata,
                "document_id": identity.document_id,
                "source": identity.filename,
            }

            enriched_chunks.append(
                Document(
                    page_content=chunk.page_content,
                    metadata=metadata,
                )
            )

        return enriched_chunks


chunk_metadata_enricher = ChunkMetadataEnricher()
