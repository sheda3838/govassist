from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db, logs
from app.api import applications, assistant, catalogue, errors, health
from app.config import settings

logs.setup()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    db.connect()  # lazy: does not contact the server until the first query
    yield
    await db.close()


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

# Added first, so it sits inside CORS: error responses keep their CORS headers.
app.add_middleware(errors.CatchErrors)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

errors.register(app)
app.include_router(health.router, prefix="/api")
app.include_router(catalogue.router, prefix="/api")
app.include_router(applications.router, prefix="/api")
app.include_router(applications.automation, prefix="/api")
app.include_router(assistant.router, prefix="/api")
