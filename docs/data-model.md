# Data model (GA-013)

Database: **MongoDB Atlas**, database `govassist`. Collections, validators and indexes are created
by `python -m app.db_setup` (idempotent; run it after pulling changes). Validators enforce only the
fields code relies on; the shapes below are the full convention.

| Collection | `_id` | Holds | Written by |
|---|---|---|---|
| `services` | slug (`passport`) | One document per service, all languages | GA-011 loader |
| `categories` | slug (`identity`) | Category names per language | GA-011 loader |
| `chunks` | ObjectId | Text chunks of official sources + Gemini embedding | GA-024 indexer |
| `sessions` | ObjectId | Anonymous sessions (token **hash** only), auto-deleted at `expires_at` | GA-016 |
| `applications` | UUID string | Saved journeys: answers, ticked ids, reminders | GA-017, GA-046 |
| `meta` | `schema` | Applied schema version | `db_setup` |

## `services`

Language-neutral fields at the top, translatable text under `content.<lang>`. The API picks
`content[lang]` and falls back to `content.en` (and reports `lang: "en"`).

```jsonc
{
  "_id": "passport",
  "category": "identity",
  "source_url": "https://www.immigration.gov.lk/",
  "last_verified": "2026-12-01",
  "apply_online_url": "https://www.immigration.gov.lk/",
  "related": ["nic", "birth-certificate"],
  // Journey planner (GA-048): this service's document `nic` comes from the `nic` service.
  // It only counts when the citizen's checklist requires that document and they don't have it.
  "prerequisites": [{ "document": "nic", "service": "nic" }],
  "fees": [{ "id": "normal", "amount": 10000, "currency": "LKR" }],
  "content": {
    "en": {
      "name": "Apply for a passport",
      "summary": "…",
      "agency": "Department of Immigration and Emigration",
      "processing_time": "…",
      "keywords": ["travel document"],               // extra search words
      "fees": { "normal": "Normal service" },          // labels keyed by fee id
      "documents": [{ "id": "nic", "name": "…", "description": "…", "required": true }],
      "steps": [{ "id": "photo", "title": "…", "detail": "…" }],
      "offices": [{ "name": "…", "address": "…", "hours": "…", "phone": "…" }],
      "questions": [{ "id": "is_renewal", "text": "…", "type": "boolean" }],
      "forms": [{ "id": "k35a", "name": "…", "url": "…" }],
      "notes": { "one-day": "Renewals can use the one-day service." }
    },
    "si": { "…": "same keys, translated" },
    "ta": { "…": "same keys, translated" }
  },
  "rules": [
    // Checklist engine (GA-015): which documents/steps apply for given answers.
    { "when": { "is_renewal": true }, "require_documents": ["old-passport"], "notes": ["one-day"] },
    { "when": { "age_group": "under16" }, "require_documents": ["parent-nic"], "exclude_documents": ["nic"] }
  ]
}
```

**Ids are stable** (`documents[].id`, `steps[].id`, `fees[].id`) and identical across languages, so
ticks and rules never depend on position or language.

**Translations can be partial.** Each section (documents, steps, offices…) falls back to English on
its own, so a Sinhala entry with only `name` and `summary` still shows everything else in English.

### Checklist rules (GA-015)

`POST /api/services/{slug}/checklist` with the citizen's answers returns the documents and steps
that apply. A rule fires when **every** condition in `when` matches (a list value means "any of").

| Rule field | Effect when the rule fires |
|---|---|
| `require_documents` | These `required: false` documents become required |
| `exclude_documents` | These documents are removed |
| `exclude_steps` | These steps are removed (the rest are renumbered; ids stay) |
| `notes` | These note ids (from `content.<lang>.notes`) are shown |

Documents marked `required: true` always apply unless excluded. A `required: false` document is
shown as **optional** while the question that decides it is unanswered, **hidden** once the answers
rule it out, and **optional** if no rule mentions it. Rules are checked at load time: an unknown
question, option, document, step or note id is an error.

## Loading data (GA-011)

Put files in `data/structured/`: `categories.json` (a list of `{ "_id", "names": { "en", "si"?, "ta"? } }`) and
`services/<slug>.json` (one service per file, shape above). Then:

```bash
cd backend && python -m app.load_services
```

Every file is validated first (unknown fields, missing ids, unknown categories, related or
prerequisite services, and prerequisite loops such as A needs B and B needs A);
if anything is wrong nothing is loaded and each problem is listed. Steps get their `order` from their
position in the list; `id`s never change.

## `applications`

```jsonc
{
  "_id": "6f1c2b8e-…",             // UUID, `id` in the API
  "session_id": ObjectId("…"),
  "service_slug": "passport",
  "answers": { "is_renewal": true },
  "completed_documents": ["nic"],
  "completed_steps": ["photo"],      // step ids, never positions
  "status": "in_progress",
  "notify_email": null,              // only with consent
  "reminders": [{ "id": "…", "kind": "appointment", "title": "…", "due_at": ISODate("…"), "status": "scheduled" }],
  "created_at": ISODate("…"), "updated_at": ISODate("…")
}
```

## Privacy

- Session tokens are stored as SHA-256 hashes; a leaked database does not leak usable tokens.
- Sessions expire automatically (TTL index). No names, NIC numbers or documents are stored.
