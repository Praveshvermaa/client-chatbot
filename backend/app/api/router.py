from fastapi import APIRouter

from app.api.routes.auth import auth_router
from app.api.routes.chat import chat_router
from app.api.routes.documents import documents_router


api_router = APIRouter(prefix="/api")

api_router.include_router(auth_router)
api_router.include_router(chat_router)
api_router.include_router(documents_router)