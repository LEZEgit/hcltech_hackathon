# Hackathon project

```
backend/    FastAPI + LangGraph + Qdrant + Neon  (see backend/README.md, incl. Cloud Run deploy)
frontend/   Next.js app that talks to the backend
```

## How to use the system

| | URL |
|---|---|
| Web app | https://hcltech-hackathon-ebon.vercel.app |
| API docs (try every endpoint in the browser) | https://hcltech-hackathon-git-29830570210.us-east4.run.app/docs |

### 1. Add documents
The assistant answers from documents you add. The web app has no upload yet, so use the
API docs page: open **POST /documents** → **Try it out** → enter a `title` and the `text` →
**Execute**. To upload a `.txt` or `.md` file instead, use **POST /documents/upload**.

From a terminal:
```bash
curl -X POST https://hcltech-hackathon-git-29830570210.us-east4.run.app/documents \
  -H "Content-Type: application/json" \
  -d '{"title": "Policy", "text": "Refunds are accepted within 30 days..."}'

curl -X POST https://hcltech-hackathon-git-29830570210.us-east4.run.app/documents/upload -F "file=@notes.md"
```
Each document is split into chunks and stored for search. **GET /documents** lists what
has been added; **GET /documents/search?q=...** shows which passages match a query.

### 2. Chat
1. Open the web app. The header should say **connected**. If it says **unreachable**, wait
   ~10 seconds (the backend may be starting up) and reload.
2. Type a question and press **Send**. The assistant searches your documents when the
   question is about them, and answers from general knowledge otherwise.
3. Follow-up questions keep the conversation's context. **New chat** starts a fresh one.
   Reloading the page also starts a new conversation.

### 3. If something goes wrong
- **Red `HTTP 502: Agent failed ...`**: the backend reached OpenAI but the call failed; the
  message says why (e.g. invalid key or no quota).
- **Red `Failed to fetch`**: the browser couldn't reach the backend: check the backend URL
  and that `CORS_ORIGINS` includes the web app's URL.
- **`HTTP 401`**: the backend requires an API key (`APP_API_KEY`). In the API docs, fill in
  the `x-api-key` field on each endpoint; in curl, add `-H "X-API-Key: <key>"`.

## Run both locally

Terminal 1, backend (http://localhost:8000/docs):
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
copy .env.example .env        # first time only; fill in keys
uvicorn src.main:app --reload
```

Terminal 2, frontend (http://localhost:3000):
```powershell
cd frontend
copy .env.example .env.local  # first time only
npm run dev
```

The page shows "connected" when it can reach the backend's `/health`, and sends
your messages to `POST /chat`.

## Connecting a deployed frontend to the deployed backend

- Set `NEXT_PUBLIC_API_URL=https://hcltech-hackathon-git-29830570210.us-east4.run.app` where the frontend is built (e.g. Vercel env vars), then rebuild.
- On the backend (Cloud Run variables), set `CORS_ORIGINS=["https://<your-frontend-domain>"]`.
