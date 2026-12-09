# GovAssist frontend (Next.js)

The citizen-facing app: chat assistant, services and personalised checklists, and My journeys.
Next.js 16 (App Router) + TypeScript + Tailwind CSS 4. Interface in English, Sinhala and Tamil.

## Run it

```bash
cd frontend
npm install
npm run dev            # http://localhost:3000
```

The app calls the backend at `NEXT_PUBLIC_API_URL`, default `http://localhost:8000`.
Start the backend first (see the root README). To use another URL, create `frontend/.env.local`:

```bash
NEXT_PUBLIC_API_URL=http://localhost:4010   # e.g. the mock server from docs/api.md
```

## Pages

| URL | What | Task |
|---|---|---|
| `/` | Chat-first home: ask a question, answer streams in with official sources | GA-021, GA-027, GA-044 |
| `/?service=passport` | Chat focused on one service | GA-027 |
| `/services` | Search and browse services by category | GA-019 |
| `/services/[slug]` | Details, fees, offices; questions → personalised checklist; save to My journeys | GA-020 |
| `/journeys` | My journeys dashboard with progress | GA-045 |
| `/journeys/[id]` | Tick off documents and steps, set status, reminders (emailed by n8n) | GA-017, GA-045 |

## How it is organised

```
src/
  app/                 one folder per page (Next.js App Router)
  components/          shared pieces: Header, Chat, ChecklistView, LanguageProvider, useApi
  lib/
    api.ts             every backend call; pages never call fetch themselves
    sse.ts             reads the assistant's streamed answer (token → citations → done)
    i18n.ts            interface text in en / si / ta
    api-schema.ts      GENERATED from docs/openapi.yaml, never edit by hand
    types.ts           short names for the generated types
```

Rules we follow:
- **Types come from the API contract.** After changing `docs/openapi.yaml`, run `npm run gen:api`.
  If the backend and the frontend disagree, `npm run typecheck` fails before the demo does.
- **No login.** The first save creates an anonymous session; its token is kept in `localStorage`.
- **Language** is chosen in the header, remembered on the device, and sent with every request.
  Service content is translated by the backend; `i18n.ts` holds only the app's own labels.
- **Sources are never typed by the model.** The chat shows the citations the backend returns.
- **Ticks are stored by id**, never by position.

## Checks (same as CI)

```bash
npm run lint
npm run typecheck
npm test               # unit tests (vitest)
npm run build
```

Integration test against a running backend (creates and deletes one test journey):

```bash
RUN_API_TESTS=1 npx vitest run api.integration                    # PowerShell: $env:RUN_API_TESTS='1'
RUN_API_TESTS=1 RUN_LIVE_GEMINI=1 npx vitest run api.integration  # also one real Gemini answer
```

> Windows tip: run `npm test` from PowerShell. Git Bash in VS Code can start in `c:\...` (lower-case
> drive letter), which makes vitest load twice and fail with "Cannot read properties of undefined".
