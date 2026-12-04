"""Chunker tests. Documents are built by hand, so these run instantly (no Docling)."""

import pytest
from typer.testing import CliRunner

from scormsmith import cli
from scormsmith.chunk.chunker import (
    chunk_document,
    chunk_documents,
    estimate_tokens,
    heading_paths,
    split_table,
    split_text,
)
from scormsmith.chunk.stage import load_chunks
from scormsmith.config import Settings
from scormsmith.models.document import Document, DocumentSet, Image, Section, Table

MAX, OVERLAP = 600, 60


def paragraph(n: int, words: int = 50) -> str:
    """A paragraph of short sentences, with a marker so we can find it again."""
    body = " ".join(f"word{n}x{i}" + ("." if i % 10 == 9 else "") for i in range(words))
    return f"P{n}START {body}"


def section(sid: str, text: str, level: int = 1, **kw) -> Section:
    return Section(id=sid, heading=f"Heading {sid}", level=level, text=text, **kw)


def doc(*sections: Section, doc_id: str = "d1") -> Document:
    return Document(id=doc_id, source_file=f"{doc_id}.pdf", title="T", sections=list(sections))


# --- splitting text -------------------------------------------------------------------------


def test_short_section_is_one_chunk():
    text = "Ladders need firm ground.\n\nCheck the feet."
    chunks = chunk_document(doc(section("d1-s001", text)), MAX, OVERLAP)
    assert len(chunks) == 1
    assert chunks[0].text == text
    assert chunks[0].section_id == "d1-s001"


def test_long_section_splits_at_paragraphs_with_overlap():
    text = "\n\n".join(paragraph(n) for n in range(20))  # ~1,350 tokens
    pieces = split_text(text, MAX, OVERLAP)
    assert len(pieces) >= 3
    assert all(estimate_tokens(p) <= MAX for p in pieces)
    # every paragraph appears whole in at least one chunk
    for n in range(20):
        assert any(paragraph(n) in p for p in pieces)
    # overlap: each chunk starts with the end of the one before
    for prev, nxt in zip(pieces, pieces[1:], strict=False):
        first_words = nxt.split()[:5]
        assert " ".join(first_words) in prev


def test_huge_paragraph_splits_at_sentences():
    text = " ".join(f"Sentence number {i} is here." for i in range(300))  # no paragraph breaks
    pieces = split_text(text, MAX, OVERLAP)
    assert len(pieces) > 1
    assert all(estimate_tokens(p) <= MAX for p in pieces)
    assert all(p.rstrip().endswith(".") for p in pieces)  # cut at sentence ends


def test_huge_sentence_splits_by_words():
    text = " ".join(f"w{i}" for i in range(2000))  # one "sentence" with no full stop
    pieces = split_text(text, MAX, OVERLAP)
    assert len(pieces) > 1
    assert all(estimate_tokens(p) <= MAX for p in pieces)


def test_overlap_must_be_smaller_than_cap():
    with pytest.raises(ValueError):
        split_text("hello", max_tokens=60, overlap_tokens=60)


# --- sections, ids, tables -------------------------------------------------------------------


def test_chunks_never_cross_sections():
    d = doc(
        section("d1-s001", "\n\n".join(paragraph(n) for n in range(0, 15))),
        section("d1-s002", "\n\n".join(paragraph(n) for n in range(100, 115))),
    )
    for c in chunk_document(d, MAX, OVERLAP):
        if c.section_id == "d1-s001":
            assert "P100START" not in c.text
        else:
            assert "P0START" not in c.text


def test_ids_are_stable_and_unique():
    d = DocumentSet(
        documents=[
            doc(section("d1-s001", "\n\n".join(paragraph(n) for n in range(20)))),
            doc(section("d2-s001", "Short."), doc_id="d2"),
        ]
    )
    first = [c.id for c in chunk_documents(d, MAX, OVERLAP)]
    second = [c.id for c in chunk_documents(d, MAX, OVERLAP)]
    assert first == second
    assert len(first) == len(set(first))
    assert all(i.startswith("c-") for i in first)


def test_no_empty_chunks():
    d = doc(
        section("d1-s001", "Text."),
        section("d1-s002", "", images=[Image(id="d1-img001", path="images/d1-img001.png")]),
    )
    chunks = chunk_document(d, MAX, OVERLAP)
    assert [c.section_id for c in chunks] == ["d1-s001"]  # image-only section: no chunk
    assert all(c.text.strip() for c in chunks)


def test_table_becomes_its_own_markdown_chunk():
    table = Table(
        id="d1-t001",
        caption="Table 1: Loads",
        columns=["Type", "Max load (kg)"],
        rows=[["Type I", "113"], ["Type II", "102"]],
    )
    chunks = chunk_document(doc(section("d1-s001", "Intro.", tables=[table])), MAX, OVERLAP)
    table_chunk = next(c for c in chunks if c.kind == "table")
    assert table_chunk.table_id == "d1-t001"
    assert table_chunk.text.splitlines() == [
        "Table 1: Loads",
        "",
        "| Type | Max load (kg) |",
        "| --- | --- |",
        "| Type I | 113 |",
        "| Type II | 102 |",
    ]


def test_big_table_splits_and_repeats_header():
    table = Table(
        id="d1-t001",
        columns=["Item", "Note"],
        rows=[[f"item {i}", "a fairly long note " * 5] for i in range(100)],
    )
    pieces = split_table(table, max_tokens=200)
    assert len(pieces) > 1
    assert all(p.startswith("| Item | Note |") for p in pieces)
    assert all(estimate_tokens(p) <= 200 for p in pieces)
    assert sum(p.count("| item ") for p in pieces) == 100  # every row kept exactly once


def test_heading_paths_follow_levels():
    sections = [
        section("d1-s001", "a", level=1),
        section("d1-s002", "b", level=2),
        section("d1-s003", "c", level=2),
        section("d1-s004", "d", level=1),
    ]
    assert list(heading_paths(sections)) == [
        ["Heading d1-s001"],
        ["Heading d1-s001", "Heading d1-s002"],
        ["Heading d1-s001", "Heading d1-s003"],
        ["Heading d1-s004"],
    ]


# --- CLI -----------------------------------------------------------------------------------


def _use_tmp_work_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "get_settings", lambda: Settings(_env_file=None, work_dir=tmp_path))


def test_cli_chunk_writes_chunks_json(tmp_path, monkeypatch):
    _use_tmp_work_dir(monkeypatch, tmp_path)
    course_dir = tmp_path / "demo"
    course_dir.mkdir()
    doc_set = DocumentSet(documents=[doc(section("d1-s001", "Ladders need firm ground."))])
    (course_dir / "document.json").write_text(doc_set.model_dump_json(), encoding="utf-8")

    result = CliRunner().invoke(cli.app, ["chunk", "--course", "demo"])
    assert result.exit_code == 0, result.output
    assert "1 chunks" in result.output
    assert load_chunks(course_dir).chunks[0].section_id == "d1-s001"


def test_cli_chunk_without_parse_explains_what_to_do(tmp_path, monkeypatch):
    _use_tmp_work_dir(monkeypatch, tmp_path)
    result = CliRunner().invoke(cli.app, ["chunk", "--course", "demo"])
    assert result.exit_code == 1
    assert "scormsmith parse" in result.output
