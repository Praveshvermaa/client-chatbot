from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    question: str = Field(
        min_length=1,
        max_length=2000,
        description="Question asked by the student or parent.",
    )

    conversation_id: UUID | None = Field(
        default=None,
        description=(
            "Existing conversation ID. "
            "Omit to start a new conversation."
        ),
    )


class ChatSource(BaseModel):

    reference: str

    record_id: str

    metadata: dict[str, Any]

    rerank_score: float | None = None


class ChatResponse(BaseModel):

    conversation_id: UUID

    answer: str

    sources: list[ChatSource]

    invalid_references: list[str]