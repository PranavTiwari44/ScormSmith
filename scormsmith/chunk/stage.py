"""The chunk stage: work/<course>/document.json -> work/<course>/chunks.json."""

import logging
import time
from pathlib import Path

from scormsmith.chunk.chunker import chunk_documents
from scormsmith.models.chunk import ChunkSet
from scormsmith.parse.stage import load_documents

log = logging.getLogger(__name__)

CHUNKS_FILE = "chunks.json"


def chunk_course(course_dir: Path, max_tokens: int, overlap_tokens: int) -> ChunkSet:
    start = time.perf_counter()
    doc_set = load_documents(course_dir)
    chunk_set = ChunkSet(chunks=chunk_documents(doc_set, max_tokens, overlap_tokens))
    out = course_dir / CHUNKS_FILE
    out.write_text(chunk_set.model_dump_json(indent=2), encoding="utf-8")
    log.info(
        "Wrote %s (%d chunks) in %.2fs", out, len(chunk_set.chunks), time.perf_counter() - start
    )
    return chunk_set


def load_chunks(course_dir: Path) -> ChunkSet:
    return ChunkSet.model_validate_json((course_dir / CHUNKS_FILE).read_text(encoding="utf-8"))
