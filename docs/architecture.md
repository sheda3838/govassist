# Architecture (GA-005)

GovAssist helps Sri Lankan citizens understand and complete government services, with answers
grounded in official sources. Track: **Government Digitalisation** (AI Kasthiram, DevFest Sri Lanka 2026).
Competition rule: a **Google AI product must be at the core**, so the assistant runs on
**Gemini** with **Google ADK** agents.

## System overview

```mermaid
flowchart LR
  user([Citizen<br/>EN / SI / TA])

  subgraph FE[Frontend · Next.js · Murad]
    chat[Chat - home screen]
    browse[Search and service detail]
    dash[My journeys dashboard]
  end

  subgraph BE[Backend · FastAPI · Zaid]
    api[REST API<br/>docs/openapi.yaml]
    checklist[Checklist engine]
    subgraph ADK[Google ADK agents · Gemini]
      orch[Orchestrator agent]
      pass[5 service specialists<br/>passport · NIC · birth certificate<br/>driving licence · police clearance]
    end
    tools[Shared tools:<br/>retrieve · checklist · official links]
  end

  subgraph DB[MongoDB Atlas]
    svc[(services)]
    chunks[(chunks + embeddings<br/>Atlas Vector Search)]
    apps[(sessions · applications · reminders)]
  end

  gemini[[Gemini API<br/>answers + embeddings]]
  n8n[[n8n, run locally<br/>reminder workflow]]
  mail([Citizen email])

  user --> FE
  FE -- JSON / SSE --> api
  api --> checklist --> svc
  api --> orch --> pass & more
  orch & pass & more --> tools
  tools --> chunks & svc
  orch & pass & more --> gemini
  api --> apps
  n8n -- X-Automation-Key --> api
  n8n --> mail
```

## How a question is answered (RAG)

1. **Ingest (GA-011, GA-024):** official guides → cleaned text → chunks → Gemini embeddings →
   stored in MongoDB with `service_slug`, `source_url` and `last_verified`.
2. **Ask (GA-042):** the orchestrator agent works out which service the citizen means and asks
   follow-up questions (e.g. renewal? age?).
3. **Delegate (GA-043):** the specialist uses the shared tools: vector search for the most
   relevant official chunks, the checklist engine for personalised documents and steps.
4. **Answer (GA-025):** Gemini answers **only from the retrieved chunks** and cites them.
   If nothing reliable is found, it returns `fallback: true` with the official office (GA-026).
5. **Stream:** tokens go to the chat over Server-Sent Events, then citations, then the final answer.

## Decisions

| Decision | Choice | Reason |
|---|---|---|
| Repo | Monorepo: `backend/`, `frontend/`, `data/`, `docs/` | One CI, one place for the contract |
| Backend | Python 3.12, FastAPI | OpenAPI out of the box; Google ADK's main SDK is Python |
| Frontend | Next.js + TypeScript + Tailwind, Node 22 | Fast to build, good i18n support |
| **AI model** | **Gemini API** (Google AI Studio key) | **Required:** Google AI product at the core; handles Sinhala and Tamil |
| **Agents** | **Google ADK**: orchestrator + one specialist per service (`AGENT_MODE=multi`) | From the concept doc; specialists share tools instead of copying data |
| Specialists (GA-043) | `AGENT_MODE=multi`: the orchestrator calls one specialist per service (passport, NIC, birth certificate, driving licence, police clearance) through ADK's `AgentTool`, several in parallel for questions about more than one service. One factory (`build_specialist`) builds them all. Code loads each service's details into its specialist's instruction before every model call, in the citizen's language (so citation, office contact and the usual documents are always there); its tools are the checklist, search and `report_not_sure` locked to its service. A short per-service note comes only from that service's data. The orchestrator's general tools send each service to its specialist. `single` (default) keeps one agent | Each specialist only sees its own service. `AgentTool` returns only the specialist's text, not its tool events, so tools also record citations in the request context. Waiting on a working specialist is not "busy": the 25 s limit applies to silence, not to total time |
| Journey planner (GA-048) | Deterministic code, not an agent. Services declare which documents come from another service (`prerequisites`); the planner uses the checklist engine to keep only documents this citizen needs and doesn't have, and orders the services. Saved journeys are linked applications; a step is `locked` (calculated on every read) until the steps it depends on are `completed`, and the API refuses changes to it (409). In multi mode the orchestrator calls a `plan_journey` tool and the answer carries the plan, so the chat can offer to save it | The order and the locks must never depend on a model. The model explains; code decides |
| "Not sure" answers | Agents call `report_not_sure` before saying they are not sure; the answer is then a fallback with the office contact, even if a service page was read | Seen live: a "not sure" answer was shown as confident because the page had been read |
| Model backups | gemini-3.5-flash-lite → gemini-3.8-flash → gemini-3.5-flash (lite first: fastest and least overloaded in live tests); a model silent for 25 s before it starts answering counts as busy (tool calls count as activity), 60 s in total. Overload (500/503/504) and rate limits (429) both move the question to the next model | Overload and the free-tier limit (15 requests a minute) are per model (seen live on 2 and 3 Dec), so the backup is another model, not another key. Never switch after text was sent |
| Embeddings | Gemini embedding model | Same provider; multilingual |
| Database | **MongoDB Atlas** (free M0, cloud) | Service data is document-shaped; no local install or Docker |
| Vector search | Atlas Vector Search | Embeddings live next to the data; free tier |
| Automation | **n8n, run locally** (`npx n8n`), every 5 min: `POST /api/automation/reminders/claim` → send with Gmail SMTP → `/sent` or `/failed`. Setup: `automation/README.md` | Concept doc asks for at least one automation. Free, no deployment: n8n reaches the backend on localhost. The backend checks every rule (email, on/off, not completed, not locked) and writes the email; n8n decides nothing. Claims are reserved for 10 min so runs can't double-send; 3 tries, then `failed` |
| Contract | `docs/openapi.yaml`, guide in `docs/api.md` | Frontend builds against mocks in parallel |
| Languages | `?lang=en\|si\|ta` query parameter | Simple, cacheable, one URL scheme |
| Chat transport | Server-Sent Events (plain JSON also supported) | Answers feel fast |
| Auth (MVP) | Anonymous bearer session tokens | No accounts needed; sign-in optional (GA-016) |
| Errors | One `Error` shape for every endpoint | Frontend handles errors one way |
| Hosting | Optional (demo video is enough); Vercel + Render/Railway if time allows | Competition rule: hosting not required |

## Safety rules (from the concept doc)

- Answers come from official sources only, always cited, with a `last_verified` date.
- No invented requirements: unsure or out of scope → fallback to the official office.
- A passage is a source only if the model cites it. Document search returns candidates
  labelled `S1`, `S2`…, and the model puts the label after each sentence that uses one. Similar wording
  alone is not enough: measured on 2 Dec, off-topic questions scored up to 0.874 against relevant
  ones from 0.869, so no similarity cut-off can separate them. Search is always limited to one
  service, found first with `search_services`.
- Collect as little personal data as possible; email only with consent, for reminders.
- Reminders are reminders. We **never** claim to track a real government application.
- Never submit applications, make payments or change official records.
