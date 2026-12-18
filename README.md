# Hackathon project

```
backend/    FastAPI + LangGraph + Qdrant + Neon  (see backend/README.md, incl. EC2 deploy)
frontend/   Next.js app that talks to the backend
```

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

## Connecting a deployed frontend to the EC2 backend

- Set `NEXT_PUBLIC_API_URL=https://<your DOMAIN>` where the frontend is built (e.g. Vercel env vars), then rebuild.
- In the backend `.env`, set `CORS_ORIGINS=["https://<your-frontend-domain>"]`.
- An HTTPS frontend can't call an `http://` backend: use the Caddy HTTPS setup in `backend/README.md`.
