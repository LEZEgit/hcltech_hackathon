# Design doc

## Product
<!-- Filled in during ideation. -->
- **Problem:**
- **Users:**
- **Core idea:**
- **Demo flow:**
- **Out of scope:**

## Architecture
Next.js frontend (Vercel) → FastAPI backend (Cloud Run) → LangGraph agent with tools.
Documents and chat history in Neon Postgres, vectors in Qdrant, LLM and embeddings from OpenAI.
Details: `AGENTS.md`.

## Decision log
Newest first. Each entry: date, decision, why, what was rejected.

### 2026-12-18: Deploy the backend on Google Cloud Run
- **Why:** AWS account issues blocked EC2. Cloud Run gives HTTPS and a URL out of the box, builds from GitHub on push, and scales to zero.
- **Rejected:** AWS EC2 and GCP Compute Engine VMs (more setup: Docker, Caddy, a domain). Their deploy files stay in `backend/deploy/` as a fallback.

### 2026-12-18: OpenAI for both chat and embeddings
- **Why:** one API key. `gpt-5-mini` for chat, `text-embedding-3-small` (1536 dimensions, cheapest) for embeddings.
- **Rejected:** local fastembed embeddings (bigger image, slower cold starts). Anthropic models (no key yet). `LLM_MODEL` can still switch providers.

### 2026-12-18: Neon for Postgres, Qdrant Cloud for vectors, both in AWS us-east-2
- **Why:** state lives outside the container, so Cloud Run can stop and start freely. Same region keeps latency low. Neon also stores LangGraph chat history.
- **Rejected:** keeping data in memory or Python lists (lost on every restart or redeploy).

### 2026-12-18: Sync endpoints and agent
- **Why:** psycopg's async mode fails on Windows' default event loop, used in local development. Sync code runs in FastAPI's thread pool, which is enough for a demo.
- **Rejected:** async endpoints with an async checkpointer.

### 2026-12-18: No user accounts
- **Why:** login and passwords cost time a hackathon can't spare. An optional shared `X-API-Key` covers basic protection.
- **Rejected:** the template's JWT auth.
