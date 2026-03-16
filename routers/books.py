"""
Books router — CRUD for book records + Excel bulk import.
"""
import os
import shutil
import tempfile

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import Book
from database.schemas import BookCreate, BookUpdate, BookResponse
from services.excel_service import read_books_from_excel

router = APIRouter(prefix="/books", tags=["Books"])


@router.post("/", response_model=BookResponse, status_code=status.HTTP_201_CREATED)
def create_book(payload: BookCreate, db: Session = Depends(get_db)):
    """Create a single book record manually."""
    book = Book(**payload.model_dump())
    db.add(book)
    db.commit()
    db.refresh(book)
    return book


@router.post(
    "/import-excel",
    response_model=list[BookResponse],
    status_code=status.HTTP_201_CREATED,
)
async def import_books_from_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Upload an Excel (.xlsx) file and bulk-create book records.

    Required columns: title
    Optional columns: notes_on_outline_before
    """
    if not (file.filename or "").lower().endswith((".xlsx", ".xls")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be an Excel spreadsheet (.xlsx or .xls).",
        )

    # Save to a temp file to avoid keeping the stream in memory
    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    try:
        books_data = read_books_from_excel(tmp_path)
    finally:
        os.unlink(tmp_path)

    if not books_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No valid book rows found in the uploaded file.",
        )

    created: list[Book] = []
    for data in books_data:
        book = Book(**data)
        db.add(book)
        db.commit()
        db.refresh(book)
        created.append(book)

    return created


@router.get("/", response_model=list[BookResponse])
def list_books(db: Session = Depends(get_db)):
    """Return all books."""
    return db.query(Book).order_by(Book.id).all()


@router.get("/{book_id}", response_model=BookResponse)
def get_book(book_id: int, db: Session = Depends(get_db)):
    """Return a single book with its chapters."""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")
    return book


@router.put("/{book_id}", response_model=BookResponse)
def update_book(book_id: int, payload: BookUpdate, db: Session = Depends(get_db)):
    """
    Update editable fields on a book record.

    Use this endpoint to:
    - Set notes_on_outline_before / notes_on_outline_after
    - Update status_outline_notes (yes | no | no_notes_needed)
    - Set final_review_notes / final_review_notes_status
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(book, field, value)

    db.commit()
    db.refresh(book)
    return book


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(book_id: int, db: Session = Depends(get_db)):
    """Permanently delete a book and all its chapters."""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")
    db.delete(book)
    db.commit()
