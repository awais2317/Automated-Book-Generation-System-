"""
Compilation service — Stage 3.

Assembles all approved chapters into a formatted .docx file.
"""
import os
from datetime import datetime

from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from database.models import Book, Chapter


def compile_book_to_docx(book: Book, chapters: list[Chapter], output_dir: str = "output") -> str:
    """
    Build a Word document from *book* metadata and *chapters*.
    Returns the absolute path to the saved .docx file.
    """
    os.makedirs(output_dir, exist_ok=True)

    doc = Document()

    # ── Title page ────────────────────────────────────────────────────────────
    title_para = doc.add_heading(book.title, level=0)
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    date_line = doc.add_paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y')}")
    date_line.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_page_break()

    # ── Table of Contents (simple text) ───────────────────────────────────────
    doc.add_heading("Table of Contents", level=1)
    for ch in chapters:
        toc_para = doc.add_paragraph(style="List Number")
        toc_para.add_run(f"Chapter {ch.chapter_number}: {ch.title or 'Untitled'}")

    doc.add_page_break()

    # ── Outline section ───────────────────────────────────────────────────────
    if book.outline:
        doc.add_heading("Book Outline", level=1)
        for block in book.outline.split("\n\n"):
            block = block.strip()
            if not block:
                continue
            if block.startswith("##"):
                doc.add_heading(block.lstrip("#").strip(), level=2)
            elif block.startswith("#"):
                doc.add_heading(block.lstrip("#").strip(), level=1)
            else:
                doc.add_paragraph(block)
        doc.add_page_break()

    # ── Chapters ──────────────────────────────────────────────────────────────
    for ch in chapters:
        if not ch.content:
            continue

        doc.add_heading(f"Chapter {ch.chapter_number}: {ch.title or 'Untitled'}", level=1)

        for block in ch.content.split("\n\n"):
            block = block.strip()
            if not block:
                continue
            if block.startswith("### "):
                doc.add_heading(block[4:].strip(), level=3)
            elif block.startswith("## "):
                doc.add_heading(block[3:].strip(), level=2)
            elif block.startswith("# "):
                doc.add_heading(block[2:].strip(), level=1)
            else:
                doc.add_paragraph(block)

        doc.add_page_break()

    # ── Save ──────────────────────────────────────────────────────────────────
    safe_title = "".join(
        c for c in book.title if c.isalnum() or c in (" ", "-", "_")
    ).strip()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{safe_title}_book_{book.id}_{timestamp}.docx"
    file_path = os.path.abspath(os.path.join(output_dir, filename))

    doc.save(file_path)
    return file_path
