"""Helper: check an API response against docs/openapi.yaml."""

import yaml
from jsonschema import Draft202012Validator

from tests.test_openapi_contract import CONTRACT

SPEC = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))


def assert_matches_contract(response, path: str, method: str = "get") -> dict | None:
    """Assert the status code is declared for this operation and the body matches its schema."""
    op = SPEC["paths"][path][method]
    code = str(response.status_code)
    assert code in op["responses"], f"{method.upper()} {path} does not declare {code}"
    resp = op["responses"][code]
    while "$ref" in resp:
        resp = SPEC["components"]["responses"][resp["$ref"].rsplit("/", 1)[1]]
    if "content" not in resp:  # e.g. 204 No Content
        assert not response.content, "expected an empty body"
        return None
    schema = resp["content"]["application/json"]["schema"]
    body = response.json()
    validator = Draft202012Validator({"components": SPEC["components"], "allOf": [schema]})
    errors = [f"{e.json_path}: {e.message}" for e in validator.iter_errors(body)]
    assert not errors, errors
    return body
