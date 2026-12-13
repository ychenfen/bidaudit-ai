from __future__ import annotations

import io
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DocumentChunk:
    """Structured section chunk parsed from a bid or contract document."""

    index: int
    section: str
    content: str


_HEADING_RE = re.compile(
    r"^(?:#{1,4}\s+.+|第[一二三四五六七八九十百\d]+[章节部分条款].*|[\(（]?[一二三四五六七八九十]+[\)）、.]\s*\S.+|\d+(?:\.\d+){0,2}\s+[^\d\s].+)$"
)


def extract_text_from_bytes(filename: str, raw: bytes) -> str:
    """Extract plain text from .txt/.md, .pdf, or .docx bytes."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if lower.endswith(".docx"):
        from docx import Document

        doc = Document(io.BytesIO(raw))
        parts: list[str] = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells))
        return "\n".join(parts)
    return raw.decode("utf-8", errors="replace")


def split_into_sections(text: str, max_chunk_chars: int = 1800) -> list[DocumentChunk]:
    """Split a long document into section-aware chunks without breaking paragraphs."""
    lines = text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_title = "总则与封面"
    current_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped and len(stripped) <= 60 and _HEADING_RE.match(stripped):
            if current_lines:
                sections.append((current_title, current_lines))
            current_title = stripped.lstrip("#").strip()
            current_lines = [line]
        else:
            current_lines.append(line)

    if current_lines:
        sections.append((current_title, current_lines))

    chunks: list[DocumentChunk] = []
    idx = 0
    for title, sec_lines in sections:
        body = "\n".join(sec_lines).strip()
        if not body:
            continue
        if len(body) <= max_chunk_chars:
            chunks.append(DocumentChunk(index=idx, section=title, content=body))
            idx += 1
            continue

        # Sub-split oversized sections on line boundaries
        buf: list[str] = []
        buf_len = 0
        part = 1
        for ln in sec_lines:
            if buf and buf_len + len(ln) + 1 > max_chunk_chars:
                chunks.append(
                    DocumentChunk(index=idx, section=f"{title} (Part {part})", content="\n".join(buf).strip())
                )
                idx += 1
                part += 1
                buf = []
                buf_len = 0
            buf.append(ln)
            buf_len += len(ln) + 1
        if buf:
            chunks.append(
                DocumentChunk(index=idx, section=f"{title} (Part {part})", content="\n".join(buf).strip())
            )
            idx += 1

    return chunks
