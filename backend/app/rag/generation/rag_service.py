import logging

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from langchain_core.messages import BaseMessage

from app.conversation.service import (
    ConversationService,
    conversation_service,
)

from app.conversation.query_rewriter import (
    QueryRewriter,
    query_rewriter,
)

from app.rag.retrieval.pinecone_retriever import (
    PineconeRetriever,
)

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

from app.rag.generation.citation_validator import (
    CitationValidator,
    citation_validator,
)


logger = logging.getLogger(__name__)


@dataclass(slots=True)
class RAGResponse:

    conversation_id: UUID
    answer: str
    sources: list[dict[str, Any]]
    invalid_references: list[str]


@dataclass(slots=True)
class PreparedRAGRequest:

    conversation_id: UUID
    question: str
    messages: list[BaseMessage]
    sources: list[dict[str, Any]]


class RAGService:

    def __init__(
        self,
        retriever: PineconeRetriever | None = None,
        context: ContextBuilder | None = None,
        prompt: PromptBuilder | None = None,
        llm: LLMService | None = None,
        validator: CitationValidator | None = None,
        conversation: ConversationService | None = None,
        rewriter: QueryRewriter | None = None,
    ) -> None:

        self.retriever = (
            retriever
            if retriever is not None
            else PineconeRetriever()
        )

        self.context_builder = (
            context
            if context is not None
            else context_builder
        )

        self.prompt_builder = (
            prompt
            if prompt is not None
            else prompt_builder
        )

        self.llm = (
            llm
            if llm is not None
            else llm_service
        )

        self.citation_validator = (
            validator
            if validator is not None
            else citation_validator
        )

        self.conversation_service = (
            conversation
            if conversation is not None
            else conversation_service
        )

        self.query_rewriter = (
            rewriter
            if rewriter is not None
            else query_rewriter
        )

    async def _prepare(
        self,
        question: str,
        conversation_id: UUID | None = None,
    ) -> PreparedRAGRequest:

        if not isinstance(question, str):
            raise TypeError("Question must be a string.")

        question = question.strip()

        if not question:
            raise ValueError("Question cannot be empty.")

        if len(question) > 2000:
            raise ValueError(
                "Question exceeds maximum length."
            )

        resolved_id = (
            await self.conversation_service.resolve_conversation(
                conversation_id=conversation_id,
            )
        )

        history = (
            await self.conversation_service.get_history(
                conversation_id=resolved_id,
            )
        )

        retrieval_query = (
            await self.query_rewriter.rewrite(
                question=question,
                history=history,
            )
        )

        documents = await self.retriever.hybrid_search(
            query=retrieval_query,
            top_n=self.context_builder.max_chunks,
        )

        context_result = self.context_builder.build(
            documents
        )

        messages = self.prompt_builder.build(
            question=question,
            context=context_result.context,
            history=history,
        )

        return PreparedRAGRequest(
            conversation_id=resolved_id,
            question=question,
            messages=messages,
            sources=context_result.sources,
        )

    async def _finalize(
        self,
        prepared: PreparedRAGRequest,
        answer: str,
    ) -> RAGResponse:

        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Generated answer is empty.")

        answer = answer.strip()

        validation = self.citation_validator.validate(
            answer=answer,
            sources=prepared.sources,
        )

        if not validation.is_valid:

            logger.warning(
                "Invalid citations detected | "
                "conversation_id=%s | references=%s",
                prepared.conversation_id,
                validation.invalid_references,
            )

        await self.conversation_service.save_turn(
            conversation_id=prepared.conversation_id,
            question=prepared.question,
            answer=answer,
            sources=validation.cited_sources,
        )

        return RAGResponse(
            conversation_id=prepared.conversation_id,
            answer=answer,
            sources=validation.cited_sources,
            invalid_references=validation.invalid_references,
        )

    async def generate(
        self,
        question: str,
        conversation_id: UUID | None = None,
    ) -> RAGResponse:

        prepared = await self._prepare(
            question=question,
            conversation_id=conversation_id,
        )

        answer = await self.llm.generate(
            prepared.messages
        )

        return await self._finalize(
            prepared=prepared,
            answer=answer,
        )

    async def stream(
        self,
        question: str,
        conversation_id: UUID | None = None,
    ) -> AsyncIterator[dict[str, Any]]:

        prepared = await self._prepare(
            question=question,
            conversation_id=conversation_id,
        )

        yield {
            "type": "conversation",
            "data": {
                "conversation_id": str(
                    prepared.conversation_id
                ),
            },
        }

        answer_parts: list[str] = []

        async for chunk in self.llm.stream(
            prepared.messages
        ):

            answer_parts.append(chunk)

            yield {
                "type": "token",
                "data": chunk,
            }

        answer = "".join(answer_parts)

        result = await self._finalize(
            prepared=prepared,
            answer=answer,
        )

        yield {
            "type": "sources",
            "data": result.sources,
        }

        yield {
            "type": "done",
            "data": {
                "conversation_id": str(
                    result.conversation_id
                ),
                "invalid_references": (
                    result.invalid_references
                ),
            },
        }


rag_service = RAGService()