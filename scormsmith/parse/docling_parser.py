"""Parser that uses Docling for PDF, DOCX and PPTX.

How a Docling document becomes our sections:
- PDF and DOCX: every heading starts a new section. Text, lists, tables and pictures go into the
  current section. Docling gives every PDF heading level 1, so PDF sections are flat.
- PPTX: every slide is one section. The slide title is the heading ("Slide N" if it has none).
- Text before the first heading goes into an "Introduction" section.
- Sections with no text, tables or images are dropped (a lone title heading, for example).
"""

import logging
import re
import time
from pathlib import Path

from scormsmith.models.document import Document, Image, Section, Table
from scormsmith.parse.base import EmptyDocumentError, check_supported

log = logging.getLogger(__name__)

# A plain paragraph right after a picture that looks like "Figure 2: ..." becomes its caption.
_FIGURE_CAPTION = re.compile(r"^(fig\.?|figure)\s*\d+", re.IGNORECASE)
_SKIP_LABELS = {"caption", "page_header", "page_footer", "footnote"}


class DoclingParser:
    def __init__(self) -> None:
        # Docling and PyTorch are slow to import, so load them only when a parser is created.
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        from docling.document_converter import DocumentConverter, PdfFormatOption

        # No OCR: scanned PDFs are out of scope for version 1 (see build.md, risks).
        pdf_options = PdfPipelineOptions(do_ocr=False, generate_picture_images=True)
        self._converter = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_options)}
        )

    def parse(self, path: Path, doc_id: str, course_dir: Path) -> Document:
        check_supported(path)
        start = time.perf_counter()
        result = self._converter.convert(path)
        builder = _SectionBuilder(
            doc=result.document,
            doc_id=doc_id,
            course_dir=course_dir,
            is_slides=path.suffix.lower() == ".pptx",
        )
        document = builder.build(source_file=path.name, fallback_title=path.stem)
        if not document.sections:
            raise EmptyDocumentError(
                f"No text found in {path.name}. If it is a scanned PDF (pictures of pages), "
                "it is not supported yet."
            )
        log.info(
            "Parsed %s: %d sections, %d tables, %d images in %.1fs",
            path.name,
            len(document.sections),
            sum(len(s.tables) for s in document.sections),
            sum(len(s.images) for s in document.sections),
            time.perf_counter() - start,
        )
        return document


class _SectionBuilder:
    """Walks Docling's items in reading order and groups them into sections."""

    def __init__(self, doc, doc_id: str, course_dir: Path, is_slides: bool) -> None:
        self.doc = doc
        self.doc_id = doc_id
        self.course_dir = course_dir
        self.is_slides = is_slides
        self.sections: list[Section] = []
        self.paragraphs: list[list[str]] = []  # text parts for each section, joined at the end
        self.title: str | None = None
        self.slide: int | None = None
        self.slide_has_title = False
        self.last_image: Image | None = None  # picture still waiting for a caption
        self.pixels: dict[int, object] = {}  # id(Image) -> PIL image, saved once ids are final

    def build(self, source_file: str, fallback_title: str) -> Document:
        from docling_core.types.doc import (
            ListItem,
            PictureItem,
            SectionHeaderItem,
            TableItem,
            TextItem,
            TitleItem,
        )

        for item, _depth in self.doc.iterate_items():
            label = str(getattr(item, "label", ""))
            label = label.rsplit(".", 1)[-1]  # "DocItemLabel.TEXT" -> "TEXT" on older versions
            page = item.prov[0].page_no if getattr(item, "prov", None) else None

            if self.is_slides and page is not None and page != self.slide:
                self.slide = page
                self.slide_has_title = False
                self._new_section(f"Slide {page}", level=1, page=page)

            if isinstance(item, TitleItem):
                if self.is_slides and not self.slide_has_title and self.sections:
                    self.sections[-1].heading = item.text.strip()
                    self.slide_has_title = True
                elif self.title is None:
                    self.title = item.text.strip()
                continue
            if isinstance(item, SectionHeaderItem):
                if self.is_slides and not self.slide_has_title and self.sections:
                    self.sections[-1].heading = item.text.strip()
                    self.slide_has_title = True
                else:
                    self._new_section(item.text.strip(), level=max(1, item.level), page=page)
                continue
            if isinstance(item, TableItem):
                self._add_table(item, page)
                continue
            if isinstance(item, PictureItem):
                self._add_picture(item, page)
                continue
            if isinstance(item, TextItem) and label.lower() not in _SKIP_LABELS:
                self._add_text(item.text, page, bullet=isinstance(item, ListItem))

        for section, parts in zip(self.sections, self.paragraphs, strict=True):
            section.text = "\n\n".join(parts)

        title = self.title
        if title is None and self.sections and self.sections[0].is_empty():
            title = self.sections[0].heading  # a PDF title that Docling saw as a heading
        kept = [s for s in self.sections if not s.is_empty()]
        if title is None and self.is_slides and kept:
            title = kept[0].heading
        self._renumber(kept)
        return Document(
            id=self.doc_id,
            source_file=source_file,
            title=title or fallback_title,
            sections=kept,
        )

    # --- helpers -------------------------------------------------------------------------

    def _new_section(self, heading: str, level: int, page: int | None) -> None:
        self.sections.append(Section(id="", heading=heading, level=level, text="", page=page))
        self.paragraphs.append([])
        self.last_image = None

    def _current(self, page: int | None) -> int:
        if not self.sections:
            self._new_section("Introduction", level=1, page=page)
        return len(self.sections) - 1

    def _add_text(self, text: str, page: int | None, bullet: bool) -> None:
        text = text.strip()
        if not text:
            return
        if self.last_image and self.last_image.caption is None and _FIGURE_CAPTION.match(text):
            self.last_image.caption = text
            self.last_image = None
            return
        self.last_image = None
        parts = self.paragraphs[self._current(page)]
        if bullet and parts and parts[-1].startswith("- "):
            parts[-1] += f"\n- {text}"  # keep a list together as one paragraph
        else:
            parts.append(f"- {text}" if bullet else text)

    def _add_table(self, item, page: int | None) -> None:
        grid = [[cell.text.strip() for cell in row] for row in item.data.grid]
        grid = [row for row in grid if any(row)]
        if not grid:
            return
        caption = item.caption_text(self.doc).strip() or None
        table = Table(id="", caption=caption, columns=grid[0], rows=grid[1:])
        self.sections[self._current(page)].tables.append(table)
        self.last_image = None

    def _add_picture(self, item, page: int | None) -> None:
        pil_image = item.get_image(self.doc)
        if pil_image is None:
            return
        caption = item.caption_text(self.doc).strip() or None
        image = Image(id="", path="", caption=caption)
        self.pixels[id(image)] = pil_image
        self.sections[self._current(page)].images.append(image)
        self.last_image = image

    def _renumber(self, sections: list[Section]) -> None:
        """Give final ids after empty sections are dropped, and save images to disk."""
        images_dir = self.course_dir / "images"
        t = i = 0
        for n, section in enumerate(sections, start=1):
            section.id = f"{self.doc_id}-s{n:03d}"
            for table in section.tables:
                t += 1
                table.id = f"{self.doc_id}-t{t:03d}"
            for image in section.images:
                i += 1
                image.id = f"{self.doc_id}-img{i:03d}"
                image.path = f"images/{image.id}.png"
                images_dir.mkdir(parents=True, exist_ok=True)
                self.pixels[id(image)].save(images_dir / f"{image.id}.png")
