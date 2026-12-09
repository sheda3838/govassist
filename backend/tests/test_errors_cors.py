"""An unexpected error must still carry CORS headers, or the browser hides our message."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from app.api import errors


def test_unexpected_error_keeps_cors_headers():
    app = FastAPI()
    app.add_middleware(errors.CatchErrors)
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"])
    errors.register(app)

    @app.get("/boom")
    async def boom():
        raise RuntimeError("database timed out")

    r = TestClient(app, raise_server_exceptions=False).get(
        "/boom", headers={"Origin": "http://localhost:3000"}
    )
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "internal_error"
    assert "database" not in r.text  # no internals leak
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"
