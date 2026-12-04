"""Heading-aware chunking.

Rules:
- A chunk never mixes two sections, so every chunk cites exactly one section id.
- A short section is one chunk. A long one is split at paragraph breaks, with a size cap and a
  small overlap so a fact cut at the edge still appears whole in one chunk.
- A paragraph that is too long is split at sentence ends; a sentence that is still too long is
  split by word count.
- Each table becomes its own chunk (as Markdown). A big table is split into row groups, each
  repeating the header row.
"""

import hashlib
import math
import re
from collections.abc import Iterator

from scormsmith.models.chunk import Chunk
from scormsmith.models.document import Document, DocumentSet, Section, Table

WORDS_PER_TOKEN = 0.75  # rule of thumb for English: one token is about 3/4 of a word

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text.split()) / WORDS_PER_TOKEN)


# --- text --------------------------------------------------------------------------------

# A unit is one piece we never cut further: (text, starts_new_paragraph).
Unit = tuple[str, bool]


def _join(units: list[Unit]) -> str:
    out = ""
    for i, (text, new_para) in enumerate(units):
        if i > 0:
            out += "\n\n" if new_para else " "
        out += text
    return out


def _units(text: str, max_tokens: int) -> list[Unit]:
    """Break text into paragraphs, and too-long paragraphs into sentences or word windows."""
    max_words = max(1, int(max_tokens * WORDS_PER_TOKEN))
    units: list[Unit] = []
    for para in text.split("\n\n"):
        para = para.strip()
        if not para:
            continue
        if estimate_tokens(para) <= max_tokens:
            units.append((para, True))
            continue
        first = True
        for sentence in _SENTENCE_END.split(para):
            words = sentence.split()
            for start in range(0, len(words), max_words):
                units.append((" ".join(words[start : start + max_words]), first))
                first = False
    return units


def _overlap(units: list[Unit], overlap_tokens: int) -> list[Unit]:
    """The last few units of a chunk, to repeat at the start of the next one."""
    if overlap_tokens <= 0:
        return []
    kept: list[Unit] = []
    for unit in reversed(units):
        if estimate_tokens(_join([unit, *kept])) > overlap_tokens:
            break
        kept.insert(0, unit)
    if not kept:  # the last unit alone is too long: take its last few words instead
        words = units[-1][0].split()
        kept = [(" ".join(words[-int(overlap_tokens * WORDS_PER_TOKEN) :]), True)]
    return kept


def split_text(text: str, max_tokens: int, overlap_tokens: int) -> list[str]:
    """Split text into pieces of at most max_tokens, each starting with some overlap."""
    if overlap_tokens >= max_tokens:
        raise ValueError("overlap_tokens must be smaller than max_tokens")
    pieces: list[str] = []
    current: list[Unit] = []
    for unit in _units(text, max_tokens):
        if current and estimate_tokens(_join([*current, unit])) > max_tokens:
            pieces.append(_join(current))
            current = _overlap(current, overlap_tokens)
            if estimate_tokens(_join([*current, unit])) > max_tokens:
                current = []  # overlap + this unit would not fit: start clean
        current.append(unit)
    if current:
        pieces.append(_join(current))
    return pieces


# --- tables ------------------------------------------------------------------------------


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()


def table_markdown(table: Table, rows: list[list[str]]) -> str:
    width = len(table.columns)
    lines = []
    if table.caption:
        lines += [table.caption, ""]
    lines.append("| " + " | ".join(_cell(c) for c in table.columns) + " |")
    lines.append("|" + " --- |" * width)
    for row in rows:
        row = (row + [""] * width)[:width]  # pad or trim to the header's width
        lines.append("| " + " | ".join(_cell(c) for c in row) + " |")
    return "\n".join(lines)


def split_table(table: Table, max_tokens: int) -> list[str]:
    """Markdown pieces of a table, each with the header, and as many rows as fit."""
    pieces: list[str] = []
    rows: list[list[str]] = []
    for row in table.rows:
        if rows and estimate_tokens(table_markdown(table, [*rows, row])) > max_tokens:
            pieces.append(table_markdown(table, rows))
            rows = []
        rows.append(row)
    pieces.append(table_markdown(table, rows))  # also covers a table with a header only
    return pieces


# --- sections and documents ----------------------------------------------------------------


def chunk_id(source_file: str, section_id: str, part: str) -> str:
    digest = hashlib.sha1(f"{source_file}|{section_id}|{part}".encode()).hexdigest()[:12]
    return f"c-{digest}"


def heading_paths(sections: list[Section]) -> Iterator[list[str]]:
    """For each section, its heading plus the headings of the sections it sits under."""
    stack: list[tuple[int, str]] = []
    for section in sections:
        while stack and stack[-1][0] >= section.level:
            stack.pop()
        stack.append((section.level, section.heading))
        yield [heading for _, heading in stack]


def chunk_document(doc: Document, max_tokens: int, overlap_tokens: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section, path in zip(doc.sections, heading_paths(doc.sections), strict=True):
        common = {
            "doc_id": doc.id,
            "section_id": section.id,
            "source_file": doc.source_file,
            "heading_path": path,
            "page": section.page,
        }
        for i, piece in enumerate(split_text(section.text, max_tokens, overlap_tokens)):
            chunks.append(
                Chunk(
                    id=chunk_id(doc.source_file, section.id, f"text-{i}"),
                    text=piece,
                    token_estimate=estimate_tokens(piece),
                    **common,
                )
            )
        for table in section.tables:
            for i, piece in enumerate(split_table(table, max_tokens)):
                chunks.append(
                    Chunk(
                        id=chunk_id(doc.source_file, section.id, f"{table.id}-{i}"),
                        kind="table",
                        table_id=table.id,
                        text=piece,
                        token_estimate=estimate_tokens(piece),
                        **common,
                    )
                )
    return chunks


def chunk_documents(doc_set: DocumentSet, max_tokens: int, overlap_tokens: int) -> list[Chunk]:
    chunks = [c for d in doc_set.documents for c in chunk_document(d, max_tokens, overlap_tokens)]
    ids = [c.id for c in chunks]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate chunk ids: is the same file in the course twice?")
    return chunks
