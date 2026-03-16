"""
Chapter service — Stage 2 business logic.

Handles:
  • initialize_chapters       — parse outline → create Chapter rows
  • generate_next_chapter     — generate the next Chapter without content
  • generate_chapter_content  — generate (or regenerate) a specific Chapter
  • get_previous_summaries    — assemble context string for prompt
"""
from sqlalchemy.orm import Session

from database.models import Book, Chapter
from services.llm_service import (
    generate_chapter,
    generate_chapter_summary,
    parse_chapters_from_outline,
)
from services.notification_service import (
    notify_chapter_ready,
    notify_waiting_for_notes,
    notify_error,
)


# ─── Helpers ─────────────────────────────────────────────────────────────────

def get_previous_summaries(book_id: int, before_chapter_number: int, db: Session) -> str:
    """
    Return a formatted block of all chapter summaries for chapters
    numbered < before_chapter_number.  Empty string if none available.
    """
    rows = (
        db.query(Chapter)
        .filter(
            Chapter.book_id == book_id,
            Chapter.chapter_number < before_chapter_number,
            Chapter.summary.isnot(None),
        )
        .order_by(Chapter.chapter_number)
        .all()
    )
    if not rows:
        return ""

    parts = [f"Chapter {ch.chapter_number} — {ch.title}:\n{ch.summary}" for ch in rows]
    return "\n\n---\n\n".join(parts)


def _all_chapters_have_content(book_id: int, db: Session) -> bool:
    total = db.query(Chapter).filter(Chapter.book_id == book_id).count()
    with_content = (
        db.query(Chapter)
        .filter(Chapter.book_id == book_id, Chapter.content.isnot(None))
        .count()
    )
    return total > 0 and total == with_content


# ─── Public API ──────────────────────────────────────────────────────────────

def initialize_chapters(book: Book, db: Session) -> dict:
    """
    Parse the book's outline and create one Chapter row per detected chapter.
    Idempotent — skips if rows already exist.
    """
    if not book.outline:
        return {"status": "error", "message": "Outline is required. Generate outline first."}

    existing = db.query(Chapter).filter(Chapter.book_id == book.id).count()
    if existing > 0:
        return {
            "status": "info",
            "message": f"{existing} chapters already initialised.",
            "chapters_count": existing,
        }

    chapters_data = parse_chapters_from_outline(book.outline, book.title)
    if not chapters_data:
        return {
            "status": "error",
            "message": "Could not parse chapters from the outline. Check the outline format.",
        }

    for ch_data in chapters_data:
        db.add(
            Chapter(
                book_id=book.id,
                chapter_number=ch_data["chapter_number"],
                title=ch_data["title"],
                chapter_notes_status="no",
                status="pending",
            )
        )

    book.book_output_status = "chapters_initialized"
    db.commit()

    return {
        "status": "success",
        "message": f"Initialised {len(chapters_data)} chapters.",
        "chapters": chapters_data,
        "next_step": "POST /books/{id}/chapters/generate-next  (repeat until all chapters are done)",
    }


def generate_next_chapter(book: Book, db: Session) -> dict:
    """
    Find the first chapter without generated content and generate it.
    Returns a completion signal when all chapters are done.
    """
    next_ch = (
        db.query(Chapter)
        .filter(Chapter.book_id == book.id, Chapter.content.is_(None))
        .order_by(Chapter.chapter_number)
        .first()
    )

    if next_ch is None:
        if _all_chapters_have_content(book.id, db):
            book.book_output_status = "chapters_complete"
            db.commit()
            return {
                "status": "all_complete",
                "message": "All chapters have been generated.",
                "next_step": (
                    "PUT /books/{id} with final_review_notes_status='no_notes_needed', "
                    "then POST /books/{id}/compile"
                ),
            }
        return {
            "status": "error",
            "message": "No chapters found. Run POST /books/{id}/chapters/initialize first.",
        }

    return generate_chapter_content(book, next_ch, db)


