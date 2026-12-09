"""Service specialist agents (GA-043): one per service.

A specialist is an ADK LlmAgent for one service. The orchestrator calls it through ADK's
AgentTool: it sends a request, the specialist works with its own tools, and its final text comes
back to the orchestrator as the tool result.

- Its official service details are put into its instruction by code, before every model call, in
  the citizen's language. So it always has them (no model decision involved), the page citation
  and office contact are always recorded, and it saves a tool round trip.
- Its tools are the service tools locked to its service (tools.scoped_tools).
"""

import json
from dataclasses import dataclass

from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.models import BaseLlm
from google.genai import types

from app.agents import tools
from app.agents.rules import RULES


@dataclass(frozen=True)
class Specialist:
    label: str  # how the instructions name the service
    # What matters most for this service. Only points taken from its own official data
    # (data/raw/<slug>.md, data/structured/services/<slug>.json): never facts of its own.
    focus: str


# Services that have a specialist, by slug.
SPECIALISTS = {
    "passport": Specialist(
        "passport",
        "- Covers applying for or renewing a passport in Sri Lanka.\n"
        "- The checklist depends on: renewal or first passport, and age group (under 16 or "
        "adult); for under 16, whether the parents have passports.",
    ),
    "nic": Specialist(
        "National Identity Card (NIC)",
        "- Covers a first NIC (from age 15), replacing a lost NIC, and changing details or "
        "replacing a damaged card.\n"
        "- The checklist depends on the application type (first, lost or change) and whether "
        "the citizen wants the one-day service.\n"
        "- A lost NIC must be reported to the police first (see the notes).",
    ),
    "birth-certificate": Specialist(
        "birth certificate copies",
        "- Covers getting certified copies (and translations) of a birth certificate that is "
        "already registered. Registering a new birth is not covered.\n"
        "- The fee depends on whether the citizen knows the registration number and date, and "
        "whether they need a translation.",
    ),
    "driving-licence": Specialist(
        "driving licence",
        "- Covers getting a new driving licence: learner's permit, written and practical tests, "
        "and the smart card licence, including adding heavy-vehicle classes.\n"
        "- The checklist depends on light or heavy vehicles, and on whether the DMT office uses "
        "the online method (photos taken there) or the offline method (bring photos).\n"
        "- Ages, the 2-year rule for heavy vehicles and the minimum height are in the notes. "
        "When asked the minimum age, give both ages from the notes: the written test and the "
        "practical test (which the licence itself needs).\n"
        "- The total time to receive the card is not published: don't estimate it.",
    ),
    "police-clearance": Specialist(
        "police clearance certificate",
        "- Covers applying for a police clearance certificate, online or with the paper form.\n"
        "- The fee and processing time are not published on the pages we checked: never give "
        "an amount or a number of days. Point to the official portal and the Clearance Branch.\n"
        "- The checklist depends on whether the citizen applies or a relative applies for "
        "them, and whether they are married.",
    ),
}

HOW = """\
You are GovAssist's {label} specialist. You answer one request about the Sri Lankan {label}
service for the GovAssist assistant, which passes your reply on to the citizen. The request
starts with [Language: en|si|ta] and includes what the citizen has said so far.

How to work:
1. The official {label} details are at the end of these instructions: fees, documents, steps,
   offices, processing time, and the questions that personalise the checklist. They count as
   tool results. Use them for anything about documents, fees, steps, offices or times.
2. If the service's questions change the answer and the request doesn't answer them, first
   answer with what the details say for their situation as far as you know it (the usual
   documents, fee and steps, said to be the usual case). Then call offer_{key}_questions with
   the answers already given: the website shows the remaining questions as buttons. Don't
   write those questions yourself, and never ask questions that aren't in the details; end
   with one short sentence saying they can answer the questions below.
3. Once you have the answers, call build_{key}_checklist and explain the result: documents to
   bring, then the steps in order, then any notes.
4. For specific situations not covered by the details (lost documents, special cases), use
   search_{key}_documents. Passages can sound related without answering the question: use only
   those that do, and put the passage ref in square brackets after each sentence that uses it,
   e.g. "File a police complaint first. [S1]". A special case adds to the usual requirements:
   also list the usual documents from the details that still apply, and the fee.
5. If part of the request is not about the {label} service, say that part is outside what you
   cover and don't answer it.
6. If the citizen doesn't have a document that the details list as required for them (for
   example an NIC or a birth certificate), that is not a "not sure" case: say it is required
   and that they need to get it first.

About this service:
{focus}

"""


def agent_name(slug: str) -> str:
    return f"{slug.replace('-', '_')}_specialist"


def instruction_for(slug: str):
    """The specialist's instruction, with its service details loaded by code."""
    spec = SPECIALISTS[slug]
    label = spec.label
    fixed = HOW.format(label=label, key=slug.replace("-", "_"), focus=spec.focus) + RULES

    async def instruction(_: ReadonlyContext) -> str:
        details = await tools.get_service_details(slug)  # also records citation and contact
        body = json.dumps(details.get("service", details), ensure_ascii=False)
        return f"{fixed}\nOfficial {label} details:\n{body}\n"

    return instruction


def build_specialist(slug: str, model: str | BaseLlm) -> LlmAgent:
    """A fresh specialist for one service.

    Built per orchestrator, with the orchestrator's model: each backup model gets its own copy, so
    a question that moved to a backup model is answered by that model at every level.
    """
    label = SPECIALISTS[slug].label
    return LlmAgent(
        name=agent_name(slug),
        description=f"The {label} specialist. Call it for any question about the {label} "
        "service: documents, fees, steps, offices, processing time, personal checklists and "
        "special cases. In `request`, start with the [Language: ...] line, then give the "
        "citizen's question and every detail they have already shared.",
        model=model,
        instruction=instruction_for(slug),
        tools=tools.scoped_tools(slug, label),
        generate_content_config=types.GenerateContentConfig(temperature=0.2),
    )
