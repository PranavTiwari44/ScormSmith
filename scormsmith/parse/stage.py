"""The parse stage: input files -> work/<course>/document.json (+ images/)."""

import logging
import shutil
import time
from pathlib import Path

from scormsmith.models.document import DocumentSet
from scormsmith.parse.base import Parser, check_supported

log = logging.getLogger(__name__)

DOCUMENT_FILE = "document.json"


def parse_files(files: list[Path], course_dir: Path, parser: Parser) -> DocumentSet:
    """Parse every file in order. Files get ids d1, d2, ... in the order given."""
    for path in files:  # fail fast, before any slow parsing starts
        check_supported(path)

    start = time.perf_counter()
    course_dir.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(course_dir / "images", ignore_errors=True)  # old images from an earlier run

    documents = [
        parser.parse(path, doc_id=f"d{n}", course_dir=course_dir)
        for n, path in enumerate(files, start=1)
    ]
    doc_set = DocumentSet(documents=documents)
    out = course_dir / DOCUMENT_FILE
    out.write_text(doc_set.model_dump_json(indent=2), encoding="utf-8")
    log.info("Wrote %s (%d files) in %.1fs", out, len(documents), time.perf_counter() - start)
    return doc_set


def load_documents(course_dir: Path) -> DocumentSet:
    return DocumentSet.model_validate_json((course_dir / DOCUMENT_FILE).read_text(encoding="utf-8"))
