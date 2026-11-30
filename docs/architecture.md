# Architecture (draft — finalised in GA-005)

```
 Next.js frontend (Vercel)  ──HTTP/JSON──▶  FastAPI backend (Railway/Render)
   EN / SI / TA UI                           ├─ catalogue + checklist + status APIs
                                             ├─ assistant (RAG over official guides, cited)
                                             └─ PostgreSQL + pgvector
```

| Decision | Choice | Reason |
|---|---|---|
| Repo | Monorepo: `backend/`, `frontend/`, `data/`, `docs/` | One CI, one place for the contract |
| Backend | Python 3.12, FastAPI | OpenAPI out of the box; Python suits the AI pipeline |
| Frontend | Next.js + TypeScript + Tailwind | Fast to build, good i18n support |
| Data store | PostgreSQL + pgvector | Structured data and embeddings in one database |
| Contract | `docs/openapi.yaml` (GA-009) | Lets frontend build against mocks in parallel |
