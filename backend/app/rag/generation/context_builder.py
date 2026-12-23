from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class ContextBuildResult:
    context: str
    sources: list[dict[str, Any]]


class ContextBuilder:

    def __init__(
        self,
        max_context_chars: int = 12000,
        max_chunks: int = 5,
    ) -> None:

        for name, value in (
            ("max_context_chars", max_context_chars),
            ("max_chunks", max_chunks),
        ):
            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value <= 0
            ):
                raise ValueError(
                    f"{name} must be a positive integer."
                )

        self.max_context_chars = max_context_chars
        self.max_chunks = max_chunks

    def build(
        self,
        documents: list[dict[str, Any]],
    ) -> ContextBuildResult:

        if not isinstance(documents, list):
            raise TypeError("documents must be a list.")

        context_parts: list[str] = []
        sources: list[dict[str, Any]] = []

        seen_ids: set[str] = set()
        seen_texts: set[str] = set()

        total_chars = 0

        for document in documents:

            if len(context_parts) >= self.max_chunks:
                break

            if not isinstance(document, dict):
                raise TypeError("Each document must be a dictionary.")

            document_id = document.get("id")
            text = document.get("text")
            metadata = document.get("metadata", {})

            if (
                not isinstance(document_id, str)
                or not document_id.strip()
            ):
                raise ValueError("Missing or invalid record ID.")

            if not isinstance(text, str) or not text.strip():
                raise ValueError("Missing or invalid document text.")

            if not isinstance(metadata, dict):
                raise TypeError("Metadata must be a dictionary.")

            text = text.strip()
            normalized_text = " ".join(text.split())

            if (
                document_id in seen_ids
                or normalized_text in seen_texts
            ):
                continue

            reference = f"S{len(sources) + 1}"
            source = metadata.get("source") or "Unknown"

            context_part = (
                f"[{reference}]\n"
                f"Source: {source}\n"
                f"{text}"
            )

            separator_length = 2 if context_parts else 0

            required_chars = (
                len(context_part) + separator_length
            )

            if (
                total_chars + required_chars
                > self.max_context_chars
            ):
                continue

            context_parts.append(context_part)

            sources.append({
                "reference": reference,
                "record_id": document_id,
                "metadata": metadata.copy(),
                "rerank_score": document.get("rerank_score"),
            })

            seen_ids.add(document_id)
            seen_texts.add(normalized_text)

            total_chars += required_chars

        return ContextBuildResult(
            context="\n\n".join(context_parts),
            sources=sources,
        )


context_builder = ContextBuilder()