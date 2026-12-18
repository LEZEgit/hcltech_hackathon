"""Check that the Neon and Qdrant settings in .env work. Prints no secrets.

Run from the backend folder:  python scripts/check_connections.py
"""

import os
import sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import get_settings  # noqa: E402

s = get_settings()
ok = True

# Neon
if not s.database_url:
    print("Neon:   DATABASE_URL is empty, so the app uses local SQLite")
else:
    host = urlparse(s.psycopg_url).hostname or "?"
    try:
        import psycopg

        with psycopg.connect(s.psycopg_url, connect_timeout=15, prepare_threshold=None) as conn:
            version = conn.execute("select version()").fetchone()[0].split(",")[0]
        print(f"Neon:   OK  ({host}, {version})")
        if "-pooler" not in host:
            print("        note: this is the direct endpoint. The pooled one (host contains -pooler) is better for the app.")
    except Exception as e:
        ok = False
        print(f"Neon:   FAILED ({host}): {type(e).__name__}: {e}")

# Qdrant
if not s.qdrant_url:
    print("Qdrant: QDRANT_URL is empty, so the app uses in-memory Qdrant")
else:
    try:
        from qdrant_client import QdrantClient

        client = QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key, timeout=15)
        names = [c.name for c in client.get_collections().collections]
        print(f"Qdrant: OK  ({urlparse(s.qdrant_url).hostname}, collections: {names or 'none yet'})")
    except Exception as e:
        ok = False
        print(f"Qdrant: FAILED ({urlparse(s.qdrant_url).hostname}): {type(e).__name__}: {e}")

sys.exit(0 if ok else 1)
