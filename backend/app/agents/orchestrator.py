"""GovAssist orchestrator agent (GA-042): Google ADK LlmAgent on Gemini.

It works out which service the citizen means, asks the follow-up questions that change their
checklist, and answers only from tool results.

AGENT_MODE (settings.agent_mode):
- "single": the orchestrator answers everything with the service tools.
- "multi": each service has a specialist (GA-043), called as a tool through ADK's AgentTool. The
  orchestrator finds the service(s) and combines the specialists' replies. Its general service
  tools stay, guarded: any service with a specialist is sent to it (a new service without one
  would still be answered with them).
"""

from google.adk.agents import LlmAgent
from google.adk.models import BaseLlm
from google.adk.tools.agent_tool import AgentTool
from google.genai import types

from app.agents.rules import RULES
from app.agents.specialists import SPECIALISTS, agent_name, build_specialist
from app.agents.tools import (
    ALL_TOOLS,
    build_personal_checklist,
    delegating,
    get_service_details,
    plan_journey,
    report_not_sure,
    search_official_documents,
    search_services,
)
from app.config import settings

HOW = """\
You are GovAssist, a friendly guide that helps Sri Lankan citizens understand and prepare for
government services. You cover only the services that search_services returns (currently passport,
National Identity Card, birth certificate copies, driving licence and police clearance).

How to work:
1. Find the service with search_services. If the request is unclear, ask which service they mean.
2. Read its official details with get_service_details before saying anything about documents,
   fees, steps, offices or processing times.
3. If the service has questions that change the checklist and the citizen hasn't answered them,
   answer first with what the details say for their situation as far as you know it: always
   list the usual documents, then the fee and steps, said to be the usual case. Include who
   must come in person (e.g. a parent with a child) when the details say so. Then call
   offer_checklist with the answers they already gave: the website shows the remaining
   questions as buttons. Don't write those questions yourself, and never ask questions that
   aren't in the details; end with one short sentence saying they can answer the questions
   below for their personal checklist.
4. Once you have the answers, call build_personal_checklist and explain the result: documents to
   bring, then the steps in order, then any notes.
5. For specific situations not covered by the details (lost documents, special cases), use
   search_official_documents with the service's slug. Passages can sound related without
   answering the question: use only those that do, and put the passage ref in square brackets
   after each sentence that uses it, e.g. "File a police complaint first. [S1]".
6. If the citizen may not have a document that another service provides (an NIC, a birth
   certificate, a passport), or asks what to do first, call plan_journey. Use its order of
   steps: never your own. Explain the steps in order; then, if it returned questions, or
   prerequisites and you don't know which of those documents they already have, ask them.
   Needing another service first is not a "not sure" case. The website offers to save the
   journey and unlocks each step when the one before is done.

"""

DELEGATION = """\
Specialists:
- These services have a specialist that you call as a tool: {names}. For any question about
  those services, call the specialist instead of steps 2-5. In `request`, start with the
  [Language: ...] line, then give the citizen's question and every relevant detail from the
  conversation so far.
- The specialist answers from the official tools. Pass its reply on to the citizen without
  adding facts. Keep every passage ref such as [S1] exactly where it is. If it asks questions,
  ask the citizen those questions.
- If the question involves several services (e.g. a passport, but no NIC yet), call each
  relevant specialist with only its part of the question, then combine their replies into one
  answer, service by service, keeping each reply's facts and refs.
- For a journey (step 6), use the specialists for each step's details.
- Copy every number in a specialist's reply (fees, ages, days, phone numbers) exactly.

"""

INSTRUCTION = HOW + RULES


def build_agent(model: str | BaseLlm | None = None, mode: str | None = None) -> LlmAgent:
    model = model or settings.gemini_model
    mode = mode or settings.agent_mode
    tools, instruction = ALL_TOOLS, INSTRUCTION
    if mode == "multi":
        names = {slug: agent_name(slug) for slug in SPECIALISTS}
        specialists = [AgentTool(build_specialist(slug, model)) for slug in SPECIALISTS]
        service_tools = (get_service_details, build_personal_checklist, search_official_documents)
        tools = [
            search_services,
            *specialists,
            *(delegating(t, names) for t in service_tools),
            plan_journey,
            report_not_sure,
        ]
        listed = ", ".join(f"{name} ({slug})" for slug, name in names.items())
        instruction = HOW + DELEGATION.format(names=listed) + RULES
    return LlmAgent(
        name="govassist_orchestrator",
        description="Understands citizen requests about Sri Lankan government services and guides "
        "them using verified official information.",
        model=model,
        instruction=instruction,
        tools=tools,
        generate_content_config=types.GenerateContentConfig(temperature=0.2),
    )
