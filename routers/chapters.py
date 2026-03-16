"""
Chapters router — Stage 2 endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import Book, Chapter
from database.schemas import ChapterUpdate, ChapterResponse
from services.chapter_service import (
    initialize_chapters,
    generate_next_chapter,
    generate_chapter_content,
    regenerate_chapter_content,
)

router = APIRouter(prefix="/books", tags=["Chapters — Stage 2"])

_VALID_GATE_VALUES = {"yes", "no", "no_notes_needed"}


# ─── Initialisation ──────────────────────────────────────────────────────────

@router.post("/{book_id}/chapters/initialize")
def initialize_book_chapters(book_id: int, db: Session = Depends(get_db)):
    """
    Parse the approved outline and create one chapter record per detected chapter.

    **Prerequisite:**
    - Outline must exist (run /generate-outline first).
    - status_outline_notes must be `no_notes_needed`.
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")

    if not book.outline:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No outline found. Run POST /books/{id}/generate-outline first.",
        )

    gate = (book.status_outline_notes or "no").strip().lower()
    if gate != "no_notes_needed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Cannot initialise chapters — status_outline_notes is '{gate}'. "
                "Set it to 'no_notes_needed' (via PUT /books/{id}) to proceed."
            ),
        )

    return initialize_chapters(book, db)


# ─── Generation ──────────────────────────────────────────────────────────────

@router.post("/{book_id}/chapters/generate-next")
def generate_next(book_id: int, db: Session = Depends(get_db)):
    """
    Generate the next chapter that does not yet have content.

    Call this endpoint repeatedly after reviewing each chapter until all
    chapters are complete.  When all are done the response will include
    `"status": "all_complete"`.
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")

    return generate_next_chapter(book, db)


@router.post("/{book_id}/chapters/{chapter_id}/generate")
def generate_specific_chapter(
    book_id: int, chapter_id: int, db: Session = Depends(get_db)
):
    """
    Generate (or re-run generation for) a specific chapter.
    Respects the chapter_notes_status gate.
    """
    book = _get_book(book_id, db)
    chapter = _get_chapter(book_id, chapter_id, db)
    return generate_chapter_content(book, chapter, db)


@router.post("/{book_id}/chapters/{chapter_id}/regenerate")
def regenerate_chapter(
    book_id: int, chapter_id: int, db: Session = Depends(get_db)
):
    """
    Regenerate a chapter using the editor's chapter_notes.

    **Prerequisite:** chapter_notes must be set on the chapter record.
    """
    book = _get_book(book_id, db)
    chapter = _get_chapter(book_id, chapter_id, db)
    return regenerate_chapter_content(book, chapter, db)


# ─── Read / Update ──────────────────────────────────────────────────────────

@router.get("/{book_id}/chapters", response_model=list[ChapterResponse])
def list_chapters(book_id: int, db: Session = Depends(get_db)):
    """List all chapters for a book, ordered by chapter_number."""
    _get_book(book_id, db)
    return (
        db.query(Chapter)
        .filter(Chapter.book_id == book_id)
        .order_by(Chapter.chapter_number)
        .all()
    )


@router.get("/{book_id}/chapters/{chapter_id}", response_model=ChapterResponse)
def get_chapter(book_id: int, chapter_id: int, db: Session = Depends(get_db)):
    """Retrieve a single chapter."""
    return _get_chapter(book_id, chapter_id, db)


@router.put("/{book_id}/chapters/{chapter_id}", response_model=ChapterResponse)
def update_chapter(
    book_id: int,
    chapter_id: int,
    payload: ChapterUpdate,
    db: Session = Depends(get_db),
):
    """
    Update chapter review fields.

    Typical use:
    - Set `chapter_notes` with editor feedback.
    - Set `chapter_notes_status` to `yes` to trigger regeneration, or
      `no_notes_needed` to proceed to the next chapter.
    """
    chapter = _get_chapter(book_id, chapter_id, db)

    # Validate gate value if provided
    if payload.chapter_notes_status and payload.chapter_notes_status not in _VALID_GATE_VALUES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"chapter_notes_status must be one of: {_VALID_GATE_VALUES}",
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(chapter, field, value)

    db.commit()
    db.refresh(chapter)
    return chapter


# ─── Private helpers ─────────────────────────────────────────────────────────

def _get_book(book_id: int, db: Session) -> Book:
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")
    return book


def _get_chapter(book_id: int, chapter_id: int, db: Session) -> Chapter:
    chapter = (
        db.query(Chapter)
        .filter(Chapter.id == chapter_id, Chapter.book_id == book_id)
        .first()
    )
    if not chapter:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chapter not found.")
    return chapter
