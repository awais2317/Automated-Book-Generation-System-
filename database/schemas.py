from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


# ─── Chapter Schemas ──────────────────────────────────────────────────────────

class ChapterUpdate(BaseModel):
    chapter_notes: Optional[str] = None
    chapter_notes_status: Optional[str] = None
    status: Optional[str] = None


class ChapterResponse(BaseModel):
    id: int
    book_id: int
    chapter_number: int
    title: Optional[str] = None
    content: Optional[str] = None
    summary: Optional[str] = None
    chapter_notes_status: Optional[str] = None
    chapter_notes: Optional[str] = None
    status: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ─── Book Schemas ─────────────────────────────────────────────────────────────

class BookCreate(BaseModel):
    title: str
    notes_on_outline_before: Optional[str] = None


class BookUpdate(BaseModel):
    notes_on_outline_before: Optional[str] = None
    notes_on_outline_after: Optional[str] = None
    status_outline_notes: Optional[str] = None
    final_review_notes: Optional[str] = None
    final_review_notes_status: Optional[str] = None


class BookResponse(BaseModel):
    id: int
    title: str
    notes_on_outline_before: Optional[str] = None
    outline: Optional[str] = None
    notes_on_outline_after: Optional[str] = None
    status_outline_notes: Optional[str] = None
    final_review_notes: Optional[str] = None
    final_review_notes_status: Optional[str] = None
    book_output_status: Optional[str] = None
    docx_path: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    chapters: List[ChapterResponse] = []

    model_config = {"from_attributes": True}
