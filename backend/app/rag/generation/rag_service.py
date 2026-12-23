from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import BaseMessage

from app.rag.retrieval.pinecone_retriever import PineconeRetriever

from app.rag.generation.context_builder import (
    ContextBuilder,
    context_builder,
)
from app.rag.generation.prompt_builder import (
    PromptBuilder,
    prompt_builder,
)
from app.rag.generation.llm_service import (
    LLMService,
    llm_service,
)


@dataclass(slots=True)
class RAGResponse:
    answer: str
    sources: list[dict[str, Any]]


@dataclass(slots=True)
class PreparedRAGRequest:
    messages: list[BaseMessage]
    sources: list[dict[str, Any]]


class RAGService:

    def __init__(
        self,
        retriever: PineconeRetriever | None = None,
        context: ContextBuilder | None = None,
        prompt: PromptBuilder | None = None,
        llm: LLMService | None = None,
    ) -> None:

        self.retriever = (
            retriever if retriever is not None
            else PineconeRetriever()
        )

        self.context_builder = (
            context if context is not None
            else context_builder
        )

        self.prompt_builder = (
            prompt if prompt is not None
            else prompt_builder
        )

        self.llm = llm if llm is not None else llm_service

    async def _prepare(
        self,
        question: str,
    ) -> PreparedRAGRequest:

        if not isinstance(question, str):
            raise TypeError("Question must be a string.")

        question = question.strip()

        if not question:
            raise ValueError("Question cannot be empty.")

        documents = await self.retriever.hybrid_search(
            query=question,
            top_n=self.context_builder.max_chunks,
        )

        context_result = self.context_builder.build(
            documents
        )

        messages = self.prompt_builder.build(
            question=question,
            context=context_result.context,
        )

        return PreparedRAGRequest(
            messages=messages,
            sources=context_result.sources,
        )

    async def generate(
        self,
        question: str,
    ) -> RAGResponse:

        prepared = await self._prepare(question)

        answer = await self.llm.generate(
            prepared.messages
        )

        return RAGResponse(
            answer=answer,
            sources=prepared.sources,
        )

    async def stream(
        self,
        question: str,
    ) -> AsyncIterator[dict[str, Any]]:

        prepared = await self._prepare(question)

        yield {
            "type": "sources",
            "data": prepared.sources,
        }

        async for chunk in self.llm.stream(
            prepared.messages
        ):
            yield {
                "type": "token",
                "data": chunk,
            }

        yield {
            "type": "done",
            "data": None,
        }


rag_service = RAGService()