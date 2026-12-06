"""Turn scraped plain-text descriptions into display blocks.

Sources publish descriptions as flat text: paragraphs separated by blank lines,
line-by-line lists without markup, headings ending with a colon, a repeated date
line at the top and a photo credit at the bottom. The rules below recover that
structure so the event page can render headings, lists and short paragraphs.
"""

import re
from dataclasses import dataclass, field
from typing import Literal

BlockType = Literal["paragraph", "heading", "list", "note"]

BULLET_RE = re.compile(r"^\s*[-–—•*·▪►✓]\s+")
DATE_LINE_RE = re.compile(
    r"^\d{1,2}[./]\d{1,2}[./]\d{2,4}\b.{0,80}$|"
    r"^(poniedziałek|wtorek|środa|czwartek|piątek|sobota|niedziela)\b.{0,40}\d{1,2}[:.]\d{2}.{0,30}$",
    re.IGNORECASE,
)
TIME_LINE_RE = re.compile(r"^\d{1,2}[:.]\d{2}\s*[–-]\s*\d{1,2}[:.]\d{2}\b")
CREDIT_RE = re.compile(r"^(fot\.|foto:|fot:|zdj\.|photo:|źródło:|ilustracja:)", re.IGNORECASE)
LANG_MARKER_RE = re.compile(r"^(PL|EN|DE|UA|UK|RU)$")
VALUE_RE = re.compile(r"^(\d[\d\s.,:–-]*\s*(zł|pln|eur|€|min|r\.)?\.?|bezpłatn\w*|wstęp wolny)$", re.IGNORECASE)
ENUM_END_RE = re.compile(r"[,;]$")
# A sentence ends at .!? followed by an uppercase letter; abbreviations like "m.in." or "ul." stay inside.
SENTENCE_END_RE = re.compile(r"(?<=[^\s.]{3}[.!?…])\s+(?=[\"„«(]?[A-ZŁŚŻŹĆŃÓĘĄ0-9])")

SHORT_LINE = 70
LONG_PARAGRAPH = 600
CHUNK_TARGET = 360
META_MAX = 90


@dataclass
class Block:
    type: BlockType
    text: str | None = None
    items: list[str] = field(default_factory=list)


@dataclass
class StructuredText:
    blocks: list[Block]
    note: str | None = None
    """Short service text such as "Sala 1" or "Koncert · Cykl 2026/27"; not a real description."""


def _clean_line(line: str) -> str:
    return re.sub(r"[ \t\u00a0\u200b]+", " ", line).strip()


def _is_sentence(text: str) -> bool:
    return bool(re.search(r"[.!?…]$", text)) or len(text.split()) > 12


def _is_heading(line: str) -> bool:
    if len(line) > 60 or not re.search(r"[A-Za-zÀ-ž]", line):
        return False
    if line.endswith(":") and len(line.split()) <= 7:
        return True
    letters = [c for c in line if c.isalpha()]
    return len(letters) >= 4 and all(c.isupper() for c in letters) and len(line.split()) <= 6


def _is_short_item(line: str) -> bool:
    return len(line) <= SHORT_LINE and not _is_sentence(line) and not _is_heading(line)


def _split_long(paragraph: str) -> list[str]:
    if len(paragraph) <= LONG_PARAGRAPH:
        return [paragraph]
    sentences = SENTENCE_END_RE.split(paragraph)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if current and len(current) + len(sentence) > CHUNK_TARGET:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return chunks


def _units(text: str) -> list[str]:
    """Flatten text into logical lines, merging soft-wrapped paragraphs and "day / hours" pairs."""
    units: list[str] = []
    for raw_paragraph in re.split(r"\n\s*\n", text):
        lines = [_clean_line(line) for line in raw_paragraph.split("\n")]
        lines = [line for line in lines if line]
        if not lines:
            continue
        if len(lines) == 2 and len(lines[0]) <= 40 and TIME_LINE_RE.match(lines[1]):
            units.append(f"{lines[0]}: {lines[1]}")
            continue
        structured = all(_is_short_item(line) or BULLET_RE.match(line) or _is_heading(line) for line in lines)
        if len(lines) > 1 and not structured:
            # Soft-wrapped prose: keep bullets and headings on their own, glue the rest.
            buffer: list[str] = []
            for line in lines:
                if BULLET_RE.match(line) or _is_heading(line):
                    if buffer:
                        units.append(" ".join(buffer))
                        buffer = []
                    units.append(line)
                else:
                    buffer.append(line)
            if buffer:
                units.append(" ".join(buffer))
        else:
            units.extend(lines)
    return units


