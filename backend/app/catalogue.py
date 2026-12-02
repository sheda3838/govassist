"""Service catalogue queries (GA-014)."""

import re

from pymongo.asynchronous.database import AsyncDatabase

from app.schemas.catalogue import (
    Category,
    Fee,
    Lang,
    RequiredDocument,
    Service,
    ServiceSummary,
    Step,
)

SEARCH_FIELDS = ("name", "summary", "agency", "keywords")
# Words too common to help ("how do I renew my passport" -> "renew", "passport").
STOP_WORDS = {
    "the", "and", "for", "how", "what", "can", "get", "need", "want", "with",
    "my", "do", "to", "a", "an", "of", "in", "i", "is", "me", "apply",
}  # fmt: skip


def localise(doc: dict, lang: Lang) -> tuple[dict, Lang]:
    """Content in the requested language, falling back to English (and saying so).

    Translations arrive gradually, so each section falls back on its own: a Sinhala entry with
    only name and summary still shows the English documents, steps and offices.
    """
    content = doc["content"]
    if lang not in content:
        return content["en"], "en"
    return {**content["en"], **{k: v for k, v in content[lang].items() if v}}, lang


# A word is letters plus the Sinhala and Tamil blocks (their vowel signs aren't "\w") and the
# zero-width joiners Sinhala uses, e.g. in "බලපත්‍රය". Plain \w+ cut "හැඳුනුම්පත" down to "පත".
WORD = re.compile(r"[\w඀-෿஀-௿‌‍]+")


def search_terms(q: str) -> list[str]:
    words = WORD.findall(q.lower())
    return [w for w in words if len(w) > 1 and w not in STOP_WORDS][:8]


def search_filter(q: str | None, category: str | None, lang: Lang) -> dict:
    query: dict = {}
    if category:
        query["category"] = category
    langs = sorted({lang, "en"})
    terms = search_terms(q or "")
    if terms:
        # Every meaningful word must appear somewhere (in the chosen language or English).
        query["$and"] = [
            {
                "$or": [
                    {f"content.{lg}.{f}": {"$regex": re.escape(term), "$options": "i"}}
                    for lg in langs
                    for f in SEARCH_FIELDS
                ]
            }
            for term in terms
        ]
    elif q and q.strip():
        query["_id"] = {"$exists": False}  # only stop words: match nothing rather than everything
    return query


def to_summary(doc: dict, lang: Lang) -> ServiceSummary:
    c, used = localise(doc, lang)
    return ServiceSummary(
        slug=doc["_id"],
        name=c["name"],
        summary=c["summary"],
        agency=c["agency"],
        category=doc["category"],
        lang=used,
    )


def to_service(doc: dict, lang: Lang) -> Service:
    c, used = localise(doc, lang)
    en = doc["content"]["en"]
    fee_labels = {**en.get("fees", {}), **doc["content"].get(used, {}).get("fees", {})}
    return Service(
        **to_summary(doc, lang).model_dump(exclude={"lang"}),
        lang=used,
        fees=[
            Fee(label=fee_labels.get(f["id"], f["id"]), amount=f["amount"], currency=f["currency"])
            for f in doc.get("fees", [])
        ],
        documents=[RequiredDocument(**d) for d in c.get("documents", [])],
        steps=[Step(order=i, **s) for i, s in enumerate(c.get("steps", []), start=1)],
        offices=c.get("offices", []),
        questions=c.get("questions", []),
        forms=c.get("forms", []),
        source_url=doc["source_url"],
        last_verified=doc["last_verified"],
        processing_time=c.get("processing_time"),
        apply_online_url=doc.get("apply_online_url"),
        related=doc.get("related", []),
    )


async def list_services(
    db: AsyncDatabase, q: str | None, category: str | None, lang: Lang, limit: int, offset: int
) -> tuple[list[ServiceSummary], int]:
    query = search_filter(q, category, lang)
    total = await db.services.count_documents(query)
    cursor = db.services.find(query).sort("_id", 1).skip(offset).limit(limit)
    return [to_summary(doc, lang) async for doc in cursor], total


async def get_service(db: AsyncDatabase, slug: str, lang: Lang) -> Service | None:
    doc = await db.services.find_one({"_id": slug})
    return to_service(doc, lang) if doc else None


async def list_categories(db: AsyncDatabase, lang: Lang) -> list[Category]:
    counts = {
        row["_id"]: row["n"]
        async for row in await db.services.aggregate(
            [{"$group": {"_id": "$category", "n": {"$sum": 1}}}]
        )
    }
    items = []
    async for cat in db.categories.find().sort("_id", 1):
        names = cat["names"]
        items.append(
            Category(
                slug=cat["_id"],
                name=names.get(lang) or names["en"],
                service_count=counts.get(cat["_id"], 0),
            )
        )
    return items
