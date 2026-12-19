"""Check that the Qdrant settings in .env work. Prints no secrets.

Run from the backend folder:  python scripts/check_connections.py
"""

import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import get_settings  # noqa: E402
from src.vectorstore import get_qdrant_client  # noqa: E402

s = get_settings()
if not s.qdrant_url:
    print("Qdrant: QDRANT_URL is empty, so the app uses in-memory Qdrant")
    sys.exit(0)

host = urlparse(s.qdrant_url).hostname
try:
    names = [c.name for c in get_qdrant_client().get_collections().collections]
    print(f"Qdrant: OK  ({host}, collections: {names or 'none yet'})")
except Exception as e:
    print(f"Qdrant: FAILED ({host}): {type(e).__name__}")
    sys.exit(1)
