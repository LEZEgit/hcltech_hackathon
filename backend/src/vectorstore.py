from functools import lru_cache

from langchain_core.embeddings import DeterministicFakeEmbedding, Embeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PayloadSchemaType, VectorParams

from src.config import get_settings


class FastEmbedEmbeddings(Embeddings):
    """Local embeddings via fastembed (ONNX, CPU). No API key, ~100 MB model download on first use."""

    def __init__(self, model_name: str, cache_dir: str):
        from fastembed import TextEmbedding

        self._model = TextEmbedding(model_name=model_name, cache_dir=cache_dir)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self._model.query_embed(text))).tolist()


@lru_cache
def get_embeddings() -> Embeddings:
    s = get_settings()
    if s.embedding_model == "fake":
        return DeterministicFakeEmbedding(size=64)
    if s.embedding_model.startswith("fastembed:"):
        return FastEmbedEmbeddings(s.embedding_model.split(":", 1)[1], s.embedding_cache_dir)
    # Any other provider langchain supports, e.g. "openai:text-embedding-3-small".
    from langchain.embeddings import init_embeddings

    return init_embeddings(s.embedding_model)


@lru_cache
def get_qdrant_client() -> QdrantClient:
    s = get_settings()
    if not s.qdrant_url:
        return QdrantClient(location=":memory:")
    return QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key)


@lru_cache
def get_vectorstore() -> QdrantVectorStore:
    s = get_settings()
    client = get_qdrant_client()
    embeddings = get_embeddings()
    if not client.collection_exists(s.qdrant_collection):
        size = len(embeddings.embed_query("dimension probe"))
        client.create_collection(
            s.qdrant_collection,
            vectors_config=VectorParams(size=size, distance=Distance.COSINE),
        )
    # Qdrant Cloud refuses to filter on unindexed fields, so index the ones we filter by.
    # Creating an index that already exists is a no-op.
    for field in ("metadata.document_id",):
        client.create_payload_index(s.qdrant_collection, field, PayloadSchemaType.KEYWORD)
    return QdrantVectorStore(client=client, collection_name=s.qdrant_collection, embedding=embeddings)
