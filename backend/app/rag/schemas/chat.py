from typing import Any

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


class ChatSource(BaseModel):

    reference: str
    record_id: str
    metadata: dict[str, Any]
    rerank_score: float | None = None


class ChatResponse(BaseModel):

    answer: str
    sources: list[ChatSource]
    invalid_references: list[str]