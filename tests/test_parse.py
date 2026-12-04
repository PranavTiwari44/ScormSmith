"""Parser tests on the tiny fixture files (made by tests/fixtures/make_fixtures.py).

These run the real Docling parser. The first run downloads Docling's layout models
(a few hundred MB, cached afterwards); after that no internet is needed.
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from scormsmith import cli
from scormsmith.config import Settings
from scormsmith.models.document import Document, DocumentSet, Section
from scormsmith.parse.base import ParseError, UnsupportedFileError, check_supported
from scormsmith.parse.stage import load_documents, parse_files

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def parsed(tmp_path_factory) -> tuple[DocumentSet, Path]:
    from scormsmith.parse.docling_parser import DoclingParser

    course_dir = tmp_path_factory.mktemp("course")
    files = [FIXTURES / "sample.pdf", FIXTURES / "sample.docx", FIXTURES / "sample.pptx"]
    doc_set = parse_files(files, course_dir, DoclingParser())
    return doc_set, course_dir


def _doc(parsed, doc_id: str) -> Document:
    return next(d for d in parsed[0].documents if d.id == doc_id)


def test_pdf_sections_and_table(parsed):
    pdf = _doc(parsed, "d1")
    assert pdf.source_file == "sample.pdf"
    assert pdf.title == "Ladder Safety Basics"
    assert [s.heading for s in pdf.sections] == [
        "Choosing a Ladder",
        "Setting Up the Ladder",
        "The 4-to-1 Rule",
    ]
    assert [s.page for s in pdf.sections] == [1, 2, 2]

    table = pdf.sections[0].tables[0]
    assert table.id == "d1-t001"
    assert table.caption == "Table 1: Ladder load ratings"
    assert table.columns == ["Ladder type", "Max load (kg)", "Typical use"]
    assert table.rows[0] == ["Type IA", "136", "Industrial"]
    assert len(table.rows) == 4


def test_docx_headings_and_image(parsed):
    docx = _doc(parsed, "d2")
    course_dir = parsed[1]
    assert docx.title == "Working at Heights"
    assert [s.heading for s in docx.sections] == [
        "Know the Hazards",
        "Use Fall Protection",
        "Inspect Your Equipment",
    ]
    image = docx.sections[1].images[0]
    assert image.id == "d2-img001"
    assert image.caption == "Figure 1: A ladder leaning against a wall."
    assert (course_dir / image.path).is_file()
    # the caption is not repeated in the body text
    assert "Figure 1" not in docx.sections[1].text


def test_pptx_one_section_per_slide(parsed):
    pptx = _doc(parsed, "d3")
    assert [s.heading for s in pptx.sections] == [
        "Why Ladder Safety Matters",
        "Three Points of Contact",
        "Before You Climb",
    ]
    assert [s.page for s in pptx.sections] == [1, 2, 3]
    assert pptx.sections[2].text == "- Check the rungs\n- Check the feet\n- Read the label"


def test_ids_are_prefixed_and_unique(parsed):
    doc_set = parsed[0]
    ids = [s.id for d in doc_set.documents for s in d.sections]
    assert len(ids) == len(set(ids)) == 9
    for doc in doc_set.documents:
        assert all(s.id.startswith(f"{doc.id}-s") for s in doc.sections)
        assert all(not s.is_empty() for s in doc.sections)


def test_document_json_round_trips(parsed):
    doc_set, course_dir = parsed
    assert load_documents(course_dir) == doc_set


def test_unsupported_file(tmp_path):
    txt = tmp_path / "notes.txt"
    txt.write_text("hello")
    with pytest.raises(UnsupportedFileError, match=r"\.txt"):
        check_supported(txt)


def test_missing_file(tmp_path):
    with pytest.raises(ParseError, match="not found"):
        check_supported(tmp_path / "nope.pdf")


# --- CLI, with a fake parser so it runs fast ------------------------------------------------


class FakeParser:
    def parse(self, path: Path, doc_id: str, course_dir: Path) -> Document:
        section = Section(id=f"{doc_id}-s001", heading="Intro", level=1, text="Hello.")
        return Document(id=doc_id, source_file=path.name, title="Fake", sections=[section])


def test_cli_parse_writes_document_json(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "get_settings", lambda: Settings(_env_file=None, work_dir=tmp_path))
    monkeypatch.setattr(cli, "_make_parser", FakeParser)
    files = [str(FIXTURES / "sample.pdf"), str(FIXTURES / "sample.pptx")]
    result = CliRunner().invoke(cli.app, ["parse", *files, "--course", "demo"])
    assert result.exit_code == 0, result.output
    doc_set = load_documents(tmp_path / "demo")
    assert [d.id for d in doc_set.documents] == ["d1", "d2"]
    assert "d2-s001" in result.output


def test_cli_parse_rejects_unsupported(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "get_settings", lambda: Settings(_env_file=None, work_dir=tmp_path))
    monkeypatch.setattr(cli, "_make_parser", FakeParser)
    bad = tmp_path / "notes.txt"
    bad.write_text("hello")
    result = CliRunner().invoke(cli.app, ["parse", str(bad), "--course", "demo"])
    assert result.exit_code == 1
    assert "Unsupported file type" in result.output