def generate_chapter_content(book: Book, chapter: Chapter, db: Session) -> dict:
    """
    Core generation logic for a single chapter.

    Gate logic (chapter_notes_status):
      yes              → needs notes; notify and return waiting status
      no / empty       → generate without notes
      no_notes_needed  → generate without notes (notes not required)
    """
    gate = (chapter.chapter_notes_status or "no").strip().lower()

    # If "yes" but no notes have been supplied yet — pause and notify
    if gate == "yes" and not chapter.chapter_notes:
        notify_waiting_for_notes(
            book.id, book.title,
            f"Chapter {chapter.chapter_number} Notes",
            f"Add chapter_notes for Chapter {chapter.chapter_number}: {chapter.title}, "
            f"then call POST /books/{book.id}/chapters/{chapter.id}/generate",
        )
        return {
            "status": "waiting_for_notes",
            "message": (
                f"Chapter {chapter.chapter_number} is waiting for editor notes "
                f"(chapter_notes_status = 'yes')."
            ),
            "chapter_id": chapter.id,
            "chapter_number": chapter.chapter_number,
            "action_required": (
                f"PUT /books/{book.id}/chapters/{chapter.id} with chapter_notes, "
                f"then POST /books/{book.id}/chapters/{chapter.id}/generate"
            ),
        }

    try:
        book.book_output_status = "chapters_in_progress"
        db.commit()

        previous_summaries = get_previous_summaries(book.id, chapter.chapter_number, db)

        content = generate_chapter(
            book_title=book.title,
            chapter_number=chapter.chapter_number,
            chapter_title=chapter.title,
            outline=book.outline,
            previous_summaries=previous_summaries,
            notes=chapter.chapter_notes or "",
        )

        summary = generate_chapter_summary(chapter.chapter_number, chapter.title, content)

        chapter.content = content
        chapter.summary = summary
        chapter.status = "draft"
        db.commit()
        db.refresh(chapter)

        # Check if this was the last chapter
        if _all_chapters_have_content(book.id, db):
            book.book_output_status = "chapters_complete"
            db.commit()

        notify_chapter_ready(book.id, book.title, chapter.chapter_number, chapter.title)

        return {
            "status": "success",
            "message": f"Chapter {chapter.chapter_number} generated successfully.",
            "chapter_id": chapter.id,
            "chapter_number": chapter.chapter_number,
            "title": chapter.title,
            "content_preview": content[:600] + "…" if len(content) > 600 else content,
            "next_step": (
                f"Review chapter, then set chapter_notes_status to 'no_notes_needed' "
                f"and call POST /books/{book.id}/chapters/generate-next"
            ),
        }

    except Exception as exc:
        notify_error(book.id, book.title, str(exc))
        raise


def regenerate_chapter_content(book: Book, chapter: Chapter, db: Session) -> dict:
    """
    Regenerate a chapter using the editor's chapter_notes.
    Gate: chapter_notes must be non-empty.
    """
    if not chapter.chapter_notes:
        return {
            "status": "error",
            "message": "chapter_notes is required for regeneration.",
            "action_required": f"PUT /books/{book.id}/chapters/{chapter.id} with chapter_notes",
        }

    try:
        previous_summaries = get_previous_summaries(book.id, chapter.chapter_number, db)

        content = generate_chapter(
            book_title=book.title,
            chapter_number=chapter.chapter_number,
            chapter_title=chapter.title,
            outline=book.outline,
            previous_summaries=previous_summaries,
            notes=chapter.chapter_notes,
        )

        summary = generate_chapter_summary(chapter.chapter_number, chapter.title, content)

        chapter.content = content
        chapter.summary = summary
        chapter.status = "regenerated"
        db.commit()
        db.refresh(chapter)

        notify_chapter_ready(book.id, book.title, chapter.chapter_number, chapter.title)

        return {
            "status": "success",
            "message": f"Chapter {chapter.chapter_number} regenerated with editor notes.",
            "chapter_id": chapter.id,
            "chapter_number": chapter.chapter_number,
            "title": chapter.title,
            "content_preview": content[:600] + "…" if len(content) > 600 else content,
        }

    except Exception as exc:
        notify_error(book.id, book.title, str(exc))
        raise
