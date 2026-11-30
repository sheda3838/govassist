# Frontend (Next.js) — owner: Murad

Empty on purpose: the app is scaffolded in **GA-018** on branch `feature/frontend-scaffold`.

Suggested start:

```bash
cd frontend
npx create-next-app@latest . --typescript --eslint --tailwind --app --src-dir --use-npm
```

CI activates the frontend job automatically once `frontend/package.json` exists.
It runs `npm ci`, `npm run lint`, `npm test --if-present` and `npm run build`.
Call the backend through `NEXT_PUBLIC_API_URL` (see `.env.example`).
Until the real API is ready, run the mock server described in [docs/api.md](../docs/api.md).
