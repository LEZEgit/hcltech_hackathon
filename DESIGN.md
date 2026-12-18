# System Design Document

## 1. Problem Statement

## 2. Target Users

## 3. Existing Workflow and Pain Points

## 4. Proposed Solution

## 5. Assumptions
Kept in [`ASSUMPTIONS.md`](ASSUMPTIONS.md).

## 6. Functional Requirements

## 7. Non-Functional Requirements

## 8. MVP Scope

## 9. System Architecture
```mermaid
flowchart LR
    U[User's browser] --> FE["Next.js frontend<br/>(Vercel)"]
    FE -- "HTTPS + CORS" --> API["FastAPI backend<br/>(Cloud Run)"]
    API --> AG["LangGraph agent<br/>+ tools"]
    AG -- "chat + embeddings" --> OAI[(OpenAI)]
    AG -- "search_documents" --> QD[(Qdrant<br/>vectors)]
    API -- "documents" --> QD
    API -- "document records" --> PG[(Neon Postgres)]
    AG -- "chat history per thread_id" --> PG
```

Next.js frontend → FastAPI backend → LangGraph agent with tools (currently `search_documents`).
- Neon Postgres: document records and LangGraph chat history (per `thread_id`)
- Qdrant: document chunks as vectors, for semantic search
- OpenAI: chat model and embeddings

Code layout: `AGENTS.md`.

## 10. End-to-End Data Flow

## 11. Role of AI

## 12. Technology Choices and Justifications
| Area | Choice | Why |
|---|---|---|
| Backend | FastAPI (Python) | Fast to build; LangChain/LangGraph are Python-first |
| Agent | LangChain `create_agent` + LangGraph checkpointer | Tool calling and persistent chat history with little code |
| LLM | OpenAI `gpt-5-mini` | Key already available; cheap and fast. Switchable via `LLM_MODEL` |
| Embeddings | OpenAI `text-embedding-3-small` (1536 dims) | Cheapest OpenAI embedding model; same key |
| Vector DB | Qdrant Cloud (AWS us-east-2) | Managed; same region as Neon |
| Database | Neon Postgres (AWS us-east-2) | Managed, serverless Postgres; also stores agent chat history |
| Backend hosting | Google Cloud Run (us-east4) | HTTPS URL out of the box, deploys from GitHub on push, scales to zero |
| Frontend | Next.js on Vercel | Built for Next.js, free, HTTPS, deploys on push |
| Auth | None (optional shared `X-API-Key`) | Accounts cost time a hackathon can't spare |

## 13. Alternatives Considered
- **AWS EC2 / GCP Compute Engine VM** instead of Cloud Run: AWS was blocked by account issues, and a VM needs Docker, Caddy and a domain. Deploy files kept in `backend/deploy/` as a fallback.
- **Local fastembed embeddings** instead of OpenAI: no per-call cost, but a bigger image and slower cold starts.
- **Anthropic models**: no key yet. Still possible by changing `LLM_MODEL`.
- **In-memory data (Python lists)** instead of Neon: lost on every restart or redeploy.
- **JWT user accounts** (from the original template): removed to save time.
- **Async endpoints**: psycopg's async mode fails on Windows' default event loop used in local development.

## 14. Trade-offs
- **Cloud Run cold starts:** the first request after idle takes ~10 s. Set min instances to 1 for the demo.
- **Sync code:** simpler and works on Windows, but handles fewer concurrent requests than async. Enough for a demo.
- **OpenAI embeddings:** each document and search costs a small amount and needs the network.
- **No migrations:** tables are created at startup but never altered. Schema changes mean dropping or renaming a table.

## 15. Security and Privacy

## 16. Failure Scenarios and Mitigation

## 17. Success Metrics and Evaluation

## 18. Deployment Architecture
- **Frontend:** Vercel, root directory `frontend/`, redeploys on push to `main`. `NEXT_PUBLIC_API_URL` points to the backend.
- **Backend:** Cloud Run service in us-east4 (Virginia), built from `backend/Dockerfile` by Cloud Build on push to `main`. Secrets are Cloud Run environment variables, never in git.
- **Data:** Neon and Qdrant Cloud, both in AWS us-east-2 (Ohio), a few ms from us-east4.
- **CORS:** the backend only allows the Vercel production URL (`CORS_ORIGINS`).

## 19. Current Limitations

## 20. Future Improvements
