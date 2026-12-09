"""Official document search tests (GA-024).

Uses tests/fixtures/raw/passport.md and an offline word-hashing embedder, so CI never calls Gemini.
Search runs on the exact-similarity fallback (no Atlas vector index in test databases).
"""

import pytest

from app.agents import tools
from app.agents.assistant import apply_refs
from app.index_documents import index_all
from app.rag.chunking import chunk_markdown
from app.rag.embeddings import HashingEmbedder
from app.rag.store import search
from tests.conftest import FIXTURES

RAW = FIXTURES / "raw"


def chunks():
    return chunk_markdown((RAW / "passport.md").read_text(encoding="utf-8"), "passport")


# ---------- chunking ----------


def test_only_confirmed_and_cited_facts_are_indexed():
    texts = [c.text for c in chunks()]
    assert any("Lost passport" in t for t in texts)
    assert any("10,000" in t for t in texts)
    joined = " ".join(texts)
    assert "mission site" not in joined  # cites only an unconfirmed source
    assert "Conflict" not in joined  # internal note
    assert "Internal note" not in joined  # "Suggested ..." section is for the data team
    assert "without any source" not in joined  # nothing to cite


def test_open_points_section_is_not_indexed():
    md = "# X: facts\n\n## Sources\n\n| Tag | Source |\n|---|---|\n| [P] | https://gov.lk/p |\n\n"
    md += "## Steps\n\n- Bring your birth certificate to the office. [P]\n\n"
    md += "## Open points (not used in the data)\n\n- The FAQ lists no steps. [P]\n"
    texts = [c.text for c in chunk_markdown(md, "x")]
    assert len(texts) == 1 and "birth certificate" in texts[0]


def test_chunks_carry_context_and_official_source():
    by_text = {c.text: c for c in chunks()}
    lost = next(c for t, c in by_text.items() if "Lost passport" in t)
    assert lost.title == "Passport: Documents"
    assert lost.text.startswith("Documents. Special cases: Lost passport")
    assert "(not in the MVP" not in lost.text  # internal remark stripped from the lead-in
    assert lost.source_url == "https://example.gov.lk/fees"
    fee = next(c for t, c in by_text.items() if "10,000" in t)
    assert "Source" not in fee.text and "Fee id" not in fee.text  # internal columns dropped
    assert "[F]" not in fee.text


# ---------- indexing + search ----------


@pytest.fixture
async def indexed(db):
    embedder = HashingEmbedder()
    result = await index_all(db, embedder, ["passport"], RAW)
    assert result["passport"].startswith("indexed")
    return db, embedder


async def test_reindexing_unchanged_data_is_skipped(indexed):
    db, embedder = indexed
    again = await index_all(db, embedder, ["passport"], RAW)
    assert again["passport"].startswith("unchanged")
    assert await db.chunks.count_documents({}) == len(chunks())


async def test_missing_raw_file_is_reported(indexed):
    db, embedder = indexed
    assert (await index_all(db, embedder, ["nic"], RAW))["nic"] == "no raw file"


async def test_search_finds_the_right_passage(indexed):
    db, embedder = indexed
    hits = await search(db, await embedder.embed_query("I lost my passport, police complaint?"))
    assert "Lost passport" in hits[0]["text"]
    assert 0 <= hits[-1]["score"] <= hits[0]["score"] <= 1
    assert "embedding" not in hits[0]


async def test_search_can_be_limited_to_a_service(indexed):
    db, embedder = indexed
    assert await search(db, await embedder.embed_query("passport"), service_slug="nic") == []


async def test_tool_returns_passages_with_refs(indexed, monkeypatch):
    db, embedder = indexed
    sources: dict = {}
    tokens = (
        tools.current_db.set(db),
        tools.current_embedder.set(embedder),
        tools.current_sources.set(sources),
    )
    monkeypatch.setattr(tools, "MIN_SCORE", 0.55)
    try:
        result = await tools.search_official_documents("born abroad birth certificate", "passport")
        again = await tools.search_official_documents("lost passport police", "passport")
        none = await tools.search_official_documents("zzz qqq xxx", "passport")
    finally:
        for var, token in zip(
            (tools.current_db, tools.current_embedder, tools.current_sources), tokens, strict=True
        ):
            var.reset(token)
    first = result["passages"][0]
    assert first["ref"] == "S1" and "Born abroad" in first["text"]
    assert "citations" not in result  # passages are candidates, not sources (yet)
    assert sources["S1"]["url"] == "https://example.gov.lk/fees"
    # Refs keep counting across calls in one question, so they never clash.
    assert again["passages"][0]["ref"] == f"S{len(result['passages']) + 1}"
    assert none["passages"] == []


def test_only_passages_the_model_cites_become_sources():
    sources = {
        "S1": {"title": "Fees", "url": "https://gov.lk/fees", "service_slug": "passport"},
        "S2": {"title": "Visas", "url": "https://gov.lk/other", "service_slug": "passport"},
        "S3": {"title": "Fees", "url": "https://gov.lk/fees", "service_slug": "passport"},
    }
    found: dict = {}
    text = apply_refs(
        "File a police complaint first. [S1] Then apply again [S3, S9].", sources, found
    )
    assert text == "File a police complaint first. Then apply again."
    assert list(found) == ["https://gov.lk/fees"]  # S2 was seen but not used; S9 doesn't exist


def test_tool_names_written_like_refs_are_removed():
    """GA-032: "Rs 2,000 [get_service_details]" reached a citizen once."""
    text = apply_refs("Rs 2,000 [get_service_details]. Bring [S1] your NIC.", {}, {})
    assert text == "Rs 2,000. Bring your NIC."


def test_answer_citing_nothing_has_no_passage_sources():
    found: dict = {}
    assert apply_refs("I'm not sure. Please contact the office.", {"S1": {}}, found)
    assert found == {}


def test_apply_refs_hides_document_and_step_ids():
    """9 Dec: a Tamil answer showed [nic], [birth-cert], [studio-ack] to the citizen."""
    text = apply_refs("NIC [nic], photo [studio-ack, old-passport]. Form [K-35A]. [S1]", {}, {})
    assert text == "NIC, photo. Form [K-35A]."
