"""Schemas for parsed documents (output of the parse stage).

Ids carry the document id as a prefix so they stay unique when a course has several files:
section "d1-s003", table "d1-t001", image "d2-img004".
"""

from pydantic import BaseModel, Field


class Table(BaseModel):
    id: str
    caption: str | None = None
    columns: list[str]
    rows: list[list[str]]


class Image(BaseModel):
    id: str
    path: str  # relative to the course folder, e.g. "images/d1-img001.png"
    caption: str | None = None


class Section(BaseModel):
    id: str
    heading: str
    level: int = Field(ge=1)  # 1 = top heading
    text: str
    page: int | None = None  # page (PDF) or slide (PPTX); None for DOCX
    tables: list[Table] = []
    images: list[Image] = []

    def is_empty(self) -> bool:
        return not self.text.strip() and not self.tables and not self.images


class Document(BaseModel):
    id: str  # "d1", "d2", ... in the order the files were given
    source_file: str  # file name only, e.g. "guide.pdf"
    title: str
    sections: list[Section]


class DocumentSet(BaseModel):
    """Everything the parse stage produced for one course (work/<course>/document.json)."""

    documents: list[Document]

    def section_ids(self) -> set[str]:
        return {s.id for d in self.documents for s in d.sections}
