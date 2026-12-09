"""Split an official-facts file (data/raw/<slug>.md) into small, citable chunks (GA-024).

The file format is Murad's (see data/raw/passport.md):
- a `## Sources` table maps tags like [P] to official URLs; rows marked "unconfirmed" are ignored
- every fact carries one or more tags, e.g. "Bring originals and a photocopy. [F] [A]"

Each chunk is one fact (a table row, a bullet or a paragraph) with its section as context. Chunks
with no confirmed source, or containing "unconfirmed", are dropped: we only index what we can cite.
"""

import hashlib
import re
from dataclasses import dataclass, field

TAG = re.compile(r"\[([A-Z])\]")
URL = re.compile(r"https?://[^\s|)]+")
# Source list and data-team metadata: never shown to citizens.
SKIP_SECTIONS = ("sources", "suggested", "links", "open points")
INTERNAL_COLUMNS = {"source", "fee id", "doc id", "step id", "field"}
INTERNAL = re.compile(r"unconfirmed|conflict|suggested", re.IGNORECASE)


@dataclass
class Chunk:
    service_slug: str
    title: str
    text: str
    source_url: str
    sources: list[str] = field(default_factory=list)
    lang: str = "en"

    @property
    def hash(self) -> str:
        return hashlib.sha256(f"{self.title}\n{self.text}\n{self.sources}".encode()).hexdigest()


def _clean(text: str) -> str:
    text = TAG.sub("", text)
    text = re.sub(r"[*`]", "", text)
    text = re.sub(r" +([,;.])", lambda m: m.group(1), text)  # "in [O], section" -> "in, section"
    return re.sub(r"\s+", " ", text).strip(" -|")


def parse_sources(lines: list[str]) -> dict[str, str]:
    """Tag -> URL from the Sources table, ignoring unconfirmed rows."""
    sources = {}
    for line in lines:
        if not line.startswith("|") or "unconfirmed" in line.lower():
            continue
        tag, url = TAG.search(line), URL.search(line)
        if tag and url:
            sources[tag.group(1)] = url.group(0)
    return sources


def _cells(row: str) -> list[str]:
    return [c.strip() for c in row.strip().strip("|").split("|")]


def _blocks(lines: list[str]) -> list[tuple[str, str]]:
    """Yield (kind, text) blocks: table rows (with headers), bullets, paragraphs."""
    blocks: list[tuple[str, str]] = []
    header: list[str] | None = None
    lead_in = ""
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if line.startswith("|"):
            cells = _cells(line)
            if header is None:
                header = cells
            elif not set("".join(cells)) <= set("-: "):  # skip the |---| separator
                pairs = [
                    f"{h}: {c}"
                    for h, c in zip(header, cells, strict=False)
                    if c and h and h.lower() not in INTERNAL_COLUMNS
                ]
                # The Source column is dropped from the text, but its tags decide the citation.
                tags = " ".join(f"[{t}]" for t in TAG.findall(line))
                blocks.append(("row", "; ".join(pairs) + " " + tags))
        else:
            header = None
            if line.startswith("- "):
                text = line[2:]
                while i + 1 < len(lines) and lines[i + 1].startswith("  "):  # continuation
                    i += 1
                    text += " " + lines[i].strip()
                blocks.append(("bullet", f"{lead_in} {text}".strip()))
            elif line.strip():
                text = line.strip()
                while (
                    i + 1 < len(lines)
                    and lines[i + 1].strip()
                    and not lines[i + 1].startswith(("|", "- ", "#"))
                ):
                    i += 1
                    text += " " + lines[i].strip()
                if text.endswith(":"):
                    # "Special cases (not in the MVP ...):" introduces the bullets below it.
                    lead_in = re.sub(r"\s*\(.*?\)", "", text).rstrip(":") + ":"
                else:
                    lead_in = ""
                    blocks.append(("para", text))
        i += 1
    return blocks


def chunk_markdown(markdown: str, service_slug: str) -> list[Chunk]:
    lines = markdown.splitlines()
    heading = next((ln[2:] for ln in lines if ln.startswith("# ")), service_slug)
    service_name = heading.split(":")[0].strip()

    sections: list[tuple[str, list[str]]] = []
    for line in lines:
        if line.startswith("## "):
            sections.append((line[3:].strip(), []))
        elif sections:
            sections[-1][1].append(line)

    sources: dict[str, str] = {}
    for title, body in sections:
        if title.lower().startswith("sources"):
            sources = parse_sources(body)

    chunks = []
    for title, body in sections:
        if title.lower().startswith(SKIP_SECTIONS):
            continue
        for _, raw in _blocks(body):
            if INTERNAL.search(raw):
                continue
            tags = [t for t in dict.fromkeys(TAG.findall(raw)) if t in sources]
            text = _clean(raw)
            if not tags or len(text) < 15:
                continue  # nothing we can cite, or too short to be useful
            urls = list(dict.fromkeys(sources[t] for t in tags))
            chunks.append(
                Chunk(
                    service_slug=service_slug,
                    title=f"{service_name}: {title}",
                    text=f"{title}. {text}",
                    source_url=urls[0],
                    sources=urls,
                )
            )
    return chunks
