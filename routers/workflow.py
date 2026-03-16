"""
Workflow router — auto-advance endpoint.

POST /workflow/{book_id}/auto-advance

Inspects the current pipeline state of a book and automatically
executes the next valid action.  Designed to be called repeatedly
(e.g. by a cron job or CI) to drive the pipeline forward without
manual intervention once all gate conditions are satisfied.

Gate conditions are identical to those in the individual stage routers.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import Book
from services.outline_service import generate_outline_for_book, regenerate_outline_for_book
from services.chapter_service import initialize_chapters, generate_next_chapter
from services.compilation_service import compile_book_to_docx
from services.notification_service import notify_book_compiled

router = APIRouter(prefix="/workflow", tags=["Workflow — Auto-Advance"])


@router.post("/{book_id}/auto-advance")
def auto_advance(book_id: int, db: Session = Depends(get_db)):
    """
    Advance the book pipeline by one step based on its current state.

    Returns the action taken and what is needed next.

    Pipeline stages (book_output_status):
    | Status               | Next auto-action                                |
    |----------------------|-------------------------------------------------|
    | pending              | generate-outline (if pre-notes exist)           |
    | outline_generated    | regenerate-outline OR initialize-chapters       |
    | outline_regenerated  | initialize-chapters                             |
    | chapters_initialized | generate-next-chapter                           |
    | chapters_in_progress | generate-next-chapter                           |
    | chapters_complete    | compile                                         |
    | completed            | nothing — book is done                          |
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")

    stage = (book.book_output_status or "pending").strip().lower()
    outline_gate = (book.status_outline_notes or "no").strip().lower()
    final_gate = (book.final_review_notes_status or "no").strip().lower()

    # ── Stage: pending → generate outline ────────────────────────────────────
    if stage == "pending":
        return generate_outline_for_book(book, db)

    # ── Stage: outline exists → decide next step ─────────────────────────────
    if stage in ("outline_generated", "outline_regenerated"):
        if outline_gate == "yes" and book.notes_on_outline_after:
            return regenerate_outline_for_book(book, db)

        if outline_gate == "no_notes_needed":
            return initialize_chapters(book, db)

        return {
            "status": "paused",
            "message": (
                f"Outline exists but status_outline_notes='{outline_gate}'. "
                "Set it to 'no_notes_needed' (or 'yes' + add notes_on_outline_after) "
                "via PUT /books/{id}."
            ),
        }

    # ── Stage: chapters initialised / in progress → generate next ────────────
    if stage in ("chapters_initialized", "chapters_in_progress"):
        return generate_next_chapter(book, db)

    # ── Stage: all chapters done → compile ───────────────────────────────────
    if stage == "chapters_complete":
        if final_gate == "no":
            return {
                "status": "paused",
                "message": (
                    "All chapters are ready. Set final_review_notes_status to "
                    "'no_notes_needed' via PUT /books/{id} to trigger compilation."
                ),
            }

        if final_gate == "yes" and not book.final_review_notes:
            return {
                "status": "paused",
                "message": (
                    "final_review_notes_status='yes' but final_review_notes is empty. "
                    "Add review notes via PUT /books/{id}."
                ),
            }

        # Gate cleared — compile
        from database.models import Chapter

        chapters = (
            db.query(Chapter)
            .filter(Chapter.book_id == book_id, Chapter.content.isnot(None))
            .order_by(Chapter.chapter_number)
            .all()
        )
        file_path = compile_book_to_docx(book, chapters)
        book.docx_path = file_path
        book.book_output_status = "completed"
        db.commit()
        notify_book_compiled(book.id, book.title, file_path)

        return {
            "status": "success",
            "message": "Book compiled successfully.",
            "file_path": file_path,
            "download_url": f"/books/{book_id}/download",
        }

    # ── Stage: completed ─────────────────────────────────────────────────────
    if stage == "completed":
        return {
            "status": "completed",
            "message": "Book is already compiled and complete.",
            "docx_path": book.docx_path,
            "download_url": f"/books/{book_id}/download",
        }

    return {
        "status": "unknown",
        "message": f"Unrecognised pipeline stage: '{stage}'. Manual intervention needed.",
    }


@router.get("/{book_id}/status")
def get_workflow_status(book_id: int, db: Session = Depends(get_db)):
    """
    Return a human-readable summary of the current pipeline state for a book.
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")

    from database.models import Chapter

    total_chapters = db.query(Chapter).filter(Chapter.book_id == book_id).count()
    chapters_with_content = (
        db.query(Chapter)
        .filter(Chapter.book_id == book_id, Chapter.content.isnot(None))
        .count()
    )

    return {
        "book_id": book.id,
        "title": book.title,
        "pipeline_stage": book.book_output_status,
        "outline_exists": bool(book.outline),
        "status_outline_notes": book.status_outline_notes,
        "total_chapters": total_chapters,
        "chapters_generated": chapters_with_content,
        "final_review_notes_status": book.final_review_notes_status,
        "book_output_status": book.book_output_status,
        "docx_path": book.docx_path,
    }