def _dedupe(units: list[str]) -> list[str]:
    seen: set[str] = set()
    result = []
    for unit in units:
        key = re.sub(r"\W+", "", unit.lower())
        if len(key) > 30 and key in seen:
            # Drop the label that introduced the repeat, e.g. "Szczegółowy opis".
            if result and len(result[-1]) <= 40 and not _is_sentence(result[-1]):
                result.pop()
            continue
        seen.add(key)
        result.append(unit)
    return result


def _keep_polish_section(units: list[str]) -> list[str]:
    """Bilingual posts repeat everything under "PL" / "DE" markers; keep the intro and one language."""
    markers = [i for i, unit in enumerate(units) if LANG_MARKER_RE.match(unit)]
    if len(markers) < 2:
        return units
    starts = {units[i]: i for i in reversed(markers)}
    start = starts.get("PL", markers[0])
    end = next((i for i in markers if i > start), len(units))
    return units[: markers[0]] + units[start + 1 : end]


def structure_description(text: str | None, title: str | None = None) -> StructuredText:
    if not text or not text.strip():
        return StructuredText(blocks=[])

    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    single_line = _clean_line(normalized)
    if "\n" not in normalized and len(single_line) <= META_MAX and not _is_sentence(single_line):
        return StructuredText(blocks=[], note=single_line)

    units = _keep_polish_section(_dedupe(_units(normalized)))
    title_key = re.sub(r"\W+", "", (title or "").lower())

    # Leading lines that repeat the title or the date shown in the page header.
    while units and (
        DATE_LINE_RE.match(units[0]) or (title_key and re.sub(r"\W+", "", units[0].lower()) == title_key)
    ):
        units.pop(0)

    blocks: list[Block] = []
    pending_items: list[str] = []
    pending_short: list[str] = []

    def flush_items() -> None:
        if pending_items:
            blocks.append(Block(type="list", items=pending_items.copy()))
            pending_items.clear()

    def flush_short() -> None:
        items = pending_short.copy()
        values = items[1::2]
        paired = len(items) >= 2 and len(items) % 2 == 0 and all(VALUE_RE.match(v) for v in values)
        if paired:
            # "bilet normalny 60 min" / "23 zł" pairs from a price table.
            items = [f"{label} — {value}" for label, value in zip(items[::2], values)]
        enumeration = len(items) >= 2 and all(ENUM_END_RE.search(item) for item in items[:-1])
        if len(items) >= 3 or paired or enumeration:
            blocks.append(Block(type="list", items=items))
        else:
            blocks.extend(Block(type="paragraph", text=line) for line in pending_short)
        pending_short.clear()

    for index, unit in enumerate(units):
        following = units[index + 1] if index + 1 < len(units) else None
        if BULLET_RE.match(unit):
            flush_short()
            pending_items.append(BULLET_RE.sub("", unit).strip())
            continue
        flush_items()
        if CREDIT_RE.match(unit) and len(unit) <= 120:
            flush_short()
            blocks.append(Block(type="note", text=unit))
        elif LANG_MARKER_RE.match(unit) or _is_heading(unit):
            flush_short()
            blocks.append(Block(type="heading", text=unit.rstrip(":").strip()))
        elif (
            _is_short_item(unit)
            and not pending_short
            and blocks
            and len(unit) <= 40
            and following is not None
            and len(following) > SHORT_LINE * 2
        ):
            # A lone short line between long paragraphs reads as a subheading ("Szczegółowy opis").
            blocks.append(Block(type="heading", text=unit))
        elif _is_short_item(unit) or (
            len(unit) <= 200
            and (ENUM_END_RE.search(unit) or (pending_short and ENUM_END_RE.search(pending_short[-1])))
        ):
            pending_short.append(unit)
        else:
            flush_short()
            blocks.extend(Block(type="paragraph", text=chunk) for chunk in _split_long(unit))
    flush_items()
    flush_short()

    # A heading with nothing after it is noise from the page layout.
    while blocks and blocks[-1].type == "heading":
        blocks.pop()
    return StructuredText(blocks=blocks)
