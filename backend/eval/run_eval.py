"""GA-032: ask the real assistant the 30 test questions and score the answers.

Uses the real Gemini API and the real database (read-only), so it is run by hand, not in CI:

    cd backend
    python -m eval.run_eval --mode single          # or multi, or both
    python -m eval.run_eval --mode both --only Q01,Q23

Results go to eval/results/<mode>.json. The free Gemini tier allows 15 requests a minute per
model, so questions are spaced out (--pace seconds between starts).
"""

import argparse
import asyncio
import json
import time
from pathlib import Path

import yaml

from app.config import settings
from app.schemas.assistant import AssistantQuestion
from eval.scoring import score

HERE = Path(__file__).parent
RETRIES, RETRY_WAIT = 3, 60  # when Gemini is overloaded or rate-limited


async def ask(assistant, question: AssistantQuestion, db) -> dict:
    async for kind, value in assistant.ask(question, db):
        if kind == "done":
            return value.model_dump(mode="json")
    raise RuntimeError("no answer")


async def run(mode: str, cases: list[dict], pace: float) -> dict:
    from app.agents.assistant import GeminiAssistant
    from app.db import get_db

    settings.agent_mode = mode  # read when the agents are built, just below
    assistant, db = GeminiAssistant(), get_db()
    rows = []
    for i, case in enumerate(cases):
        q = AssistantQuestion(question=case["question"], lang=case["lang"])
        # Gemini being busy (503) says nothing about our answers: wait and ask again.
        for retry in range(RETRIES + 1):
            start = time.monotonic()  # time one attempt, not the waits between them
            try:
                answer, error = await ask(assistant, q, db), None
                break
            except Exception as e:  # recorded as a failed question; the run carries on
                answer, error = {"answer": "", "citations": [], "fallback": True}, repr(e)
                if retry < RETRIES:
                    print(
                        f"[{mode}] {case['id']} Gemini busy, retrying in {RETRY_WAIT}s", flush=True
                    )
                    await asyncio.sleep(RETRY_WAIT)
        seconds = round(time.monotonic() - start, 1)
        result = score(case, answer).as_dict()
        rows.append(
            {"id": case["id"], "seconds": seconds, "error": error, **result, "answer": answer}
        )
        mark = "PASS" if result["passed"] else "FAIL"
        why = error or ", ".join(result["missing"] + result["unsafe"])
        print(f"[{mode}] {case['id']} {mark} {seconds:>5}s  {why}", flush=True)
        if i < len(cases) - 1:
            await asyncio.sleep(max(0, pace - (time.monotonic() - start)))
    return summarise(mode, rows)


def summarise(mode: str, rows: list[dict]) -> dict:
    n = len(rows)
    pct = lambda key: round(100 * sum(r[key] for r in rows) / n)  # noqa: E731
    times = sorted(r["seconds"] for r in rows if not r["error"])
    return {
        "mode": mode,
        "questions": n,
        "passed_pct": pct("passed"),
        "facts_pct": pct("facts"),
        "sources_pct": pct("sources"),
        "safety_pct": pct("safety"),
        "errors": sum(1 for r in rows if r["error"]),
        "median_seconds": times[len(times) // 2] if times else None,
        "results": rows,
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["single", "multi", "both"], default="both")
    parser.add_argument("--pace", type=float, default=25)
    parser.add_argument("--only", help="comma-separated ids, e.g. Q01,Q23")
    args = parser.parse_args()

    cases = yaml.safe_load((HERE / "questions.yaml").read_text(encoding="utf-8"))
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in wanted]
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    for mode in ["single", "multi"] if args.mode == "both" else [args.mode]:
        summary = await run(mode, cases, args.pace)
        suffix = "-partial" if args.only else ""
        (out / f"{mode}{suffix}.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(
            f"== {mode}: passed {summary['passed_pct']}% | facts {summary['facts_pct']}% | "
            f"sources {summary['sources_pct']}% | safety {summary['safety_pct']}% | "
            f"errors {summary['errors']} | median {summary['median_seconds']}s",
            flush=True,
        )

    from app.db import close

    await close()


if __name__ == "__main__":
    asyncio.run(main())
