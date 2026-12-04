"""Schemas for chunks (output of the chunk stage): small, searchable pieces of one section."""

from typing import Literal

from pydantic import BaseModel


class Chunk(BaseModel):
    id: str  # "c-" + hash of source file, section id and part; same input -> same id
    doc_id: str  # "d1"
    section_id: str  # "d1-s003": every chunk belongs to exactly one section
    source_file: str
    heading_path: list[str]  # e.g. ["Safety", "Ladders"]
    kind: Literal["text", "table"] = "text"
    table_id: str | None = None  # set when kind == "table"
    page: int | None = None
    text: str
    token_estimate: int

    def embedding_text(self) -> str:
        """Text to embed for search: the headings give the chunk its context."""
        return " > ".join(self.heading_path) + "\n\n" + self.text


class ChunkSet(BaseModel):
    """Everything the chunk stage produced for one course (work/<course>/chunks.json)."""

    chunks: list[Chunk]
