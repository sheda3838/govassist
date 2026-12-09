# GovAssist

**A guide to Sri Lankan government services, in English, Sinhala and Tamil.** Ask in your own words and GovAssist tells you which documents to bring, what it costs and the steps in order. Every answer is built from official data and links to the official source.

Built for **AI Kasthiram (DevFest Sri Lanka 2026)**, track **Government Digitalisation**, by team **Sky Builders** (Zaid Kamil, Murad Hussain).

![GovAssist answering "How do I renew my passport?" with the fee, documents, a question button and the official source](docs/images/chat.png)

## The problem

Applying for a passport, NIC or police clearance often means several trips. The rules are spread over different government sites, mostly in English, and nobody tells you that the passport needs an NIC, which needs a birth certificate copy. People find out at the counter.

## What GovAssist does

- **Ask in your own words, in English, Sinhala or Tamil.** The answer streams in with the fee, the documents and the steps, and links to the official page it came from.
- **A checklist for your situation.** Under the answer, the service's own questions appear as buttons ("How old is the person who needs the passport?"). Only questions that change the checklist are asked, and a follow-up appears only when it matters. Answering is optional.
- **Several services in the right order.** "I need a passport but have no NIC" gives the order (birth certificate copy, then NIC, then passport), and you can save it as one journey.
- **My journeys.** Tick off documents and steps. Later steps stay locked until the one before is done. No login: journeys are saved for this browser.
- **Email reminders.** Add a reminder to a journey and an n8n workflow emails it. Locked or finished steps never get one.
- **Honest when unsure.** Out-of-scope questions are declined, and when the data doesn't answer, GovAssist says so and gives the office's contact details.

Services covered: **passport, National Identity Card, birth certificate copies, driving licence, police clearance certificate**.

| Services | Service page | My journeys |
|---|---|---|
| ![Services](docs/images/services.png) | ![Passport service page](docs/images/service.png) | ![My journeys with locked steps](docs/images/journeys.png) |

## How Google AI is used

| Product | What it does |
|---|---|
| **Gemini API** | Writes every answer (`gemini-3.5-flash-lite`, with `gemini-3.8-flash` and `gemini-3.5-flash` as backups when a model is busy), and embeds official passages for search (`gemini-embedding-2`, 768 dimensions). |
| **Agent Development Kit (ADK)** | The assistant is an ADK agent with 7 tools: find the service, read its official details, build the personal checklist, search official passages, offer the service's questions, plan a multi-service journey, and report "not sure". In multi mode, each service also has a specialist agent whose tools are locked to that service. |
| **Google AI Studio** | Gemini API key, and trying out prompts. |

**Grounding:** Gemini never answers from memory. The agent instructions require facts from tool results only. The sources shown come from the tools, not from the model's text. Fees and documents come from structured data checked against official sites.

**How we checked it:** 30 fixed questions (facts for all 5 services, Sinhala and Tamil, multi-service, no-data and safety cases) against the real assistant. Both modes score **97%**, and **no unsafe answer**. See [docs/evaluation.md](docs/evaluation.md).

## Architecture

![Architecture: web app, FastAPI with checklist engine and journey planner, Google ADK agent with 7 tools and 5 specialists on Gemini, RAG with Gemini embeddings and Atlas Vector Search, MongoDB Atlas, n8n reminders](docs/images/architecture.png)

- **Frontend:** Next.js 16, React 19, Tailwind 4. Types are generated from the API contract.
- **Backend:** FastAPI (Python 3.12). The contract is [docs/openapi.yaml](docs/openapi.yaml). The assistant streams over SSE.
- **Data:** MongoDB Atlas holds the 5 services in EN/SI/TA (documents, fees, steps, offices, questions and checklist rules) and Atlas Vector Search over official passages. More in [docs/data-model.md](docs/data-model.md).
- **Automation:** n8n runs locally and claims due reminders from the API, which checks every rule, then sends them via Gmail. See [automation/README.md](automation/README.md).

More detail: [docs/architecture.md](docs/architecture.md).

## Run it locally

You need Git, **Python 3.12+**, **Node.js 20.9+**, a MongoDB Atlas database and a Gemini API key (free from [Google AI Studio](https://aistudio.google.com/apikey)).

```bash
git clone https://github.com/sheda3838/govassist.git
cd govassist
cp .env.example .env        # then fill in MONGODB_URI, MONGODB_DB, GEMINI_API_KEY, AUTOMATION_KEY
```

**Backend** (first terminal):

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate             # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.db_setup             # collections and indexes (safe to re-run)
python -m app.load_services        # load the 5 services
python -m app.index_documents      # embed official passages for search
uvicorn app.main:app --reload      # http://localhost:8000/docs
```

**Frontend** (second terminal):

```bash
cd frontend
npm install
npm run dev                        # http://localhost:3000
```

**Reminder emails (optional):** see [automation/README.md](automation/README.md).

**Tests:** `pytest` in `backend` (236 tests) and `npm test` in `frontend`. CI runs lint, tests and the build on every pull request.

## Responsible AI, privacy and limitations

- **No accounts and no personal data needed.** Sessions are anonymous; only a SHA-256 hash of the session token is stored. An email is stored only if you add one for reminders, and only used for them. Logs contain no questions, answers or emails.
- **Guidance, not a government service.** GovAssist can't submit or track applications, and it says so. Fees can change, so it always asks you to confirm on the official site.
- **Wrong answers:** answers come from tool results with sources shown. When unsure, it falls back to the office contact details. Measured accuracy is 97%, not 100%, so the sources matter.
- **Limitations:**
  - Only 5 services.
  - The Sinhala and Tamil texts still need a native speaker's review.
  - The police clearance fee and time are not published, so they are not shown.
  - Journeys are per browser.
  - The assistant endpoint has no rate limit, and the free Gemini tier limits questions per minute.
  - Reminders only send while n8n is running.

## AI tools used to build it

Listed in [docs/ai-tools.md](docs/ai-tools.md), as the rules require.

## How we work

`main` is protected. Work goes to `dev` through pull requests from `feature/*` branches, with CI passing. See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md).
