from fastapi import APIRouter

from app.api.routes.chat import chat_router


api_router = APIRouter(prefix="/api")

api_router.include_router(chat_router)