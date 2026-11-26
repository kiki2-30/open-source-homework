"""Render the submission README into a Word document.

Usage::

    python scripts/build_submission_docx.py

The Markdown source is the single source of truth; this script turns the small
subset of Markdown used there (headings, lists, tables, fenced code, inline
bold/code/links) into ``.docx`` so the assignment can be uploaded as a document.
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.shared import Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "submission" / "作业提交-README.md"
TARGET = SOURCE.with_suffix(".docx")

MONO_FONT = "Consolas"
ACCENT = RGBColor(0x4D, 0x56, 0xC5)
INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|<https?://[^>]+>)")
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
TABLE_DIVIDER = re.compile(r"^\|[\s:|-]+\|$")


def add_inline(paragraph, text: str, *, bold: bool = False) -> None:
    """Render ``**bold**``, ```code```, ``[label](url)`` and ``<url>``.

    Bold spans are re-parsed so an autolink inside them keeps its styling.
    """
    for piece in INLINE.split(text):
        if not piece:
            continue
        if piece.startswith("**") and piece.endswith("**") and len(piece) > 4:
            add_inline(paragraph, piece[2:-2], bold=True)
        elif piece.startswith("`") and piece.endswith("`") and len(piece) > 2:
            run = paragraph.add_run(piece[1:-1])
            run.font.name = MONO_FONT
            run.font.size = Pt(9.5)
            run.bold = bold or None
        elif piece.startswith("<http") and piece.endswith(">"):
            run = paragraph.add_run(piece[1:-1])
            run.font.color.rgb = ACCENT
            run.bold = bold or None
        elif piece.startswith("[") and (match := LINK.fullmatch(piece)) is not None:
            label, url = match.groups()
            run = paragraph.add_run(f"{label}（{url}）")
            run.font.color.rgb = ACCENT
            run.bold = bold or None
        else:
            run = paragraph.add_run(piece)
            run.bold = bold or None


def add_heading(document: Document, level: int, text: str) -> None:
    # Markdown "#" is the document title, so shift every level down by one.
    document.add_heading(level=max(0, min(level - 1, 4)))
    add_inline(document.paragraphs[-1], text)


def add_code_block(document: Document, lines: list[str]) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(8)
    paragraph.paragraph_format.left_indent = Pt(12)
    for index, line in enumerate(lines):
        run = paragraph.add_run(line)
        run.font.name = MONO_FONT
        run.font.size = Pt(9)
        if index < len(lines) - 1:
            run.add_break()


def add_table(document: Document, rows: list[list[str]]) -> None:
    if not rows:
        return
    table = document.add_table(rows=len(rows), cols=len(rows[0]))
    table.style = "Table Grid"
    for row_index, cells in enumerate(rows):
        for column_index, value in enumerate(cells):
            target = table.cell(row_index, column_index).paragraphs[0]
            add_inline(target, value)
            for run in target.runs:
                run.font.size = Pt(9)
                if row_index == 0:
                    run.bold = True
    document.add_paragraph()


def add_list_item(document: Document, text: str, ordered: bool) -> None:
    style = "List Number" if ordered else "List Bullet"
    try:
        paragraph = document.add_paragraph(style=style)
    except KeyError:  # pragma: no cover - template without list styles
        paragraph = document.add_paragraph()
        paragraph.add_run("1. " if ordered else "• ")
    add_inline(paragraph, text)


def build(target: Path | None = None) -> Path:
    if not SOURCE.exists():
        raise SystemExit(f"Markdown source not found: {SOURCE}")
    destination = target or TARGET
    document = Document()
    document.core_properties.title = "知问 · 多格式智能知识库问答平台"
    document.core_properties.subject = "LangChain 智能应用作业提交说明"

    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].rstrip()
        stripped = line.strip()

        if stripped.startswith("```"):
            index += 1
            block: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                block.append(lines[index])
                index += 1
            add_code_block(document, block)
            index += 1
            continue

        if stripped.startswith("|"):
            rows: list[list[str]] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                current = lines[index].strip()
                if not TABLE_DIVIDER.match(current):
                    rows.append([cell.strip() for cell in current.strip("|").split("|")])
                index += 1
            add_table(document, rows)
            continue

        if not stripped:
            index += 1
            continue

        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            add_heading(document, len(heading.group(1)), heading.group(2))
        elif stripped == ">":
            pass
        elif stripped.startswith("> "):
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.left_indent = Pt(18)
            add_inline(paragraph, stripped[2:])
            for run in paragraph.runs:
                run.italic = True
                run.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
        elif re.match(r"^[-*]\s+", stripped):
            add_list_item(document, re.sub(r"^[-*]\s+", "", stripped), ordered=False)
        elif re.match(r"^\d+\.\s+", stripped):
            add_list_item(document, re.sub(r"^\d+\.\s+", "", stripped), ordered=True)
        elif stripped.startswith("---"):
            pass
        else:
            add_inline(document.add_paragraph(), stripped)
        index += 1

    document.save(destination)
    return destination


if __name__ == "__main__":
    path = build()
    print(f"Wrote {path.relative_to(ROOT)} ({path.stat().st_size} bytes)")
