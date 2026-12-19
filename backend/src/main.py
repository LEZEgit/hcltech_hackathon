import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.auth import require_admin, require_api_key
from src.config import get_settings
from src.knowledge_base import ensure_synced, is_ready
from src.logging import configure_logging
from src.rate_limit import limit_admin, limit_questions
from src.routes import ask, documents

settings = get_settings()
configure_logging(settings.log_level)
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        ensure_synced()
    except Exception as exc:
        # Start anyway: the first question tries again.
        log.error("knowledge base sync failed at startup: %s", type(exc).__name__)
    yield


app = FastAPI(title="Solstice Docs Q&A", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key", "X-Admin-Passcode"],
)


@app.get("/health", tags=["meta"])
def health():
    """Always 200 while the process runs. knowledge_base says whether the docs are loaded."""
    return {"status": "ok", "knowledge_base": "ready" if is_ready() else "not_ready"}


app.include_router(ask.router, dependencies=[Depends(require_api_key), Depends(limit_questions)])
app.include_router(
    documents.router,
    dependencies=[Depends(limit_admin), Depends(require_api_key), Depends(require_admin)],
)
