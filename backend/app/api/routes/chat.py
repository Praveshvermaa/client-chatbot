import asyncio
import json
import logging

from collections.abc import AsyncIterator
from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.schemas.chat import ChatRequest, ChatResponse
from app.rag.generation.rag_service import rag_service


logger = logging.getLogger(__name__)


chat_router = APIRouter(
    prefix="/chat",
    tags=["Chat"],
)


def encode_sse(event: dict) -> str:

    return (
        f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
    )


@chat_router.post(
    "",
    response_model=ChatResponse,
)
async def chat(
    payload: ChatRequest,
) -> ChatResponse:

    try:

        result = await rag_service.generate(
            question=payload.question,
        )

        return ChatResponse.model_validate(
            asdict(result)
        )

    except Exception:

        logger.exception("Chat generation failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to generate a response. Please try again.",
        )


@chat_router.post("/stream")
async def stream_chat(
    payload: ChatRequest,
    request: Request,
) -> StreamingResponse:

    async def event_generator() -> AsyncIterator[str]:

        stream = rag_service.stream(
            question=payload.question,
        )

        try:

            async for event in stream:

                if await request.is_disconnected():

                    logger.info("Chat client disconnected.")

                    return

                yield encode_sse(event)

        except asyncio.CancelledError:

            logger.info("Chat streaming cancelled.")

            raise

        except Exception:

            logger.exception("Chat streaming failed.")

            if not await request.is_disconnected():

                yield encode_sse({
                    "type": "error",
                    "data": {
                        "message": (
                            "Unable to complete the response. "
                            "Please try again."
                        ),
                    },
                })

        finally:

            await stream.aclose()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )