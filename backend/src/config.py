from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Also export .env to os.environ: the OpenAI SDK reads OPENAI_API_KEY from the
# environment, not from Settings. Real env vars win.
load_dotenv()

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """All configuration comes from environment variables or a .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    docs_path: Path = BACKEND_DIR / "data" / "docs.json"

    # Qdrant. Empty URL = in-memory Qdrant (local dev and tests only).
    qdrant_url: str = ""
    qdrant_api_key: str | None = None
    # This collection is owned by the app: startup deletes anything in it that is neither in
    # docs_path nor an uploaded document. Never point it at a collection with other data.
    kb_collection: str = "solstice-docs"

    # Any string langchain's init_embeddings accepts. "fake" is for tests.
    # Changing the model usually changes the vector size: use a new KB_COLLECTION.
    embedding_model: str = "openai:text-embedding-3-small"

    # Any string langchain's init_chat_model accepts. Used by both the judge and the generator.
    llm_model: str = "openai:gpt-6-luna"

    # How many candidate chunks the judge sees.
    retrieval_k: int = 5

    # Per attempt. With one retry, each external call gives up after about twice this.
    request_timeout_seconds: float = 20
    max_retries: int = 1

    # If set, every request except /health must send header X-API-Key with this value.
    app_api_key: str | None = None
    # Required for uploading and deleting documents. Unset = those endpoints are disabled.
    admin_passcode: str | None = None

    # Calls per minute, per running instance.
    ask_limit_per_client: int = 15
    ask_limit_total: int = 60
    admin_limit_per_client: int = 30

    cors_origins: list[str] = ["*"]
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
