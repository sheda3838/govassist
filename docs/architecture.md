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
| Contract | `docs/openapi.yaml` (GA-009), guide in `docs/api.md` | Lets frontend build against mocks in parallel |
| Languages | `?lang=en\|si\|ta` query parameter | Simple, cacheable, one URL scheme |
| Chat | Server-Sent Events streaming (plain JSON also supported) | Answers feel fast |
| Auth (MVP) | Anonymous bearer session tokens | Sign-in is optional per GA-016 |
| Errors | One `Error` shape for every endpoint | Frontend handles errors one way |
