import json

from src import knowledge_base as kb
from src.config import get_settings
from src.vectorstore import get_vectorstore


def stored_count() -> int:
    store = get_vectorstore()
    return store.client.count(store.collection_name).count


def test_chunking_loses_no_text():
    """The starter kit's chunk_text drops the end of every article; ours must not."""
    for article in kb.load_articles(get_settings().docs_path):
        excerpts = [c.metadata["excerpt"] for c in kb.chunk_article(article)]
        assert excerpts, article.doc_id
        for sentence in article.content.split(". "):
            assert any(sentence in e for e in excerpts), (article.doc_id, sentence)


def test_sync_twice_adds_nothing(client):
    before = stored_count()
    kb.sync_knowledge_base()
    assert stored_count() == before == len(kb._wanted_chunks())


def test_sync_replaces_edited_article(client, tmp_path, monkeypatch):
    path = tmp_path / "docs.json"
    path.write_text(json.dumps({"docs": [{"doc_id": "D-01", "title": "T", "content": "New text."}]}))
    try:
        with monkeypatch.context() as m:
            m.setattr(get_settings(), "docs_path", path)
            kb._wanted_chunks.cache_clear()
            kb.sync_knowledge_base()
            assert stored_count() == 1
    finally:
        kb._wanted_chunks.cache_clear()
        kb.sync_knowledge_base()
    assert stored_count() > 1
