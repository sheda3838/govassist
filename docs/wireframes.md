# Wireframes and user flows (GA-007)

Low-fidelity, mobile-first (360 px wide). Desktop uses the same blocks in two columns. Owner: Murad.
Reviewer: Zaid. Every element is mapped to a field in [openapi.yaml](openapi.yaml) so we can check
the contract covers each screen (GA-009).

Services and slugs: [services.md](services.md).

## Routes

| Route | Screen | API |
|---|---|---|
| `/` | Home and search | `GET /api/categories`, `GET /api/services?q=&category=` |
| `/services/[slug]` | Service detail | `GET /api/services/{slug}` |
| `/services/[slug]/checklist` | My checklist | `POST /api/services/{slug}/checklist`, `POST/PATCH /api/applications` |
| `/assistant` (also a panel on detail) | Chat | `POST /api/assistant/ask` (SSE) |

Every route takes the language from a global switcher and sends `?lang=en|si|ta`.

## User flows

**A. "I need a passport" (main demo journey)**
Home → type "passport" → result card → Service detail → answer 2 questions (renewal? age?)
→ My checklist (personalised) → tick documents → saved (anonymous session) → come back later, ticks
are still there.

**B. "I have a question"**
Any screen → Ask button → Chat → answer streams in with sources → tap a source → official page opens
in a new tab. Unsure or out-of-scope → fallback card with the official office contact.

**C. Browse**
Home → category chip (e.g. Identity) → list filtered → Service detail.

**D. Cross-service** (shows why these five)
Passport checklist says "NIC required" → "Don't have one? See how to get an NIC" link → NIC detail.

---

## 1. Home and search

```
┌────────────────────────────────────┐
│ ☰ GovAssist            [EN|සි|த] ▾ │  header: logo, language switcher
├────────────────────────────────────┤
│ What do you need to do?            │
│ ┌────────────────────────────┐ 🔍  │  q  → GET /api/services?q=
│ │ e.g. renew my passport     │     │
│ └────────────────────────────┘     │
│ [Identity] [Civil registration]    │  GET /api/categories → name, service_count
│ [Vehicles] [Police]                │  tap → ?category=slug
├────────────────────────────────────┤
│ 5 services                         │  total
│ ┌────────────────────────────────┐ │
│ │ Apply for a passport           │ │  name
│ │ Dept. of Immigration & Emig.   │ │  agency
│ │ Get a new Sri Lankan passport… │ │  summary
│ └────────────────────────────────┘ │  tap → /services/passport
│ ┌────────────────────────────────┐ │
│ │ Get a National Identity Card   │ │
│ │ …                              │ │
│ └────────────────────────────────┘ │
├────────────────────────────────────┤
│        [ 💬 Ask a question ]        │  sticky; opens chat
└────────────────────────────────────┘
```

States: loading = 3 grey skeleton cards · no results = "No services match 'xyz'. Try another word
or ask the assistant." + Ask button · error = `error.message` + Retry.
Translation missing (`lang` in response ≠ requested) = small note "Shown in English".

## 2. Service detail

```
┌────────────────────────────────────┐
│ ← Back                [EN|සි|த] ▾  │
├────────────────────────────────────┤
│ Apply for a passport               │  name
│ Department of Immigration & Emig.  │  agency
│ Get a new Sri Lankan passport or…  │  summary
│ Source: immigration.gov.lk ↗       │  source_url
│ Checked 1 Dec 2026                 │  last_verified
├────────────────────────────────────┤
│ ┌ Get your personal checklist ───┐ │  questions[]
│ │ Renewing an existing passport? │ │   type=boolean → Yes / No
│ │      ( Yes )  ( No )           │ │
│ │ Applicant's age                │ │   type=choice → options[].label
│ │  ( Under 16 ) ( 16 or over )   │ │
│ │      [ Show my checklist → ]   │ │  → /services/passport/checklist
│ └────────────────────────────────┘ │
├────────────────────────────────────┤
│ ▸ Fees                             │  fees[]: label, amount, currency
│    Normal service      Rs 10,000   │
│    One-day service     Rs 20,000   │
│ ▸ Documents (all cases)            │  documents[]: name, description,
│    • NIC  (required)               │               required
│    • Previous passport (optional)  │
│ ▸ Steps                            │  steps[]: order, title, detail
│    1 Photo from approved studio    │
│    2 Fill in the form              │
│ ▸ Forms                            │  forms[]: name, url ↗
│    Form K-35A  [Download ↗] [Help] │  Help → GET …/forms/{form_id} (GA-028)
│ ▸ Where to go                      │  offices[]: name, address,
│    Head Office, Battaramulla       │            hours, phone (tap to call),
│    Mon–Fri 08:30–16:00  📞         │            map_url
├────────────────────────────────────┤
│   [ 💬 Ask about passports ]        │  chat with service_slug=passport
└────────────────────────────────────┘
```

