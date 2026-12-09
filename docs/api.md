# API contract — how to use it

The single source of truth is [`openapi.yaml`](openapi.yaml) (OpenAPI 3.1).

## Read it

Paste the file into https://editor.swagger.io, or run the backend and open http://localhost:8000/docs.

## Build the frontend against a mock (Murad)

```bash
# from the repo root; serves the examples in the contract on http://localhost:4010
npx @stoplight/prism-cli mock docs/openapi.yaml -p 4010
```

Set `NEXT_PUBLIC_API_URL=http://localhost:4010` until integration checkpoint 1 (4 Dec),
then switch to `http://localhost:8000` (real backend). Nothing else should change.

Useful Prism tricks:
- Force an error response to test error states: add the header `Prefer: code=404`.
- Get random data instead of the example: `Prefer: dynamic=true`.

## Endpoints at a glance

| Method | Path | Purpose | Task |
|---|---|---|---|
| GET | `/api/health` | Liveness | — |
| GET | `/api/categories` | Browse categories | GA-019 |
| GET | `/api/services?q=&category=&lang=&limit=&offset=` | Search services | GA-014, GA-019 |
| GET | `/api/services/{slug}` | Service details + personalisation questions | GA-014, GA-020 |
| POST | `/api/services/{slug}/checklist` | Personalised documents and steps | GA-015, GA-020 |
| GET | `/api/services/{slug}/forms/{form_id}` | Field-by-field form guide | GA-028 |
| POST | `/api/sessions` | Anonymous session token | GA-016 |
| GET/POST | `/api/applications` | List / save tracked applications 🔒 | GA-017 |
| GET/PATCH/DELETE | `/api/applications/{id}` | Read / tick off / remove 🔒 | GA-017 |
| POST | `/api/journeys/plan` | Which services, in which order, for a goal (saves nothing) | GA-048 |
| POST | `/api/journeys` | Save a planned journey: one application per step, later steps locked 🔒 | GA-048 |
| POST/DELETE | `/api/applications/{id}/reminders[/{reminder_id}]` | Add / cancel reminders on a journey 🔒 | GA-046, GA-045 |
| POST | `/api/automation/reminders/claim` | Reminder emails ready to send (backend checks every rule) 🔑 | GA-047 |
| POST | `/api/automation/reminders/{id}/sent` | Mark a reminder emailed 🔑 | GA-047 |
| POST | `/api/automation/reminders/{id}/failed` | Sending failed: retry later (3 tries) 🔑 | GA-047 |
| POST | `/api/assistant/ask` | Cited answer from the ADK agents on Gemini (JSON or SSE stream) | GA-042, GA-027 |

🔒 = needs `Authorization: Bearer <token>` from `POST /api/sessions`.
🔑 = needs the `X-Automation-Key` header (n8n only, never the browser).

## Rules everyone follows

- **Language:** `?lang=en|si|ta`. Responses echo the language actually used.
- **Errors:** always `{ "error": { "code", "message", "details?" } }`. Show `message` to users.
- **Streaming chat:** send `Accept: text/event-stream`; events are `token`, `citations`, `done`, `error`.
- **Checklist ticks:** store step and document **ids**, never positions (`order` changes between lists).
- **Fallback answers:** when `fallback` is `true`, show the answer with the official office contact,
  not as a confident answer. `contact` holds the office to show.

## Changing the contract

1. Edit `openapi.yaml` in its own PR into `dev` and tag the other developer.
2. Adding optional fields or new endpoints is safe. Renaming, removing or retyping a field is a
   breaking change, and both developers must agree.
3. CI (`backend/tests/test_openapi_contract.py`) checks that the file is valid, that every example
   matches its schema, and that the backend serves no endpoint missing from the contract.
