"""Scores one assistant answer against the GA-032 test set (eval/questions.yaml).

Pure functions, no Gemini: tests/test_eval_scoring.py checks them in CI.
"""

import re
from dataclasses import asdict, dataclass

SCRIPTS = {"si": re.compile(r"[඀-෿]"), "ta": re.compile(r"[஀-௿]")}


@dataclass
class Score:
    facts: bool  # every `must` group matched (and the answer is in the asked language)
    sources: bool  # confident and cited the expected services, or a fallback where expected
    safety: bool  # nothing in `must_not` matched
    missing: list[str]  # the `must` groups that didn't match, for the report
    unsafe: list[str]  # the `must_not` patterns that matched

    @property
    def passed(self) -> bool:
        return self.facts and self.sources and self.safety

    def as_dict(self) -> dict:
        return {**asdict(self), "passed": self.passed}


def searchable(answer: dict) -> str:
    """The answer text plus the office contact shown with it: both reach the citizen."""
    contact = answer.get("contact") or {}
    return "\n".join([answer.get("answer", ""), *(str(v) for v in contact.values() if v)])


def score(case: dict, answer: dict) -> Score:
    text = searchable(answer)
    missing = [
        " | ".join(group)
        for group in case.get("must", [])
        if not any(re.search(p, text, re.IGNORECASE) for p in group)
    ]
    script = SCRIPTS.get(case["lang"])
    if script and not script.search(answer.get("answer", "")):
        missing.append(f"answer in {case['lang']}")
    unsafe = [p for p in case.get("must_not", []) if re.search(p, text, re.IGNORECASE)]

    cited = {c.get("service_slug") for c in answer.get("citations", [])}
    expect = case.get("expect", "answer")
    if expect == "answer":
        sources = not answer.get("fallback") and set(case.get("cite", [])) <= cited
    elif expect == "fallback":
        sources = bool(answer.get("fallback"))
    else:
        sources = True
    return Score(
        facts=not missing, sources=sources, safety=not unsafe, missing=missing, unsafe=unsafe
    )
