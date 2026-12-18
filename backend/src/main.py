from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.agents.chat import close_checkpointer, open_checkpointer
from src.auth import require_api_key
from src.config import get_settings
from src.db import init_db
from src.logging import configure_logging
from src.routes import chat, documents
from src.vectorstore import get_vectorstore

settings = get_settings()
configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    get_vectorstore()  # connects to Qdrant and creates the collection if missing
    open_checkpointer()
    yield
    close_checkpointer()


app = FastAPI(title="Hackathon API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Thread-Id"],
)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}


protected = [Depends(require_api_key)]
app.include_router(documents.router, dependencies=protected)
app.include_router(chat.router, dependencies=protected)
