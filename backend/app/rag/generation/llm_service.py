from collections.abc import AsyncIterator

from langchain_core.messages import BaseMessage
from langchain_openai import ChatOpenAI

from app.config import settings


class LLMService:

    def __init__(self) -> None:

        self.model = ChatOpenAI(
            model=settings.llm_model,
            base_url=settings.pollinations_base_url,
            api_key=settings.openai_api_key,
            temperature=0.2,
            timeout=60,
            max_retries=2,
            max_tokens=1024,
        )

    async def generate(
        self,
        messages: list[BaseMessage],
    ) -> str:

        self._validate_messages(messages)

        response = await self.model.ainvoke(messages)

        if not isinstance(response.content, str):
            raise RuntimeError("Unexpected LLM response format.")

        return response.content

    async def stream(
        self,
        messages: list[BaseMessage],
    ) -> AsyncIterator[str]:

        self._validate_messages(messages)

        async for chunk in self.model.astream(messages):

            if isinstance(chunk.content, str) and chunk.content:
                yield chunk.content

    @staticmethod
    def _validate_messages(
        messages: list[BaseMessage],
    ) -> None:

        if not isinstance(messages, list):
            raise TypeError("Messages must be a list.")

        if not messages:
            raise ValueError("Messages cannot be empty.")

        if not all(
            isinstance(message, BaseMessage)
            for message in messages
        ):
            raise TypeError(
                "All messages must be LangChain BaseMessage instances."
            )


llm_service = LLMService()