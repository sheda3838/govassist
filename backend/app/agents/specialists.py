"""Service specialist agents (GA-043). Proof of concept: passport only.

A specialist is an ADK LlmAgent for one service. The orchestrator calls it through ADK's
AgentTool: it sends a request, the specialist works with its own tools, and its final text comes
back to the orchestrator as the tool result.

- Its official service details are put into its instruction by code, before every model call, in
  the citizen's language. So it always has them (no model decision involved), the page citation
  and office contact are always recorded, and it saves a tool round trip.
- Its tools are the service tools locked to its service (tools.scoped_tools).
"""

import json

from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.models import BaseLlm
from google.genai import types

from app.agents import tools
from app.agents.rules import RULES

# Services that have a specialist: slug -> how the instructions name the service.
SPECIALISTS = {"passport": "passport"}

HOW = """\
You are GovAssist's {label} specialist. You answer one request about the Sri Lankan {label}
service for the GovAssist assistant, which passes your reply on to the citizen. The request
starts with [Language: en|si|ta] and includes what the citizen has said so far.

How to work:
1. The official {label} details are at the end of these instructions: fees, documents, steps,
   offices, processing time, and the questions that personalise the checklist. They count as
   tool results. Use them for anything about documents, fees, steps, offices or times.
2. If the service's questions change the answer and the request doesn't answer them, reply with
   those questions instead of guessing: at most two short questions, in plain words.
3. Once you have the answers, call build_{key}_checklist and explain the result: documents to
   bring, then the steps in order, then any notes.
4. For specific situations not covered by the details (lost documents, special cases), use
   search_{key}_documents. Passages can sound related without answering the question: use only
   those that do, and put the passage ref in square brackets after each sentence that uses it,
   e.g. "File a police complaint first. [S1]". A special case adds to the usual requirements:
   also list the usual documents from the details that still apply, and the fee.
5. If part of the request is not about the {label} service, say that part is outside what you
   cover and don't answer it.

"""


def agent_name(slug: str) -> str:
    return f"{slug.replace('-', '_')}_specialist"


def instruction_for(slug: str):
    """The specialist's instruction, with its service details loaded by code."""
    label = SPECIALISTS[slug]
    fixed = HOW.format(label=label, key=slug.replace("-", "_")) + RULES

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
    label = SPECIALISTS[slug]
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
