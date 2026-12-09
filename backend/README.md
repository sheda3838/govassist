# Backend (FastAPI) — owner: Zaid

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.db_setup              # create/update MongoDB collections + indexes (safe to re-run)
uvicorn app.main:app --reload      # http://localhost:8000/docs
pytest                              # tests (DB tests use a temporary database, dropped afterwards)
ruff check . && ruff format --check .
```

Settings come from the repo-root `.env` (see `.env.example`): `MONGODB_URI`, `MONGODB_DB`, `GEMINI_API_KEY`, `AUTOMATION_KEY`.
Data model: [docs/data-model.md](../docs/data-model.md).
