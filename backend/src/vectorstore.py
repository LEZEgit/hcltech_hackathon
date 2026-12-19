"""Qdrant client, embeddings and the LangChain vector store on top of them."""

from functools import lru_cache

from langchain_core.embeddings import DeterministicFakeEmbedding, Embeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PayloadSchemaType, VectorParams

from src.config import get_settings


@lru_cache
def get_embeddings() -> Embeddings:
    s = get_settings()
    if s.embedding_model == "fake":  # tests
        return DeterministicFakeEmbedding(size=64)
    from langchain.embeddings import init_embeddings

    # e.g. "openai:text-embedding-3-small" (1536 dimensions)
    return init_embeddings(
        s.embedding_model, timeout=s.request_timeout_seconds, max_retries=s.max_retries
    )


@lru_cache
def get_qdrant_client() -> QdrantClient:
    s = get_settings()
    if not s.qdrant_url:
        return QdrantClient(location=":memory:")
    return QdrantClient(
        url=s.qdrant_url, api_key=s.qdrant_api_key, timeout=int(s.request_timeout_seconds)
    )


def _collection_size(client: QdrantClient, name: str) -> int | None:
    vectors = client.get_collection(name).config.params.vectors
    if isinstance(vectors, dict):  # named vectors; LangChain uses the unnamed "" one
        vectors = vectors.get("")
    return vectors.size if vectors else None


@lru_cache
def get_vectorstore() -> QdrantVectorStore:
    s = get_settings()
    client = get_qdrant_client()
    embeddings = get_embeddings()
    size = len(embeddings.embed_query("dimension probe"))

    if not client.collection_exists(s.kb_collection):
        client.create_collection(
            s.kb_collection,
            vectors_config=VectorParams(size=size, distance=Distance.COSINE),
        )
    elif (existing := _collection_size(client, s.kb_collection)) != size:
        raise RuntimeError(
            f"Qdrant collection '{s.kb_collection}' stores {existing}-dimension vectors, "
            f"but {s.embedding_model} produces {size}. Set KB_COLLECTION to a new name "
            f"(the app creates it) or delete the old collection."
        )
    if s.qdrant_url:
        # Qdrant Cloud refuses to filter on fields without an index. Repeating this is harmless.
        for field in ("metadata.source", "metadata.doc_id"):
            client.create_payload_index(s.kb_collection, field, PayloadSchemaType.KEYWORD)
    return QdrantVectorStore(client=client, collection_name=s.kb_collection, embedding=embeddings)
