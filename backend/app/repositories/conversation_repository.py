from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.message import Message


class ConversationRepository:

    async def create_conversation(
        self,
        session: AsyncSession,
    ) -> Conversation:

        conversation = Conversation()

        session.add(conversation)

        await session.flush()

        return conversation

    async def get_conversation(
        self,
        session: AsyncSession,
        conversation_id: UUID,
    ) -> Conversation | None:

        return await session.get(
            Conversation,
            conversation_id,
        )

    async def get_recent_messages(
        self,
        session: AsyncSession,
        conversation_id: UUID,
        limit: int = 10,
    ) -> list[Message]:

        if isinstance(limit, bool) or not isinstance(limit, int):
            raise TypeError("Limit must be an integer.")

        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100.")

        statement = (
            select(Message)
            .where(
                Message.conversation_id == conversation_id
            )
            .order_by(Message.sequence_number.desc())
            .limit(limit)
        )

        result = await session.scalars(statement)

        messages = list(result.all())

        messages.reverse()

        return messages

    async def save_turn(
        self,
        session: AsyncSession,
        conversation_id: UUID,
        question: str,
        answer: str,
        sources: list[dict[str, Any]] | None = None,
    ) -> tuple[Message, Message]:

        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question cannot be empty.")

        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Answer cannot be empty.")

        lock_statement = (
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .with_for_update()
        )

        conversation = await session.scalar(lock_statement)

        if conversation is None:
            raise LookupError("Conversation not found.")

        sequence_statement = (
            select(
                func.coalesce(
                    func.max(Message.sequence_number),
                    0,
                )
            )
            .where(
                Message.conversation_id == conversation_id
            )
        )

        last_sequence = await session.scalar(
            sequence_statement
        )

        user_message = Message(
            conversation_id=conversation_id,
            sequence_number=last_sequence + 1,
            role="user",
            content=question.strip(),
            sources=None,
        )

        assistant_message = Message(
            conversation_id=conversation_id,
            sequence_number=last_sequence + 2,
            role="assistant",
            content=answer.strip(),
            sources=sources,
        )

        session.add_all([
            user_message,
            assistant_message,
        ])

        conversation.updated_at = datetime.now(timezone.utc)

        await session.flush()

        return user_message, assistant_message


conversation_repository = ConversationRepository()