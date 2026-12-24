from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz
from docx import Document as DocxDocument
from pptx import Presentation

MAX_TEXT_CHARS = 85_000
MAX_MULTIMODAL_PDF_BYTES = 10 * 1024 * 1024


@dataclass
class ExtractedDocument:
    text: str
    page_count: int
    truncated: bool
    needs_multimodal_pdf: bool = False


def extract_document(path: Path, mime_type: str | None = None) -> ExtractedDocument:
    ext = path.suffix.lower()
    mime = (mime_type or "").lower()

    if ext == ".pdf" or "pdf" in mime:
        return _extract_pdf(path)
    if ext in (".pptx", ".ppt") or "presentation" in mime:
        return _extract_pptx(path)
    if ext == ".docx" or "wordprocessingml" in mime:
        return _extract_docx(path)
    return _extract_text(path)


def _extract_pdf(path: Path) -> ExtractedDocument:
    doc = fitz.open(str(path))
    pages: list[str] = []
    total_chars = 0
    page_count = len(doc)
    truncated = False

    try:
        for idx, page in enumerate(doc, start=1):
            page_text = (page.get_text("text") or "").strip()
            block = f"[Page {idx}]\n{page_text}" if page_text else f"[Page {idx}]\n(No extractable text)"
            if total_chars + len(block) > MAX_TEXT_CHARS:
                truncated = True
                remaining = MAX_TEXT_CHARS - total_chars
                if remaining > 200:
                    pages.append(block[:remaining] + "\n...[truncated]")
                break
            pages.append(block)
            total_chars += len(block)
    finally:
        doc.close()

    avg_chars = total_chars / max(page_count, 1)
    file_size = path.stat().st_size if path.exists() else 0
    # Use multimodal PDF input for scanned/diagram-heavy slide decks when within size limit
    needs_multimodal = avg_chars < 120 and page_count <= 45 and file_size <= MAX_MULTIMODAL_PDF_BYTES

    return ExtractedDocument(
        text="\n\n".join(pages),
        page_count=page_count,
        truncated=truncated,
        needs_multimodal_pdf=needs_multimodal,
    )


def _extract_pptx(path: Path) -> ExtractedDocument:
    prs = Presentation(str(path))
    slides: list[str] = []
    total_chars = 0
    truncated = False

    for idx, slide in enumerate(prs.slides, start=1):
        chunks: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                t = shape.text_frame.text.strip()
                if t:
                    chunks.append(t)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                chunks.append(f"Notes: {notes}")

        block = f"[Slide {idx}]\n" + ("\n".join(chunks) if chunks else "(Visual slide)")
        if total_chars + len(block) > MAX_TEXT_CHARS:
            truncated = True
            break
        slides.append(block)
        total_chars += len(block)

    return ExtractedDocument(
        text="\n\n".join(slides),
        page_count=len(prs.slides),
        truncated=truncated,
    )


def _extract_docx(path: Path) -> ExtractedDocument:
    doc = DocxDocument(str(path))
    parts: list[str] = []
    total_chars = 0
    truncated = False

    for para in doc.paragraphs:
        t = para.text.strip()
        if not t:
            continue
        if total_chars + len(t) > MAX_TEXT_CHARS:
            truncated = True
            break
        parts.append(t)
        total_chars += len(t)

    if not truncated:
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells)
                if not row_text.strip(" |"):
                    continue
                if total_chars + len(row_text) > MAX_TEXT_CHARS:
                    truncated = True
                    break
                parts.append(row_text)
                total_chars += len(row_text)
            if truncated:
                break

    return ExtractedDocument(
        text="\n".join(parts),
        page_count=1,
        truncated=truncated,
    )


def _extract_text(path: Path) -> ExtractedDocument:
    raw = path.read_text(encoding="utf-8", errors="replace")
    truncated = len(raw) > MAX_TEXT_CHARS
    return ExtractedDocument(
        text=raw[:MAX_TEXT_CHARS],
        page_count=1,
        truncated=truncated,
    )
