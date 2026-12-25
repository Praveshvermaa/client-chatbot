from typing import Any
from uuid import UUID

from langchain_core.messages import (
    BaseMessage,
    HumanMessage,
    AIMessage,
)

from app.database.session import AsyncSessionLocal
from app.repositories.conversation_repository import (
    ConversationRepository,
    conversation_repository,
)


class ConversationNotFoundError(LookupError):
    pass


class ConversationService:

    def __init__(
        self,
        repository: ConversationRepository | None = None,
        max_history_turns: int = 5,
    ) -> None:

        if (
            isinstance(max_history_turns, bool)
            or not isinstance(max_history_turns, int)
            or not 1 <= max_history_turns <= 50
        ):
            raise ValueError(
                "max_history_turns must be an integer between 1 and 50."
            )

        self.repository = (
            repository
            if repository is not None
            else conversation_repository
        )

        self.max_history_turns = max_history_turns

    async def create_conversation(self) -> UUID:

        async with AsyncSessionLocal() as session:
            async with session.begin():

                conversation = (
                    await self.repository.create_conversation(
                        session=session,
                    )
                )

                return conversation.id

    async def resolve_conversation(
        self,
        conversation_id: UUID | None = None,
    ) -> UUID:

        if conversation_id is None:
            return await self.create_conversation()

        async with AsyncSessionLocal() as session:

            conversation = (
                await self.repository.get_conversation(
                    session=session,
                    conversation_id=conversation_id,
                )
            )

            if conversation is None:
                raise ConversationNotFoundError(
                    "Conversation not found."
                )

            return conversation.id

    async def get_history(
        self,
        conversation_id: UUID,
    ) -> list[BaseMessage]:

        async with AsyncSessionLocal() as session:

            messages = (
                await self.repository.get_recent_messages(
                    session=session,
                    conversation_id=conversation_id,
                    limit=self.max_history_turns * 2,
                )
            )

            history: list[BaseMessage] = []

            for message in messages:

                if message.role == "user":

                    history.append(
                        HumanMessage(
                            content=message.content,
                        )
                    )

                elif message.role == "assistant":

                    history.append(
                        AIMessage(
                            content=message.content,
                        )
                    )

                else:
                    raise ValueError(
                        f"Unsupported message role: {message.role}"
                    )

            return history

    async def save_turn(
        self,
        conversation_id: UUID,
        question: str,
        answer: str,
        sources: list[dict[str, Any]] | None = None,
    ) -> None:

        async with AsyncSessionLocal() as session:
            async with session.begin():

                await self.repository.save_turn(
                    session=session,
                    conversation_id=conversation_id,
                    question=question,
                    answer=answer,
                    sources=sources,
                )


conversation_service = ConversationService()