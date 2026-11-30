# GovAssist

Helps citizens understand and complete government services: what to bring, which steps to follow, and answers to their questions, with every answer cited to an official source.

## Layout

```
backend/   FastAPI API (Zaid)
frontend/  Next.js app (Murad)
data/      raw official sources and structured service JSON
docs/      architecture, API contract (openapi.yaml + api.md), contributing guide
.github/   CI and PR template
```

## Quick start

```bash
cp .env.example .env
cd backend && pip install -r requirements-dev.txt && uvicorn app.main:app --reload
```

The frontend setup is in [frontend/README.md](frontend/README.md).

## How we work

Read [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md). In short: `main` is protected, all work goes to `dev` through PRs from `feature/*` branches, and CI must pass.
