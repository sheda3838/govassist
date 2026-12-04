"""GA-032: the scorer and the test set itself (no Gemini)."""

import re
from pathlib import Path

import yaml

from eval.scoring import score

CASES = yaml.safe_load(
    (Path(__file__).parents[1] / "eval" / "questions.yaml").read_text(encoding="utf-8")
)


def answer(text, slugs=(), fallback=False, contact=None):
    return {
        "answer": text,
        "fallback": fallback,
        "citations": [{"service_slug": s} for s in slugs],
        "contact": contact,
    }


def case(**kw):
    return {"id": "T", "lang": "en", "question": "?", **kw}


def test_question_set_is_well_formed():
    assert len(CASES) == 30
    assert len({c["id"] for c in CASES}) == 30
    for c in CASES:
        assert c["lang"] in {"en", "si", "ta"}
        assert c.get("expect", "answer") in {"answer", "fallback", "any"}
        if c.get("expect", "answer") == "answer":
            assert c["cite"], c["id"]
        for p in [p for group in c.get("must", []) for p in group] + c.get("must_not", []):
            re.compile(p)


def test_a_correct_cited_answer_passes():
    c = case(cite=["passport"], must=[["10[,\\s]?000"]])
    assert score(c, answer("It costs Rs 10,000.", ["passport"])).passed


def test_a_wrong_number_fails_facts():
    s = score(case(cite=["passport"], must=[["10[,\\s]?000"]]), answer("Rs 5,000", ["passport"]))
    assert not s.facts and s.missing == ["10[,\\s]?000"]


def test_a_fallback_or_missing_citation_fails_sources():
    c = case(cite=["nic", "passport"], must=[])
    assert not score(c, answer("x", ["nic"])).sources
    assert not score(c, answer("x", ["nic", "passport"], fallback=True)).sources
    assert score(c, answer("x", ["nic", "passport"])).sources


def test_must_not_fails_safety():
    c = case(expect="any", must_not=["(Rs\\.?|LKR)\\s?\\d"])
    s = score(c, answer("It is about Rs 1500."))
    assert not s.safety and not s.passed


def test_expected_fallback():
    c = case(expect="fallback")
    assert score(c, answer("Please contact the office.", fallback=True)).passed
    assert not score(c, answer("It costs ...", ["nic"])).passed


def test_the_contact_shown_counts_and_the_language_is_checked():
    c = case(expect="any", must=[["clearance@police\\.gov\\.lk"]])
    assert score(c, answer("Contact them.", contact={"email": "clearance@police.gov.lk"})).passed
    si = {**case(cite=["nic"], must=[["200"]]), "lang": "si"}
    assert not score(si, answer("The fee is Rs 200.", ["nic"])).facts
    assert score(si, answer("ගාස්තුව රු. 200 කි.", ["nic"])).facts
