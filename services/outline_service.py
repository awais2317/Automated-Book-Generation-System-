"""
Outline service — Stage 1 business logic.

Handles:
  • generate_outline_for_book  — first-time generation
  • regenerate_outline_for_book — re-run with notes_on_outline_after
"""
from sqlalchemy.orm import Session

from database.models import Book
from services.llm_service import generate_outline, regenerate_outline
from services.notification_service import (
    notify_outline_ready,
    notify_waiting_for_notes,
    notify_error,
)


def generate_outline_for_book(book: Book, db: Session) -> dict:
    """
    Gate check → generate outline → persist → notify → return status.

    Gate: notes_on_outline_before must be present.
    """
    if not book.notes_on_outline_before:
        return {
            "status": "paused",
            "message": "notes_on_outline_before is required before generating an outline.",
            "action_required": "Update the book record with notes_on_outline_before.",
        }

    try:
        outline = generate_outline(book.title, book.notes_on_outline_before)
        book.outline = outline
        book.book_output_status = "outline_generated"
        db.commit()
        db.refresh(book)

        notify_outline_ready(book.id, book.title)

        # Determine next instruction based on current gate value
        gate = (book.status_outline_notes or "no").strip().lower()

        if gate == "no_notes_needed":
            return {
                "status": "success",
                "message": "Outline generated. No editor notes required — ready for chapter initialisation.",
                "outline": outline,
                "next_step": "POST /books/{id}/chapters/initialize",
            }

        if gate == "yes":
            notify_waiting_for_notes(
                book.id, book.title,
                "Outline Review",
                "Add notes_on_outline_after and call POST /books/{id}/regenerate-outline.",
            )
            return {
                "status": "waiting_for_notes",
                "message": "Outline generated. Waiting for editor notes (status_outline_notes = 'yes').",
                "outline": outline,
                "next_step": "PUT /books/{id} with notes_on_outline_after, then POST /books/{id}/regenerate-outline",
            }

        # gate == "no" or empty → paused
        return {
            "status": "paused",
            "message": "Outline generated. Set status_outline_notes to 'no_notes_needed' or 'yes' to continue.",
            "outline": outline,
            "next_step": "PUT /books/{id} with status_outline_notes",
        }

    except Exception as exc:
        notify_error(book.id, book.title, str(exc))
        raise


def regenerate_outline_for_book(book: Book, db: Session) -> dict:
    """
    Regenerate the outline using notes_on_outline_after.

    Gate: both outline and notes_on_outline_after must exist.
    """
    if not book.outline:
        return {"status": "error", "message": "No existing outline to regenerate from. Generate outline first."}

    if not book.notes_on_outline_after:
        return {
            "status": "error",
            "message": "notes_on_outline_after is required for regeneration.",
            "action_required": "PUT /books/{id} with notes_on_outline_after",
        }

    try:
        new_outline = regenerate_outline(book.title, book.outline, book.notes_on_outline_after)
        book.outline = new_outline
        book.book_output_status = "outline_regenerated"
        db.commit()
        db.refresh(book)

        notify_outline_ready(book.id, book.title)

        return {
            "status": "success",
            "message": "Outline regenerated with editor feedback.",
            "outline": new_outline,
            "next_step": (
                "Set status_outline_notes to 'no_notes_needed', "
                "then POST /books/{id}/chapters/initialize"
            ),
        }

    except Exception as exc:
        notify_error(book.id, book.title, str(exc))
        raise
