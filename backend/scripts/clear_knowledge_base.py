from app.config import settings
from app.rag.vectorstore.pinecone_client import get_vector_store


def main() -> None:

    namespace = settings.pinecone_namespace

    if not isinstance(namespace, str) or not namespace.strip():
        raise ValueError("Namespace must be a non-empty string.")

    print(f"Index: {settings.pinecone_index_name}")
    print(f"Namespace: {namespace}")

    print(
        "\nWARNING: All documents and embeddings in this "
        "namespace will be permanently deleted."
    )

    confirmation = input(
        f"\nType '{namespace}' to confirm deletion: "
    )

    if confirmation != namespace:
        print("Deletion cancelled.")
        return

    index = get_vector_store().connect()

    response = index.documents.delete(
        namespace=namespace,
        delete_all=True,
    )

    print("\nDeletion request completed.")
    print(f"Response: {response}")


if __name__ == "__main__":
    main()