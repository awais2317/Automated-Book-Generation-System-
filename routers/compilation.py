"""
Compilation router — Stage 3 endpoints.
"""
import os

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import Book, Chapter
from services.compilation_service import compile_book_to_docx
from services.notification_service import notify_book_compiled

router = APIRouter(prefix="/books", tags=["Compilation — Stage 3"])

_VALID_GATE_VALUES = {"yes", "no", "no_notes_needed"}


@router.post("/{book_id}/compile")
def compile_book(book_id: int, db: Session = Depends(get_db)):
    """
    Compile all generated chapters into a .docx file.

    **Gate logic (final_review_notes_status):**
    - `no_notes_needed` → compile immediately
    - `yes` + final_review_notes set → compile with notes context
    - `no` or empty → returns 400 asking you to update the status first

    **Prerequisite:** At least one chapter must have generated content.
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")

    gate = (book.final_review_notes_status or "no").strip().lower()

    if gate == "no":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Cannot compile — final_review_notes_status is 'no'. "
                "Set it to 'no_notes_needed' (or 'yes' + add final_review_notes) "
                "via PUT /books/{id}."
            ),
        )

    if gate == "yes" and not book.final_review_notes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "final_review_notes_status is 'yes' but final_review_notes is empty. "
                "Add final_review_notes via PUT /books/{id} then retry."
            ),
        )

    chapters = (
        db.query(Chapter)
        .filter(Chapter.book_id == book_id, Chapter.content.isnot(None))
        .order_by(Chapter.chapter_number)
        .all()
    )

    if not chapters:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No chapters with content found. Generate chapters first.",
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
        "chapters_included": len(chapters),
        "download_url": f"/books/{book_id}/download",
    }


@router.get("/{book_id}/download")
def download_book(book_id: int, db: Session = Depends(get_db)):
    """Stream the compiled .docx file for download."""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")

    if not book.docx_path or not os.path.exists(book.docx_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Compiled book not found on disk. Run POST /books/{id}/compile first.",
        )

    return FileResponse(
        path=book.docx_path,
        filename=os.path.basename(book.docx_path),
        media_type=(
            "application/vnd.openxmlformats-officedocument"
            ".wordprocessingml.document"
        ),
    )