Sections are collapsible on mobile, open on desktop. 404 = "We don't cover this service yet" + link
home.

## 3. My checklist

```
┌────────────────────────────────────┐
│ ← Passport             [EN|සි|த] ▾ │
├────────────────────────────────────┤
│ Your checklist                     │
│ Renewing · 16 or over   [Change]   │  answers echoed; Change → back to questions
│ ███████░░░░░  3 of 6 done          │  completed_documents + completed_steps
├────────────────────────────────────┤
│ Documents to bring                 │  documents[]
│ ☑ National Identity Card           │  tick → PATCH completed_documents
│   Original and a photocopy.        │  description
│   Don't have one? Get an NIC →     │  cross-service link (flow D)
│ ☐ Previous passport                │
│   Bring it because you are renew…  │
├────────────────────────────────────┤
│ Steps                              │  steps[]
│ ☑ 1 Photo from approved studio     │  tick → PATCH completed_steps
│ ☐ 2 Visit the office               │
├────────────────────────────────────┤
│ ⓘ Renewals can use the one-day…    │  notes[]
│ Source: immigration.gov.lk ↗       │  source_url
├────────────────────────────────────┤
│ Saved on this device  ✓            │  POST /api/sessions (first visit) +
│ [ Print / save as PDF ]            │  POST /api/applications (first tick)
└────────────────────────────────────┘
```

Saving: first tick creates a session (token in localStorage) and an application, later ticks send
PATCH. If saving fails, ticks stay local and a banner says "Not saved. Retry".

## 4. Chat assistant

```
┌────────────────────────────────────┐
│ ← Ask GovAssist        [EN|සි|த] ▾ │
│ About: Passport  ✕                 │  service_slug (optional; ✕ clears)
├────────────────────────────────────┤
│        ┌──────────────────────────┐│
│        │ What do I need to renew  ││  user turn
│        │ my passport?             ││
│        └──────────────────────────┘│
│┌──────────────────────────────┐    │
││ To renew your passport, bring│    │  event: token (streams in)
││ your NIC, previous passport… │    │
││ Sources                      │    │  event: citations
││ [1] Passport renewal – requ…↗│    │   title, url, snippet (on tap)
│└──────────────────────────────┘    │
│ [How much is the one-day service?] │  suggested_questions[] (chips)
├────────────────────────────────────┤
│ ┌──────────────────────────┐ [➤]  │  question (max 1000 chars)
│ │ Type your question…      │      │  history = last 10 turns
│ └──────────────────────────┘      │
│ Answers come from official sites.  │
│ Always check before you apply.     │
└────────────────────────────────────┘
```

Empty state: 3 starter questions, one per popular service.

Fallback (`fallback: true`), shown as a different card, never as a confident answer:

```
┌──────────────────────────────────┐
│ ⚠ I'm not sure about this one.    │
│ Please contact the official office│
│ Dept. of Immigration & Emigration │
│ 📞 1962   immigration.gov.lk ↗     │
└──────────────────────────────────┘
```

Errors: 429 = "Too many questions. Try again in N seconds" (`Retry-After`) · 503 = "The assistant
is unavailable right now" + Retry · `event: error` mid-stream = keep partial text, show Retry.

---

## Shared rules (feed GA-008 design system)

- Mobile first; minimum 44 px tap targets; body text 16 px; works at 200% zoom.
- Sinhala and Tamil text runs ~30% longer than English: no fixed-width buttons, labels wrap.
- Fonts with Sinhala and Tamil coverage (for example Noto Sans Sinhala / Noto Sans Tamil).
- Every page that shows service facts shows its official source and "checked" date.
- One error component that shows `error.message`, one loading skeleton, one empty-state component.
- Components: Header with LanguageSwitcher, SearchBar, CategoryChips, ServiceCard,
  CollapsibleSection, FeeTable, ChecklistItem, ProgressBar, OfficeCard, SourceLink,
  ChatBubble, CitationList, FallbackCard, SuggestedQuestionChips, ErrorState, EmptyState.

## Contract review notes (GA-009)

The contract covers all four screens. Suggested **optional, non-breaking** additions:

1. `Service.processing_time` (string, e.g. "10–12 weeks"): citizens ask this first; detail screen.
2. `Service.apply_online_url` (uri): passport, birth-certificate copy and police clearance have
   official e-services; detail screen shows an "Apply online ↗" button.
3. `Service.related` (array of slugs): powers the cross-service links (flow D) without hard-coding.
4. Office `phone` for fallback answers: `AssistantAnswer` could carry an optional `contact`
   (`Office`) so the fallback card does not need a second request.
