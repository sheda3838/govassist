"""Guards for the real service data in data/structured (GA-011).

Runs in CI on every PR: the data must load cleanly and give the right checklist for real
situations. Facts come from data/raw/<service>.md, where every fact has an official source.
"""

import pytest

from app import checklist
from app.load_services import DEFAULT_DIR, read

CATEGORIES, SERVICES = read(DEFAULT_DIR)  # raises if any file is invalid
BY_SLUG = {s["_id"]: s for s in SERVICES}


def test_data_loads_and_every_service_has_an_official_source():
    assert "passport" in BY_SLUG
    for s in SERVICES:
        assert s["source_url"].startswith("https://"), s["_id"]
        assert s["last_verified"] >= "2026-12-01", s["_id"]


def plan(answers: dict) -> tuple[dict[str, bool], list[str], list[str]]:
    result = checklist.build(BY_SLUG["passport"], answers, "en")
    return (
        {d.id: d.required for d in result.documents},
        [s.id for s in result.steps],
        result.notes,
    )


def test_passport_adult_renewal():
    docs, steps, notes = plan({"is_renewal": True, "age_group": "adult"})
    assert docs == {
        "studio-ack": True,
        "birth-cert": True,
        "nic": True,
        "old-passport": True,
        "marriage-cert": False,  # only if the name changed
    }
    assert steps == ["photo", "fill-form", "pay", "visit-office", "collect"]
    assert any("head office" in n for n in notes) and any(
        "Check the current fee" in n for n in notes
    )


def test_passport_child_first_time_parents_without_passports():
    docs, steps, notes = plan(
        {"is_renewal": False, "age_group": "under16", "parents_have_passports": False}
    )
    assert docs == {
        "studio-ack": True,
        "birth-cert": True,
        "parent-passport": True,
        "parent-nic": True,
        "consent-letter": True,
    }  # no own NIC, no marriage certificate, no old passport
    assert "parent-consent" in steps
    assert any("can't use the online" in n for n in notes)


def test_passport_child_parents_with_passports_needs_no_parent_nic():
    docs, _, _ = plan({"age_group": "under16", "parents_have_passports": True})
    assert "parent-nic" not in docs and docs["parent-passport"] is True


def test_passport_before_any_answers_shows_what_may_be_needed():
    docs, steps, notes = plan({})
    assert docs["old-passport"] is False and docs["consent-letter"] is False
    assert len(steps) == 6 and notes == []


@pytest.mark.parametrize("fee_id", ["adult-urgent", "minor-10y-urgent"])
def test_urgent_fee_uses_the_newer_official_page(fee_id):
    """Sources conflict (PDF from 2024: Rs 15,000; fees page updated 30 Nov 2026: Rs 20,000).
    We use the newer fees page and always tell citizens to confirm (note 'confirm-fee')."""
    fees = {f["id"]: f["amount"] for f in BY_SLUG["passport"]["fees"]}
    assert fees[fee_id] == 20000
