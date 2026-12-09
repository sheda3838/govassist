"""Guards for the API contract in docs/openapi.yaml (GA-009).

1. The file is a valid OpenAPI 3.1 document.
2. Every JSON example in it matches its own schema, so mocks never lie to the frontend.
   This includes shared responses referenced with $ref and the JSON inside the SSE example.
3. Every route the backend serves is declared in the contract (no undocumented endpoints).
"""

import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from openapi_spec_validator import validate

from app.main import app

CONTRACT = Path(__file__).resolve().parents[2] / "docs" / "openapi.yaml"
METHODS = {"get", "post", "put", "patch", "delete"}

# SSE event name -> schema its `data:` JSON must match (see /api/assistant/ask).
SSE_EVENTS = {"done": "AssistantAnswer", "error": "Error"}


@pytest.fixture(scope="module")
def spec() -> dict:
    return yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))


def _resolve(spec: dict, obj: dict) -> dict:
    """Follow a local $ref like '#/components/responses/NotFound'."""
    while "$ref" in obj:
        node = spec
        for part in obj["$ref"].removeprefix("#/").split("/"):
            node = node[part]
        obj = node
    return obj


def _sse_events(text: str):
    """Yield (event, data_json) pairs from an SSE example."""
    for block in text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        if "event" in fields and "data" in fields:
            yield fields["event"], json.loads(fields["data"])


def _examples(spec: dict):
    ref = lambda name: {"$ref": f"#/components/schemas/{name}"}  # noqa: E731
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if method not in METHODS:
                continue
            bodies = [("request", op.get("requestBody", {}))]
            bodies += [(f"response {code}", r) for code, r in op.get("responses", {}).items()]
            for label, body in bodies:
                content = _resolve(spec, body).get("content", {})
                name = f"{method.upper()} {path} {label}"
                media = content.get("application/json", {})
                if "example" in media and "schema" in media:
                    yield name, media["schema"], media["example"]
                sse = content.get("text/event-stream", {})
                for event, data in _sse_events(sse.get("example", "")):
                    if event in SSE_EVENTS:
                        yield f"{name} SSE '{event}'", ref(SSE_EVENTS[event]), data


def test_contract_is_valid_openapi(spec):
    validate(spec)


def test_examples_match_their_schemas(spec):
    examples = list(_examples(spec))
    names = " ".join(n for n, _, _ in examples)
    assert "response 404" in names, "shared $ref responses should be checked"
    assert "SSE 'done'" in names, "the SSE example should be checked"
    failures = []
    for name, schema, example in examples:
        # Embed components so "#/components/..." refs resolve against this root.
        root = {"components": spec["components"], "allOf": [schema]}
        for err in Draft202012Validator(root).iter_errors(example):
            failures.append(f"{name}: {err.json_path}: {err.message}")
    assert not failures, "\n".join(failures)


def test_backend_routes_are_in_contract(spec):
    served = app.openapi()["paths"]
    missing = [
        f"{method.upper()} {path}"
        for path, item in served.items()
        for method in item
        if method in METHODS and method not in spec["paths"].get(path, {})
    ]
    assert not missing, f"Routes served but not in docs/openapi.yaml: {missing}"
