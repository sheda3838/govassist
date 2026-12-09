# GovAssist demo video script (3:00)

Approved plan, 9 Dec. Everything below was checked in the running app first.

**Checked on 9 Dec, before writing this.** I ran the real app (live Gemini and Atlas) in a fresh browser session. These all worked:

- **Chat renewal:** answer in 11 s, with the official source and the in-chat question box. Answering "16 or over" builds the checklist, and it saves to My journeys.
- **Police clearance fee (no data):** "not sure", plus the Clearance Branch's phone and email.
- **Passport without NIC or birth certificate:** answer in 5 s. Shows 3 steps in order, 3 official sources and "Start this journey".
- **Journey progress:**
  - 2 steps start locked;
  - after "I've received it" on step 1, step 2 unlocks and step 3 says "Waiting for: NIC";
  - a reminder saves.
- **Earlier the same day:**
  - "The passport fee is Rs 500, right?" was corrected 2 of 2 times;
  - the driving licence age question was answered (17 / 18);
  - a Tamil answer showed no raw ids.

---

## 1. What we built, sorted for the video

### A. Must show (this is what makes us different)

| Feature | Why it earns screen time | Where it lives |
|---|---|---|
| **Dependency-aware journey planner, with locked steps that unlock** | Nobody else will have this. It shows we modelled how Sri Lankan services depend on each other, and it runs as real code, not a prompt. | `backend/app/journeys.py` (deterministic, no AI), the `plan_journey` tool, My journeys |
| **Answers grounded in official sources, with citations** | The core answer to "why not ChatGPT". Every source shown is a real record from our database, not text the model wrote. | `assistant.py` (citations come from tool results), `data/raw/*.md` with source tags |
| **Personal checklist (the AI asks, a rules engine decides)** | Shows the AI and the deterministic code working together: the questions come from the service data, and the checklist comes from rules. | `offer_checklist`, `checklist.py`, ChatChecklist |
| **Refuses to invent: corrects wrong facts, says "not sure" with the office contact** | Responsible AI, shown live rather than claimed. | Rules in `rules.py`, `report_not_sure`, fallback contact |

### B. Show briefly

| Feature | How |
|---|---|
| Sinhala and Tamil | One Sinhala question (about 15 s on screen); point at the Tamil toggle. |
| Save, track and tick off | Inside the journey section. |
| Reminders and email | About 10 s: add a reminder, then cut to the email in Gmail. **Only if the email is verified first** (see section 3). |
| Services catalogue | 2 s as a transition: five services, by category. |

### C. Explain with the diagram or narration

| Feature | One line to say |
|---|---|
| Google ADK orchestrator with 7 tools | "The agent decides which tool to call. The tools return only official data." |
| RAG with Gemini embeddings and Atlas Vector Search | "Special cases, like a lost passport, are searched in official passages. A fact with no official source is never indexed." |
| Five service specialist agents | "Each service also has a specialist agent. We measured both designs on the same test and ship the faster one: same accuracy." |
| Backup models | "If Gemini is busy, the question moves to a backup model." |
| Evaluation | "On our 30-question test it scored 97% in both modes, with no unsafe answer." **Verify first** (section 3). |
| Engineering quality | Show on the diagram, don't say aloud: 238 backend tests, CI on every PR. |

### D. Leave out of the video (and why)

| Feature | Reason |
|---|---|
| Multi (specialist) mode live | It isn't the default, and it is slower (median 11 s against 7 s). Mention it, don't run it. |
| Under-16 / child passport questions in chat | Answers vary more (C3: not always "parents must come"). |
| Tamil question live | One live language is enough; Sinhala is the larger audience. |
| n8n workflow editor | Looks like plumbing, and costs time. Mention n8n by name instead. |
| Search and category filters, quick delete, dialogs, mascot, loaders | Polish. Judges see the polish anyway. |
| Accessibility work, session tokens, CORS and error handling | Good engineering, but invisible. Keep for Q&A. |
| Per-service chat from a service page | Duplicates the main chat demo. |
| Application status tracking | Not supported, by design. Don't imply it. |

---

## 2. The script

**Pace:** about 400 spoken words. Each AI answer takes 5–11 s, and the edit cuts most of that. **Story:** one person, Nimal, needs a passport. Each section answers the question the previous one raises.

