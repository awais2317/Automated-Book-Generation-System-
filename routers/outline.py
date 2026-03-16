"""
Outline router — Stage 1 endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import Book
from services.outline_service import generate_outline_for_book, regenerate_outline_for_book

router = APIRouter(prefix="/books", tags=["Outline — Stage 1"])


@router.post("/{book_id}/generate-outline")
def generate_outline(book_id: int, db: Session = Depends(get_db)):
    """
    Generate the book outline using title + notes_on_outline_before.

    **Prerequisite:** notes_on_outline_before must be set on the book record.

    After generation, review the outline and update status_outline_notes:
    - `no_notes_needed` → proceed to /chapters/initialize
    - `yes` → add notes_on_outline_after, then call /regenerate-outline
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")

    return generate_outline_for_book(book, db)


@router.post("/{book_id}/regenerate-outline")
def regenerate_outline(book_id: int, db: Session = Depends(get_db)):
    """
    Regenerate the outline using notes_on_outline_after provided by the editor.

    **Prerequisite:**
    - An existing outline must have been generated.
    - notes_on_outline_after must be set on the book record.
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")

    return regenerate_outline_for_book(book, db)
