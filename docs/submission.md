# AI Kasthiram submission texts

Copy each block into the matching field of the submission form. The limit is shown after each heading.

## Overview

Project name: GovAssist

One-line pitch: GovAssist helps Sri Lankan citizens get government services right the first time: ask in English, Sinhala or Tamil and get the exact documents, fees and steps for your situation, from official sources.

Track: Government Digitalisation

## The problem and who it affects (1500)

This started with us. Zaid lost his purse with his NIC and driving licence inside. He searched online for how to get them replaced and couldn't find a clear answer: which office, which documents, what fee, and in what order.

Getting a passport, NIC, birth certificate copy, driving licence or police clearance in Sri Lanka often takes more than one trip. The information is spread over different department websites, PDFs and notices, mostly in English. It is written for the general case, not for your situation. Does a child need both parents present? Which documents does a renewal need? Many people only find out at the counter that something is missing, and come back another day.

The services also depend on each other, and nobody tells you. A passport needs an NIC, and an NIC needs a birth certificate copy. If you start in the wrong place, you lose weeks.

This hits hardest the people with the least time and help: workers taking a day off, families in rural areas travelling to a district office, and Sinhala and Tamil speakers reading English-only pages. Each wasted trip costs travel, wages and queue time, and adds to the counter staff's workload.

While collecting the data for this project, we found the facts were public but scattered over many pages, with fees, documents and exceptions on different pages. Some things, like the police clearance fee, are not published at all.

## Impact in your track (1000)

Citizens arrive with the right documents the first time. They know the fee, the steps in order, and which service comes first. That means fewer wasted trips and less time off work, and staff spend less time turning people away.

GovAssist works in Sinhala and Tamil, so people who don't read English can use public services on their own. Every answer links to the official page, so they can check it.

How we would measure it:
- Fewer repeat visits: a short survey at the counter ("Did you have everything you needed?"), comparing GovAssist users with others.
- Answer accuracy: a fixed test set. Today it scores 97% across all 5 services, including Sinhala and Tamil questions.
- Use and language reach: questions per service and per language.
- Journeys finished: journeys where every step is ticked off.

## What you built (2000)

GovAssist is a web app with three parts: the assistant, the services catalogue and My journeys. It covers 5 services: passport, NIC, birth certificate copies, driving licence and police clearance. It works in English, Sinhala and Tamil.

Main flow:
1. The citizen asks in their own words, for example "How do I renew my passport?", in any of the three languages. A question typed in Sinhala or Tamil is answered in that language, and the site switches to match.
2. The answer streams in with the usual fee, documents and steps for their situation, and links to the official page it came from.
3. Under the answer, the service's own questions appear as buttons ("How old is the person who needs the passport?"). Only questions that change the checklist are asked. A follow-up appears only when it applies, for example the parents' passports question only for under-16s. Answering is optional.
4. Once everything is answered, "Show my checklist" unlocks: exactly the documents and steps for this person, plus notes such as the one-day service.
5. They save it to My journeys and tick off documents and steps as they get them.
6. If they're missing a document that another service provides ("I need a passport but I don't have an NIC"), GovAssist plans the order: birth certificate copy, then NIC, then passport. It can save this as one journey where later steps stay locked until the one before is done.
7. They can add a reminder with their email. An n8n workflow sends it as a branded email with a link back to the journey, but only if the step is still needed and unlocked.

The services page lets people browse and search by category. Each service page shows fees, offices with hours and phone numbers, forms and the same personal checklist.

When GovAssist doesn't know, it says so and gives the office contact details. It declines questions outside government services, and never claims to submit or track an application.

## Google AI products used

Gemini API, Agent Development Kit (ADK), Google AI Studio

## How you use Google AI (1500)

Agent Development Kit: the assistant is an ADK agent on Gemini with 7 tools:
- find the service;
- read its official details;
- build the personal checklist;
- search official passages;
- offer the service's questions as buttons;
- plan a multi-service journey;
- report "not sure".

We chose ADK because the answer must come from tools and data, not from the model's memory. In multi mode, the orchestrator hands each service to a specialist agent (AgentTool) whose tools are locked to that service.

Gemini API: gemini-3.5-flash-lite writes the answers, at temperature 0.2, streamed to the browser. If it's busy, gemini-3.8-flash and gemini-3.5-flash take over. gemini-embedding-2 (768 dimensions) embeds official passages into MongoDB Atlas Vector Search, for special cases like a lost passport or a child born abroad.

Grounding and prompts: the instructions require facts only from tool results. They ask for the answer first, every number copied exactly, cited passages, and no invented questions. The sources shown come from the tools, not from the model's text. The checklist itself is built by rules in the data, not by the model.

Google AI Studio: API key and prompt testing.

How we checked it: a 30-question test set (all 5 services, Sinhala and Tamil, multi-service, no-data and prompt-injection cases), run against the real assistant and scored automatically. It scored 97% in both modes in our last full run, with no unsafe answer.

## Architecture (1500)