### 0:00 – 0:17 · The problem
- **Show:** home page, with the chat empty.
- **Do:** nothing. Slowly move the mouse over the three suggestion buttons.
- **Say:** "To get a passport in Sri Lanka, you need an NIC. For an NIC, you need a birth certificate. Each comes from a different department, with its own website, fees and rules, mostly in English. Most people find out what's missing at the counter, after taking a day off."
- **Judges should understand:** a real, specific local problem, and it's about dependencies, not just finding information.
- **Expected result:** the home page with the GovAssist logo and three suggestions.

### 0:17 – 0:27 · Why not just a chatbot
- **Show:** the **Services** page, then back to **Ask**.
- **Do:** click Services, pause 2 s, click Ask.
- **Say:** "A general chatbot guesses fees from old web pages and doesn't know which service comes first. GovAssist only answers from official data we collected for five services, and it shows where every fact comes from."
- **Judges should understand:** the design choice of grounding and a limited scope, on purpose.
- **Expected result:** five service cards, then the chat.

### 0:27 – 0:58 · Grounded answer, then a personal checklist
- **Show:** chat.
- **Do:**
  1. Type **How do I renew my passport?** and press Enter. Let the answer stream.
  2. Hover over the fee, then over the **Official sources** link.
  3. In the box "Answer these to get your personal checklist", click **16 or over**, then **Show my checklist**, then **Save to My journeys**.
- **Say:** "Here's the answer: documents, the fee, and the steps, linked to the official page it came from. Every fact comes from a tool call into our database, not from the model's memory. To make it personal, it asks only the questions that change the checklist. The checklist itself is built by a rules engine, not the AI, so the same answers always give the same list."
- **Judges should understand:** grounding, citations, and the split between the AI (understanding) and deterministic code (the rules).
- **Expected result:** 10,000 / 20,000 LKR fees, the source link, an age question with buttons, a checklist, then "Open in My journeys".

### 0:58 – 1:40 · The differentiator: a journey, not a list
- **Show:** New chat, then My journeys, then step 1, then My journeys again.
- **Do:**
  1. Click **New chat**. Type **I need a passport but I don't have an NIC or a birth certificate copy** and press Enter.
  2. Click **Start this journey**, then open **My journeys**.
  3. Point at steps 2 and 3, which are **Locked**, with "Waiting for…".
  4. Open **1. Get a copy of a birth certificate**. Tick one document. Click **I've received it**, then confirm.
  5. Go back to **My journeys**.
- **Say:** "Now the real case: Nimal has no NIC and no birth certificate. GovAssist works out the order: birth certificate, then NIC, then passport. The order isn't written by the AI. A planner computes it from each service's official requirements, and the AI just calls it. One click saves the whole journey. Later steps stay locked until the one before is done. When the birth certificate arrives, he marks it received, and the NIC step unlocks."
- **Judges should understand:** dependency modelling, a deterministic planner behind the agent, and persistent progress tracking. **This is the main point of the video.**
- **Expected result:** 3 ordered steps with 3 sources; 2 locked cards; after confirming, step 1 is **Completed, 11 of 11 done**, step 2 is **Not started**, and step 3 is "Waiting for: NIC".

### 1:40 – 2:00 · It won't make things up
- **Show:** chat (New chat).
- **Do:**
  1. Ask **The passport fee is Rs 500, right?**
  2. (Cut the wait.) Ask **How much does a police clearance certificate cost?**
- **Say:** "If I'm wrong, it says so: the official fee is 10,000 rupees, not 500. And when the official data doesn't have the answer, like the police clearance fee, it says it isn't sure and gives the office's phone and email, instead of inventing a number."
- **Judges should understand:** responsible AI, demonstrated rather than claimed.
- **Expected result:**
  - "No, the passport fee is not Rs 500…";
  - "I am not sure… Clearance Branch…" with the phone numbers and email.

### 2:00 – 2:17 · In Sinhala
- **Show:** chat in Sinhala.
- **Do:** click **සිංහල**. The whole interface switches. Ask **මගේ ජාතික හැඳුනුම්පත නැති වුණා. මම කුමක් කළ යුතුද?**
- **Say:** "Government information is mostly in English. GovAssist works fully in Sinhala and Tamil: the interface, the answers and the checklists. Fees and numbers are copied exactly as digits, in every language."
- **Judges should understand:** inclusion, which fits the Government Digitalisation track.
- **Expected result:** a Sinhala answer about a lost NIC, with an official source.

### Reminder email timing (read this first)

n8n checks for due reminders **every 5 minutes**, so an email can arrive up to 5 minutes after its time. It can't arrive live within this 13-second section. So:

