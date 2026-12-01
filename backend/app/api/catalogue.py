"""Catalogue (GA-014) and checklist (GA-015) endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from pymongo.asynchronous.database import AsyncDatabase

from app import catalogue, checklist
from app.api.errors import ApiError, not_found
from app.db import database
from app.schemas.catalogue import (
    SLUG,
    CategoryList,
    Checklist,
    ChecklistRequest,
    Lang,
    Service,
    ServiceList,
)

router = APIRouter(tags=["catalogue"])

Db = Annotated[AsyncDatabase, Depends(database)]
LangQ = Annotated[Lang, Query(description="Content language")]
SlugPath = Annotated[str, Path(pattern=SLUG, max_length=64)]


@router.get("/categories", response_model=CategoryList, response_model_exclude_none=True)
async def list_categories(db: Db, lang: LangQ = "en") -> CategoryList:
    return CategoryList(items=await catalogue.list_categories(db, lang))


@router.get("/services", response_model=ServiceList, response_model_exclude_none=True)
async def list_services(
    db: Db,
    lang: LangQ = "en",
    q: Annotated[str | None, Query(max_length=200)] = None,
    category: Annotated[str | None, Query(pattern=SLUG, max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ServiceList:
    items, total = await catalogue.list_services(db, q, category, lang, limit, offset)
    return ServiceList(items=items, total=total, limit=limit, offset=offset)


@router.get("/services/{slug}", response_model=Service, response_model_exclude_none=True)
async def get_service(db: Db, slug: SlugPath, lang: LangQ = "en") -> Service:
    service = await catalogue.get_service(db, slug, lang)
    if service is None:
        raise not_found(f"Service '{slug}'")
    return service


@router.post(
    "/services/{slug}/checklist",
    tags=["checklist"],
    response_model=Checklist,
    response_model_exclude_none=True,
)
async def build_checklist(
    db: Db, slug: SlugPath, body: ChecklistRequest, lang: LangQ = "en"
) -> Checklist:
    doc = await db.services.find_one({"_id": slug})
    if doc is None:
        raise not_found(f"Service '{slug}'")
    try:
        return checklist.build(doc, body.answers, lang)
    except checklist.AnswerError as e:
        raise ApiError(422, "validation_error", "Some answers are invalid.", e.details) from e
