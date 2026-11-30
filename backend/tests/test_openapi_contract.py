"""Guards for the API contract in docs/openapi.yaml (GA-009).

1. The file is a valid OpenAPI 3.1 document.
2. Every JSON example in it matches its own schema, so mocks never lie to the frontend.
3. Every route the backend serves is declared in the contract (no undocumented endpoints).
"""

from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from openapi_spec_validator import validate

from app.main import app

CONTRACT = Path(__file__).resolve().parents[2] / "docs" / "openapi.yaml"
METHODS = {"get", "post", "put", "patch", "delete"}


@pytest.fixture(scope="module")
def spec() -> dict:
    return yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))


def _json_examples(spec: dict):
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if method not in METHODS:
                continue
            bodies = [("request", op.get("requestBody", {}))]
            bodies += [(f"response {code}", r) for code, r in op.get("responses", {}).items()]
            for label, body in bodies:
                media = body.get("content", {}).get("application/json", {})
                if "example" in media and "schema" in media:
                    yield f"{method.upper()} {path} {label}", media["schema"], media["example"]


def test_contract_is_valid_openapi(spec):
    validate(spec)


def test_examples_match_their_schemas(spec):
    examples = list(_json_examples(spec))
    assert examples, "contract should contain JSON examples"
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