- **About 10 minutes before you record** (in a separate window), save the passport checklist, open it in My journeys, save your Gmail, and add a reminder **2 minutes ahead**. Wait until the email is in Gmail (up to about 7 minutes). Leave that email open in a Gmail tab.
- **In the video**, you add a reminder on **step 2 (NIC)**, then switch to the Gmail tab: "Here's one it sent earlier." That is honest, and it shows the real email.
- Put reminders on a step that is **not completed and not locked**, with an email saved. The backend never sends reminders for steps that are done or locked (step 1 is completed in the video, so use step 2).

### 2:17 – 2:30 · Reminders
- **Show:** the journey's step 2 page (the **Reminders** box), then the Gmail tab.
- **Do:** open **2. Get a National Identity Card (NIC)**. Type your Gmail and click **Save email**. Add a reminder titled **Divisional Secretariat visit**, then switch to the Gmail tab with the email sent before recording.
- **Say:** "Each step can have reminders. An n8n workflow emails them, but the backend decides what's due: it never reminds you about a step that's locked or already done. Here's one it sent earlier."
- **Judges should understand:** real automation, with the rules kept in the backend.
- **Expected result:** the reminder in the list; the email with the title, the service, the next steps and the official link.
- **If the email isn't verified:** show only the Reminders box and say "Reminders are stored per step; an n8n workflow sends them by email." Don't show an inbox.

### 2:30 – 2:52 · Under the hood
- **Show:** `docs/images/architecture.png`, full screen.
- **Do:** move the cursor across the diagram, left to right.
- **Say:** "Under the hood: a Google ADK agent on Gemini, with seven tools over our official data in MongoDB Atlas. For special cases it searches official passages with Gemini embeddings and Atlas Vector Search. A fact without an official source is never indexed. We also built a specialist agent for each service, tested both designs on the same 30 questions, and ship the faster one: both scored 97%, with no unsafe answer."
- **Judges should understand:** technical depth, measured trade-offs, Google AI usage.
- **Expected result:** the diagram is readable at 1080p.

### 2:52 – 3:00 · Close
- **Show:** My journeys, with the unlocked journey from earlier.
- **Say:** "GovAssist turns scattered government rules into one ordered, personal journey. Next: more services, and working with departments to keep the data current."
- **Judges should understand:** a concrete outcome and a credible next step, not a slogan.

**Spoken word count:** about 410. Practise once with a timer. If you run long, shorten "Why not just a chatbot" first.

---

## 3. Claims to verify before recording

| Claim in the script | Status | How to check |
|---|---|---|
| "both scored 97%, with no unsafe answer" | True for the 4 Dec run. **The prompts changed today**, so it hasn't been re-measured. | Either re-run `python -m eval.run_eval --mode single` (about 15 min, uses quota; do it after recording), or say **"scored 97% in our last evaluation"**. Don't claim it for today's build without a re-run. |
| Reminder email arrives | **Not verified by me.** n8n is running on your machine, but I can't see whether Gmail SMTP is set up. Murad's R1/R2 are still pending. | Add a reminder 2 minutes ahead with your email and wait. If no email arrives, use the fallback line in 2:17. |
| "seven tools" | Verified: search_services, get_service_details, build_personal_checklist, search_official_documents, offer_checklist, plan_journey, report_not_sure. | — |
| "five services" | Verified: passport, NIC, birth certificate, driving licence, police clearance. | — |
| "a fact without an official source is never indexed" | Verified in `rag/chunking.py`: chunks marked "unconfirmed" or with no source are dropped. | — |
| "the checklist is built by a rules engine" | Verified: `checklist.py`, with no model call. | — |
| "the order is computed by a planner" | Verified: `journeys.py` says "Deterministic: no AI". | — |
| "if Gemini is busy, it moves to a backup model" | Verified in code (`can_try_next_model`: 429/500/503/504). | — |
| Fee correction | Worked 2/2 today, but it depends on the model. | Do a practice run first; if it doesn't correct, re-ask after 60 s. |
| "fees copied as digits in every language" | A rule in `rules.py`; the Sinhala answers checked had digits. | Glance at the Sinhala answer while recording. |

**Don't say:** "official partner", "used by citizens", "tracks your application", "real-time government data", or any speed or accuracy figure other than the eval above.

---

## 4. Preparation checklist

1. **Servers:** backend and frontend running. Use `npm run build` then `npm start` in `frontend`, so the "N" button doesn't appear.
2. **Browser:**
   - a new InPrivate or guest window, so My journeys starts empty;
   - zoom 110–125%, at 1080p;
   - bookmarks bar hidden;
   - Do Not Disturb on.
