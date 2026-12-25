import asyncio
from uuid import uuid4

import pytest
import pytest_asyncio

from sqlalchemy import delete

from app.database.session import AsyncSessionLocal, engine
from app.models.conversation import Conversation
from app.repositories.conversation_repository import (
    conversation_repository,
)


@pytest_asyncio.fixture
async def conversation_ids():

    ids = []

    try:
        yield ids

    finally:
        try:
            if ids:
                async with AsyncSessionLocal() as session:
                    async with session.begin():
                        await session.execute(
                            delete(Conversation).where(
                                Conversation.id.in_(ids)
                            )
                        )
        finally:
            await engine.dispose()


async def create_test_conversation(conversation_ids):

    async with AsyncSessionLocal() as session:
        async with session.begin():

            conversation = (
                await conversation_repository.create_conversation(
                    session=session,
                )
            )

            conversation_ids.append(conversation.id)

            return conversation.id


@pytest.mark.asyncio
async def test_create_conversation(conversation_ids):

    conversation_id = await create_test_conversation(
        conversation_ids
    )

    async with AsyncSessionLocal() as session:

        conversation = (
            await conversation_repository.get_conversation(
                session=session,
                conversation_id=conversation_id,
            )
        )

        assert conversation is not None
        assert conversation.id == conversation_id
        assert conversation.created_at is not None
        assert conversation.updated_at is not None


@pytest.mark.asyncio
async def test_save_turn(conversation_ids):

    conversation_id = await create_test_conversation(
        conversation_ids
    )

    sources = [
        {
            "reference": "S1",
            "record_id": "test-record",
        }
    ]

    async with AsyncSessionLocal() as session:
        async with session.begin():

            user, assistant = (
                await conversation_repository.save_turn(
                    session=session,
                    conversation_id=conversation_id,
                    question="What is the JEE fee?",
                    answer="The fee is Rs. 85,000.",
                    sources=sources,
                )
            )

            assert user.sequence_number == 1
            assert assistant.sequence_number == 2

            assert user.role == "user"
            assert assistant.role == "assistant"

    async with AsyncSessionLocal() as session:

        messages = (
            await conversation_repository.get_recent_messages(
                session=session,
                conversation_id=conversation_id,
            )
        )

        assert len(messages) == 2
        assert messages[0].content == "What is the JEE fee?"
        assert messages[0].sources is None
        assert messages[1].sources == sources


@pytest.mark.asyncio
async def test_recent_messages_order_and_limit(
    conversation_ids,
):

    conversation_id = await create_test_conversation(
        conversation_ids
    )

    async with AsyncSessionLocal() as session:
        async with session.begin():

            for i in range(5):

                await conversation_repository.save_turn(
                    session=session,
                    conversation_id=conversation_id,
                    question=f"Question {i}",
                    answer=f"Answer {i}",
                )

    async with AsyncSessionLocal() as session:

        messages = (
            await conversation_repository.get_recent_messages(
                session=session,
                conversation_id=conversation_id,
                limit=4,
            )
        )

        assert len(messages) == 4

        assert [
            message.sequence_number
            for message in messages
        ] == [7, 8, 9, 10]

        assert messages[0].content == "Question 3"
        assert messages[-1].content == "Answer 4"


@pytest.mark.asyncio
async def test_conversation_isolation(conversation_ids):

    first_id = await create_test_conversation(
        conversation_ids
    )

    second_id = await create_test_conversation(
        conversation_ids
    )

    async with AsyncSessionLocal() as session:
        async with session.begin():

            await conversation_repository.save_turn(
                session=session,
                conversation_id=first_id,
                question="First conversation question",
                answer="First conversation answer",
            )

            await conversation_repository.save_turn(
                session=session,
                conversation_id=second_id,
                question="Second conversation question",
                answer="Second conversation answer",
            )

    async with AsyncSessionLocal() as session:

        first_messages = (
            await conversation_repository.get_recent_messages(
                session=session,
                conversation_id=first_id,
            )
        )

        second_messages = (
            await conversation_repository.get_recent_messages(
                session=session,
                conversation_id=second_id,
            )
        )

        assert len(first_messages) == 2
        assert len(second_messages) == 2

        assert all(
            message.conversation_id == first_id
            for message in first_messages
        )

        assert all(
            message.conversation_id == second_id
            for message in second_messages
        )

        assert first_messages[0].sequence_number == 1
        assert second_messages[0].sequence_number == 1


@pytest.mark.asyncio
async def test_transaction_rollback(conversation_ids):

    conversation_id = await create_test_conversation(
        conversation_ids
    )

    with pytest.raises(RuntimeError):

        async with AsyncSessionLocal() as session:
            async with session.begin():

                await conversation_repository.save_turn(
                    session=session,
                    conversation_id=conversation_id,
                    question="Rollback question",
                    answer="Rollback answer",
                )

                raise RuntimeError("Simulated failure")

    async with AsyncSessionLocal() as session:

        messages = (
            await conversation_repository.get_recent_messages(
                session=session,
                conversation_id=conversation_id,
            )
        )

        assert messages == []


@pytest.mark.asyncio
async def test_nonexistent_conversation(conversation_ids):

    async with AsyncSessionLocal() as session:

        with pytest.raises(LookupError):

            async with session.begin():

                await conversation_repository.save_turn(
                    session=session,
                    conversation_id=uuid4(),
                    question="Test question",
                    answer="Test answer",
                )


@pytest.mark.asyncio
async def test_concurrent_sequence_allocation(
    conversation_ids,
):

    conversation_id = await create_test_conversation(
        conversation_ids
    )

    async def save_concurrent_turn(index: int):

        async with AsyncSessionLocal() as session:
            async with session.begin():

                await conversation_repository.save_turn(
                    session=session,
                    conversation_id=conversation_id,
                    question=f"Question {index}",
                    answer=f"Answer {index}",
                )

    await asyncio.wait_for(
        asyncio.gather(
            *[
                save_concurrent_turn(i)
                for i in range(5)
            ]
        ),
        timeout=60,
    )

    async with AsyncSessionLocal() as session:

        messages = (
            await conversation_repository.get_recent_messages(
                session=session,
                conversation_id=conversation_id,
                limit=10,
            )
        )

        assert len(messages) == 10

        assert [
            message.sequence_number
            for message in messages
        ] == list(range(1, 11))

        for i in range(0, len(messages), 2):

            assert messages[i].role == "user"
            assert messages[i + 1].role == "assistant"

            question_index = messages[i].content.split()[-1]
            answer_index = messages[i + 1].content.split()[-1]

            assert question_index == answer_index