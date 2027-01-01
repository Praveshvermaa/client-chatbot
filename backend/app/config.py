from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application configuration loaded from environment variables.
    """

    # LLM and Embedding Configuration

    openai_api_key: str = Field(min_length=1)

    pollinations_base_url: str = Field(
        default="https://gen.pollinations.ai/v1",
        min_length=1,
    )

    embedding_model: str = Field(min_length=1)

    llm_model: str = Field(
        default="openai/gpt-5.4-nano",
        min_length=1,
    )

    embedding_dimension: int = Field(
        default=1536,
        ge=1,
    )

    # Document Chunking Configuration

    chunk_size: int = Field(
        default=500,
        ge=100,
        le=5000,
    )

    chunk_overlap: int = Field(
        default=50,
        ge=0,
        le=1000,
    )

    # Document Upload Configuration

    max_document_size_mb: int = Field(
        default=20,
        ge=1,
        le=100,
    )

    @property
    def max_document_size_bytes(self) -> int:
        return self.max_document_size_mb * 1024 * 1024

    # Retrieval Configuration

    retrieval_k: int = Field(default=4, ge=1, le=20)

    dense_retrieval_k: int = Field(default=20, ge=1, le=100)

    bm25_retrieval_k: int = Field(default=20, ge=1, le=100)

    # Pinecone Configuration

    pinecone_api_key: str = Field(min_length=1)

    pinecone_index_name: str = Field(
        default="client-chatbot",
        min_length=1,
    )

    pinecone_document_index_name: str = Field(
        default="coaching-knowledge",
        min_length=1,
    )

    pinecone_namespace: str = Field(
        default="sample-academy",
        min_length=1,
    )

    # PostgreSQL Configuration

    database_url: str = Field(min_length=1)

    # Neon Object Storage Configuration

    aws_endpoint_url_s3: str = Field(min_length=1)

    aws_access_key_id: str = Field(min_length=1)

    aws_secret_access_key: SecretStr = Field(min_length=1)

    aws_region: str = Field(min_length=1)

    aws_bucket_name: str = Field(
        default="client-chatbot",
        min_length=1,
    )

    # Authentication Configuration

    jwt_secret_key: SecretStr = Field(min_length=32)

    jwt_algorithm: Literal["HS256"] = "HS256"

    jwt_issuer: str = Field(
        default="coaching-chatbot",
        min_length=1,
    )

    jwt_audience: str = Field(
        default="coaching-admin",
        min_length=1,
    )

    access_token_expire_minutes: int = Field(
        default=60,
        ge=5,
        le=1440,
    )

    auth_cookie_name: str = Field(
        default="admin_access_token",
        min_length=1,
    )

    @property
    def auth_cookie_max_age(self) -> int:
        return self.access_token_expire_minutes * 60

    @property
    def auth_cookie_secure(self) -> bool:
        return self.environment == "production"

    # Application Configuration

    environment: Literal[
        "development",
        "testing",
        "production",
    ] = "development"

    frontend_url: str = Field(
        default="http://localhost:5173",
        min_length=1,
    )

    backend_url: str = "http://127.0.0.1:8000"

    # Pydantic Settings Configuration

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

OPENAI_API_KEY = settings.openai_api_key