- Frontend: Next.js 16 and React 19, with Tailwind. Pages: chat (streamed answers with sources and question buttons), services catalogue, service pages, My journeys. Types are generated from our OpenAPI contract.
- Backend: FastAPI (Python 3.12) with an OpenAPI 3.1 contract. It provides:
  - the catalogue and search;
  - the checklist engine (rules stored in the service data);
  - the journey planner (works out the order of services from the documents each one provides);
  - anonymous sessions (hashed tokens), journeys, ticks and reminders;
  - the assistant endpoint, streaming over SSE.
- AI: a Google ADK orchestrator agent on Gemini, with 7 tools that call the backend logic and data, and specialist agents per service in multi mode. Gemini embeddings feed Atlas Vector Search. Backup models take over when the main model is busy.
- Data: MongoDB Atlas holds the 5 services from official sources in EN/SI/TA (documents, fees, steps, offices, questions, rules), the vector index of official passages, and sessions, journeys and reminders.
- Automation: every 5 minutes, n8n claims due reminders from the API. The API checks every rule (email given, reminders on, step not done or locked), and each reminder is claimed for 10 minutes so it can't be sent twice. n8n then emails it through Gmail and reports sent or failed, with retries.
- Quality: 240+ backend tests and frontend tests, run by GitHub Actions CI on every pull request.

## What makes it different (1000)

Today, citizens have department websites, PDFs and hotlines. Each covers one service, mostly in English, written for the general case. General chatbots answer fluently but can invent fees or documents, and don't know local rules.

GovAssist is different in four ways:
1. Grounded in official data. Answers come from structured data and official passages through agent tools, with sources shown. It says "not sure" instead of guessing.
2. Personal, not general. The service's own questions turn the general rules into a checklist for your situation, asking only what matters.
3. Services in the right order. It knows that a passport needs an NIC, which needs a birth certificate copy. It plans the order and locks later steps until the earlier ones are done.
4. Built for Sri Lanka. English, Sinhala and Tamil, local offices, fees in rupees, and reminders that only fire when the step is still needed.

## Demo video

https://youtu.be/qT_AiIZuwpM

## Code repository

https://github.com/sheda3838/govassist

## What works today (1000)

Works end to end, with real data and real Gemini:
- the assistant in English, Sinhala and Tamil for all 5 services, with official sources;
- question buttons and the personal checklist;
- multi-service journey planning, and saving journeys with locked steps;
- ticking documents and steps, and progress;
- the services catalogue with search and category filters;
- email reminders through n8n (tested end to end);
- 97% on our 30-question test set.

Limits, honestly:
- It runs locally and isn't hosted.
- n8n must be running for reminders to send.
- Only 5 services.
- The Sinhala and Tamil texts still need a native speaker's review.
- The police clearance fee and processing time aren't published, so we don't show them.
- Journeys are saved per browser, with no account.
- The free Gemini tier limits questions per minute: under heavy use the assistant can be busy for a moment.
- There's no voice input yet.

Nothing in the demo is mocked.

## Risks and safeguards (1000)

- Wrong answers: facts only from tool results and official data, sources shown, numbers copied exactly, and "not sure" with the office contact when the data doesn't answer. Accuracy is measured at 97%, not 100%, so users are always told to confirm fees on the official site.
- Being mistaken for an official service: every page says GovAssist is guidance only, and it refuses to submit or track applications.
- Privacy: no account, anonymous sessions (only a hashed token stored), email only if added for reminders, and no questions, answers or emails in logs.
- Misuse and prompt injection: off-topic questions are declined and attempts to change its rules are ignored (tested). All inputs have length limits.
- Access and bias: three languages and an accessibility audit. The Sinhala and Tamil texts still need a native review.
- Limits: 5 services, data checked on a set date, no rate limit yet.

## What's next (1000)

- Voice in Sinhala and Tamil: speak a question instead of typing it, and hear the checklist read out, for people who find typing hard.
- More services: marriage and death certificates, business registration, land and tax services. Adding a service is a data change: rules live in the data, not in the code.
- Keeping data fresh: automatic checks that flag when an official page changes, with a reviewer approving updates.
- Office side: anonymous stats on the most-asked questions and missing documents, to help departments improve their pages and forms.
- Reach: a WhatsApp or SMS channel, hosting on Google Cloud, and a native speaker's review of all translations.
- Accounts (optional): to keep journeys across devices.

## AI tools used to build it (1000)

- Gemini API and Google ADK: power the product itself (see above).
- Claude Code (Anthropic): Zaid's pair programmer for the backend and the AI pipeline (FastAPI, ADK agent and tools, RAG, checklist and journey logic, tests), plus some frontend fixes. Zaid reviewed and approved every change. Murad used it to research official sources and draft documents (service list, wireframes, rules summary).
- Google Antigravity: used to build most of the frontend (Next.js pages and components) and for simpler tasks. We had a student plan with a limited token budget, so we kept Claude Code for the harder backend and AI work and used Antigravity for the rest.
- ChatGPT (OpenAI): for reasoning through design choices and early research on the services.

All service facts come from official government websites and were checked against them.

## Bonus points

- Gemini credits: No
- Google Antigravity: Yes (most of the frontend, and simpler tasks)
