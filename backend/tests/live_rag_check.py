from app.config import settings
from app.rag.vectorstore.pinecone_client import get_vector_store

index = get_vector_store().connect()

index.documents.delete(
    namespace=settings.pinecone_namespace,
    ids=["physics-001", "physics-002"],
)

print("Old test records deleted.")