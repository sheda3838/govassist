"""One error shape for every endpoint: {"error": {"code", "message", "details?"}} (see contract)."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

log = logging.getLogger(__name__)

_STATUS_CODES = {
    401: "unauthorized",
    404: "not_found",
    422: "validation_error",
    429: "rate_limited",
    503: "upstream_unavailable",
}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: list | None = None):
        self.status, self.code, self.message, self.details = status, code, message, details


def _body(code: str, message: str, details: list | None = None) -> dict:
    error = {"code": code, "message": message}
    if details:
        error["details"] = details
    return {"error": error}


def not_found(what: str) -> ApiError:
    return ApiError(404, "not_found", f"{what} was not found.")


def register(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(_body(exc.code, exc.message, exc.details), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"field": str(e["loc"][-1]), "message": e["msg"]} for e in exc.errors() if e.get("loc")
        ]
        return JSONResponse(
            _body("validation_error", "Request is invalid.", details), status_code=422
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_CODES.get(exc.status_code, "internal_error")
        return JSONResponse(_body(code, str(exc.detail)), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, __: Exception) -> JSONResponse:
        # Never leak internals (stack traces, connection strings) to the client.
        return JSONResponse(
            _body("internal_error", "Something went wrong. Please try again."), status_code=500
        )


class CatchErrors:
    """Turns an unexpected error into our 500 JSON inside the CORS layer.

    FastAPI's handler for Exception runs in the outermost middleware, outside CORS, so the
    browser got a 500 without CORS headers and reported a CORS error instead of our message
    (seen in testing when Atlas timed out). Add this before CORSMiddleware so it sits inside it.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def tracked(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, receive, tracked)
        except Exception as exc:
            if started:  # part of the response is already sent: nothing clean we can add
                raise
            log.error("unexpected error: %s", type(exc).__name__)  # no request data in logs
            response = JSONResponse(
                _body("internal_error", "Something went wrong. Please try again."),
                status_code=500,
            )
            await response(scope, receive, send)