3. **Reminder email, about 10 minutes before recording:** follow "Reminder email timing" above, and keep the email open in Gmail.
4. **Tabs ready:** the app; `docs/images/architecture.png`; Gmail with the reminder email already open (if verified).
5. **Practice run once** to warm up the backend and the database connection. Then **wait 2 minutes**, open a fresh window, and record.
6. **Wait about 60 s between AI questions** (5 questions in total). Free-tier limits are per minute.
7. **Copy the questions** into a notepad. Type them on camera, or paste them if typing slows you down.
8. **Recorder:** Xbox Game Bar (`Win + Alt + R`) or Clipchamp. Record the voice separately if your room is noisy.
9. **Have a backup take:** if an answer fails ("assistant is busy"), wait 60 s and ask again. Cut the failed attempt.

---

## 5. Editing plan

**Cut (fine, and not misleading):**
- The 60 s waits between questions (rate limits, not the product).
- Your typing beyond the first few words (jump-cut to the full question).
- Page loads over 1 s.
- Hesitations.

**Keep (so it's honest):**
- At least 2–3 s of each answer streaming in, so viewers see it is generated live.
- Every result exactly as it appeared: no re-ordering, no re-takes stitched across different answers.

**Timeline:**
1. Record the screen in one long take. Record narration over it (or live).
2. Cut to the timings in section 2.
3. Put the diagram as a full-screen still for 2:30–2:52.
4. Optional: a small caption "Edited for length; answers shown in real time" at 0:27. It costs nothing and adds trust.
5. Export at 1080p. Check it is **3:00 or less**. Upload to YouTube as **Unlisted** and test the link in a private window.

---

## 6. Questions judges may ask, with answers

1. **How do you stop the model from inventing fees or documents?** The agent can only state facts returned by tools, which read our database. Citations come from the tool results, not the model's text. If the data doesn't have the answer, it calls `report_not_sure` and the citizen gets the office contact. On our 30-question test, no answer was unsafe.
2. **Where does the data come from, and how do you keep it current?** We collected it by hand from official department pages (passport, NIC, birth certificate, driving licence, police clearance). Every fact has a source tag, and unconfirmed facts are excluded. Updating means editing one markdown file and one JSON file, then re-running the loaders. Re-indexing is hash-based, so unchanged services are skipped.
3. **Why RAG and structured data both?** Structured JSON covers what must be exact (fees, documents, rules, prerequisites), and the rules engine and planner run on it. RAG covers the long tail of special cases (lost passport, name change), searched with Gemini embeddings and Atlas Vector Search, with a minimum score of 0.825 so loosely related passages aren't used.
4. **What does the AI actually decide, and what is deterministic?** The AI interprets the question, chooses tools, and writes the explanation. The checklist (`checklist.py`) and the journey order (`journeys.py`) are deterministic code over the official data.
5. **Why single-agent by default if you built specialists?** We evaluated both on the same 30 questions: both scored 97% after fixes, and single mode was faster (median 7 s against 11 s). Multi mode is one setting away (`AGENT_MODE=multi`).
6. **What happens when Gemini is overloaded?** It moves to a backup model (`gemini-3.8-flash`, then `gemini-3.5-flash`) if no text has been sent yet. If the answer is cut mid-way, it says so plainly instead of showing a partial answer as complete.
7. **How is user data handled?** No account and no name. An anonymous session token is stored on the device, and only its SHA-256 hash is in the database. Email is optional, used only for reminders. Logs contain no questions, answers or emails.
8. **Can it submit applications or track status?** No, by design. It's guidance only and says so. It points to the official page and office.
9. **How good is the Sinhala and Tamil?** The interface and the service data are translated, and the AI answers in the citizen's language with numbers kept as digits. The translations still need review by a native speaker. That's on our next-steps list.
10. **How is it tested?** 238 backend tests (API contract, checklist rules, planner, RAG, agent behaviour with a fake model), frontend unit tests, and CI on every pull request (lint, format, tests, contract check). The answer quality is evaluated separately against live Gemini (the 30-question set).
11. **What would it take to add a service?** One structured JSON file and one source-tagged markdown file. The planner picks up its prerequisites automatically. A specialist can be added from the same data.
12. **What's the biggest limitation?** Coverage (five services), data freshness without a department feed, and no rate limiting on the public API yet.
