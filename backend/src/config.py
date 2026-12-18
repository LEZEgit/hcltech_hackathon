from functools import lru_cache

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Also export .env to os.environ: provider SDKs (OPENAI_API_KEY, ANTHROPIC_API_KEY, ...)
# read their keys from the environment, not from Settings. Real env vars win.
load_dotenv()


class Settings(BaseSettings):
    """All configuration comes from environment variables or a .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Postgres. Use the Neon *pooled* connection string. Empty = local SQLite file.
    database_url: str = ""

    # Qdrant. Empty URL = in-memory Qdrant (local dev and tests only).
    qdrant_url: str = ""
    qdrant_api_key: str | None = None
    qdrant_collection: str = "documents"

    # Any string langchain's init_embeddings accepts. "fake" is for tests.
    # Changing the model usually changes the vector size: use a new QDRANT_COLLECTION.
    embedding_model: str = "openai:text-embedding-3-small"

    # Any model string langchain's init_chat_model accepts.
    llm_model: str = "openai:gpt-5-mini"
    system_prompt: str = (
        "You are a helpful assistant. Use the search_documents tool when the "
        "question may be answered by the user's uploaded documents."
    )

    # If set, every request except /health must send header X-API-Key with this value.
    app_api_key: str | None = None
    cors_origins: list[str] = ["*"]
    log_level: str = "INFO"

    @property
    def sqlalchemy_url(self) -> str:
        url = self.database_url
        if not url:
            return "sqlite:///./local.db"
        # Make SQLAlchemy use psycopg 3 instead of psycopg2.
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    @property
    def uses_postgres(self) -> bool:
        return self.sqlalchemy_url.startswith("postgresql")

    @property
    def psycopg_url(self) -> str:
        """Plain libpq URL, for the LangGraph checkpointer."""
        return self.sqlalchemy_url.replace("postgresql+psycopg://", "postgresql://", 1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
