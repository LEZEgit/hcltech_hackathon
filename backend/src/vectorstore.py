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
    return init_embeddings(s.embedding_model)


@lru_cache
def get_qdrant_client() -> QdrantClient:
    s = get_settings()
    if not s.qdrant_url:
        return QdrantClient(location=":memory:")
    return QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key)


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

    if not client.collection_exists(s.qdrant_collection):
        client.create_collection(
            s.qdrant_collection,
            vectors_config=VectorParams(size=size, distance=Distance.COSINE),
        )
    elif (existing := _collection_size(client, s.qdrant_collection)) != size:
        raise RuntimeError(
            f"Qdrant collection '{s.qdrant_collection}' stores {existing}-dimension vectors, "
            f"but {s.embedding_model} produces {size}. Set QDRANT_COLLECTION to a new name "
            f"(the app creates it) or delete the old collection."
        )

    # Qdrant Cloud refuses to filter on unindexed fields, so index the ones we filter by.
    # Creating an index that already exists is a no-op.
    for field in ("metadata.document_id",):
        client.create_payload_index(s.qdrant_collection, field, PayloadSchemaType.KEYWORD)
    return QdrantVectorStore(client=client, collection_name=s.qdrant_collection, embedding=embeddings)
