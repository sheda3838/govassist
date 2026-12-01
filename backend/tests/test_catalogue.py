"""Catalogue API tests (GA-014). Every response is also checked against docs/openapi.yaml."""

import json
import shutil
import time

import pytest
import yaml  # noqa: I001  (kept after local imports for readability)
from jsonschema import Draft202012Validator

from app.load_services import DataError, read
from tests.conftest import FIXTURES
from tests.test_openapi_contract import CONTRACT

SPEC = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))


def assert_matches_contract(response, path: str, method: str = "get") -> dict:
    """Validate the body against the contract's schema for this path and status code."""
    op = SPEC["paths"][path][method]
    resp = op["responses"][str(response.status_code)]
    while "$ref" in resp:
        resp = SPEC["components"]["responses"][resp["$ref"].rsplit("/", 1)[1]]
    schema = resp["content"]["application/json"]["schema"]
    body = response.json()
    errors = list(
        Draft202012Validator({"components": SPEC["components"], "allOf": [schema]}).iter_errors(
            body
        )
    )
    assert not errors, [f"{e.json_path}: {e.message}" for e in errors]
    return body


# ---------- /api/services ----------


async def test_list_all_services(api):
    r = await api.get("/api/services")
    body = assert_matches_contract(r, "/api/services")
    assert body["total"] == 2
    assert [s["slug"] for s in body["items"]] == ["nic", "passport"]


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("passport", ["passport"]),
        ("How do I renew my passport?", ["passport"]),  # stop words ignored
        ("PASSPORT", ["passport"]),  # case-insensitive
        ("id card", ["nic"]),  # matches keywords
        ("immigration", ["passport"]),  # matches agency
        ("passport nic", []),  # every word must match the same service
        ("the", []),  # only stop words: nothing, not everything
        ("a.*", []),  # regex characters are escaped
    ],
)
async def test_search(api, q, expected):
    r = await api.get("/api/services", params={"q": q})
    body = assert_matches_contract(r, "/api/services")
    assert [s["slug"] for s in body["items"]] == expected
    assert body["total"] == len(expected)


async def test_filter_by_category_and_paginate(api):
    r = await api.get("/api/services", params={"category": "identity", "limit": 1, "offset": 1})
    body = assert_matches_contract(r, "/api/services")
    assert body["total"] == 2 and len(body["items"]) == 1 and body["offset"] == 1


async def test_search_is_fast(api):
    start = time.perf_counter()
    await api.get("/api/services", params={"q": "passport"})
    elapsed_ms = (time.perf_counter() - start) * 1000
    # GA-014 target is 300 ms. Remote Atlas adds network latency, so allow headroom here.
    assert elapsed_ms < 1500, f"search took {elapsed_ms:.0f} ms"


@pytest.mark.parametrize(
    "params",
    [{"lang": "fr"}, {"limit": 0}, {"limit": 101}, {"category": "Not A Slug"}, {"offset": -1}],
)
async def test_invalid_query_gives_validation_error(api, params):
    r = await api.get("/api/services", params=params)
    assert r.status_code == 422
    body = assert_matches_contract(r, "/api/services")
    assert body["error"]["code"] == "validation_error"


# ---------- /api/services/{slug} ----------


async def test_service_detail(api):
    r = await api.get("/api/services/passport")
    body = assert_matches_contract(r, "/api/services/{slug}")
    assert body["lang"] == "en"
    assert [s["id"] for s in body["steps"]] == ["photo", "fill-form", "visit-office"]
    assert [s["order"] for s in body["steps"]] == [1, 2, 3]
    assert body["fees"][0] == {"label": "Normal service", "amount": 10000, "currency": "LKR"}
    assert body["related"] == ["nic"]


async def test_service_detail_in_sinhala_with_label_fallback(api):
    r = await api.get("/api/services/passport", params={"lang": "si"})
    body = assert_matches_contract(r, "/api/services/{slug}")
    assert body["lang"] == "si" and body["name"] == "SI-NAME passport"
    labels = {f["amount"]: f["label"] for f in body["fees"]}
    assert labels == {10000: "SI-normal", 20000: "One-day service"}  # missing label -> English


async def test_missing_translation_falls_back_to_english(api):
    r = await api.get("/api/services/nic", params={"lang": "ta"})
    body = assert_matches_contract(r, "/api/services/{slug}")
    assert body["lang"] == "en"  # tells the frontend to show "Shown in English"
    assert "processing_time" not in body  # optional fields are omitted, never null


async def test_unknown_service_is_404(api):
    r = await api.get("/api/services/visa")
    body = assert_matches_contract(r, "/api/services/{slug}")
    assert body["error"]["code"] == "not_found"


# ---------- /api/categories ----------


async def test_categories_with_counts(api):
    r = await api.get("/api/categories")
    body = assert_matches_contract(r, "/api/categories")
    assert body["items"] == [
        {"slug": "identity", "name": "Identity and travel", "service_count": 2},
        {"slug": "police", "name": "Police", "service_count": 0},
    ]


# ---------- loader (used by GA-011) ----------


def test_loader_rejects_bad_data(tmp_path):
    shutil.copytree(FIXTURES, tmp_path, dirs_exist_ok=True)
    bad = json.loads((tmp_path / "services" / "nic.json").read_text(encoding="utf-8"))
    bad["category"] = "vehicles"  # unknown category
    bad["related"] = ["visa"]  # unknown service
    bad["content"]["en"]["steps"] = [{"title": "no id"}]  # steps need stable ids
    (tmp_path / "services" / "nic.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(DataError) as exc:
        read(tmp_path)
    message = str(exc.value)
    assert "unknown category" in message and "visa" in message and "id" in message
