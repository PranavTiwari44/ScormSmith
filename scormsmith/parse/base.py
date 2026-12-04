"""Parser interface. The rest of the app only talks to this, not to Docling."""

from pathlib import Path
from typing import Protocol

from scormsmith.models.document import Document

SUPPORTED_SUFFIXES = {".pdf", ".docx", ".pptx"}


class ParseError(Exception):
    """A file could not be turned into a usable Document."""


class UnsupportedFileError(ParseError):
    pass


class EmptyDocumentError(ParseError):
    pass


def check_supported(path: Path) -> None:
    if not path.is_file():
        raise ParseError(f"File not found: {path}")
    if path.suffix.lower() not in SUPPORTED_SUFFIXES:
        allowed = ", ".join(sorted(SUPPORTED_SUFFIXES))
        raise UnsupportedFileError(
            f"Unsupported file type '{path.suffix}' ({path.name}). Use {allowed}."
        )


class Parser(Protocol):
    def parse(self, path: Path, doc_id: str, course_dir: Path) -> Document:
        """Parse one file. Save its images under course_dir/images/ and return the Document."""
        ...
