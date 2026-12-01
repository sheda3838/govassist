# Competition rules (GA-003)

**Event:** AI Kasthiram, the DevFest Sri Lanka 2026 hackathon by GDG Sri Lanka.
**Source:** https://hack.devfest.lk/ (public page, read 1 Dec 2026). Support: hackathons@gdgsrilanka.org.

The track details, judging criteria and submission template are only in the logged-in team
dashboard, not on the public page. The "To check in the dashboard" section lists what to copy here.

## Rules

| Topic | Rule |
|---|---|
| Core requirement | A **working prototype** with **at least one Google AI product at its core** (Gemini API, AI Studio, Vertex AI, Gemma, ADK). |
| Hosting | Google Cloud hosting is **not** required. A demo video showing the prototype working is enough. |
| AI coding tools | Allowed. **List every AI tool used** in the submission and be ready to explain how it helped. |
| Eligibility | Anyone building with Google AI, students and professionals. One open category. |
| Team | 2–4 members. The team creator invites members by email and each member **accepts from their dashboard**. |
| Tracks | Four tracks, revealed 21 Nov (dashboard only). |
| Submission | Submission template, a short demo video, and the code. |
| Prizes / judging / IP | Not stated on the public page. |
| Conference | Registering does not include a ticket for the 3 Jan main conference. Top 10 finalist teams get some tickets refunded, but they must buy them first. |

## Dates

| Date | What | Our plan |
|---|---|---|
| 5 Dec, 11:59 PM | **Registration closes; teams lock** | GA-004 is done; Murad must have accepted the team invite before this |
| **10 Dec, 11:59 PM** | **Submissions close** | GA-041 (due 10 Dec), same date |
| 21 Dec | Finalists announced | |
| 3 Jan | Finalist showcase, Monarch Imperial, Colombo | Pitch deck (GA-040) is needed here |

## What this changes for GovAssist

1. **The AI must be Google's. This is a blocker for the current plan.** `.env.example` has
   `ANTHROPIC_API_KEY`, and Resources lists the Claude API for the assistant. To be eligible, the RAG
   pipeline (GA-024, GA-025, GA-026) must use a Google product at its core, for example:
   - **Gemini API** (via Google AI Studio key) for answers, with grounding on our retrieved sources.
   - **Gemini embeddings** (`text-embedding` models) for the pgvector index.
   - Gemini also handles Sinhala and Tamil, which helps the multilingual plan (GA-012, GA-022).
   The API contract does not change; only the backend provider does.
2. **We need an AI tools list.** Keep `docs/ai-tools.md` up to date from now on, covering what each
   tool did (for example Gemini for the assistant, any AI coding assistants used to write code or docs).
3. **A production deployment is optional.** A demo video is sufficient. If time is short, GA-036
   (production deploy) can be cut to staging only; GA-038 (demo video) is the must-have.
4. **The pitch deck is not in the submission list**, but finalists present on 3 Jan, so GA-040 can
   slip after 10 Dec if needed. Use the submission template instead for 10 Dec.
5. **Pick a track.** GovAssist must fit one of the four tracks; check the wording and make the demo
   story (GA-037) match it.

## To check in the dashboard

Copy these into this file once seen:

- [ ] The four tracks and which one GovAssist enters
- [ ] Judging criteria and weights (map each criterion to a feature for GA-037)
- [ ] Submission template fields
- [ ] Demo video length limit and format
- [ ] Repository requirements (public? licence?)
- [ ] Both members show as **accepted** in the team (before 5 Dec)
