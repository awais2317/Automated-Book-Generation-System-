from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from database.connection import Base


class Book(Base):
    """
    Represents a book project in the system.

    Workflow fields:
    - status_outline_notes: yes | no | no_notes_needed
    - final_review_notes_status: yes | no | no_notes_needed
    - book_output_status tracks the overall pipeline stage
    """
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)

    # Stage 1 — Outline
    notes_on_outline_before = Column(Text, nullable=True)   # Pre-outline editor notes (required to generate)
    outline = Column(Text, nullable=True)                   # GPT-generated outline
    notes_on_outline_after = Column(Text, nullable=True)    # Post-review editor notes (used to regenerate)
    status_outline_notes = Column(String(50), default="no") # yes | no | no_notes_needed

    # Stage 3 — Final Compilation
    final_review_notes = Column(Text, nullable=True)
    final_review_notes_status = Column(String(50), default="no")  # yes | no | no_notes_needed

    # Overall pipeline tracking
    book_output_status = Column(String(50), default="pending")
    docx_path = Column(String(1000), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    chapters = relationship(
        "Chapter", back_populates="book",
        order_by="Chapter.chapter_number",
        cascade="all, delete-orphan"
    )


class Chapter(Base):
    """
    Represents a single chapter within a book.

    chapter_notes_status controls the review gate:
      yes             → wait for notes before generating / regenerate with notes
      no              → paused / no action
      no_notes_needed → proceed to next chapter
    """
    __tablename__ = "chapters"

    id = Column(Integer, primary_key=True, index=True)
    book_id = Column(Integer, ForeignKey("books.id", ondelete="CASCADE"), nullable=False)
    chapter_number = Column(Integer, nullable=False)
    title = Column(String(500), nullable=True)
    content = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)          # GPT summary stored for context chaining
    chapter_notes_status = Column(String(50), default="no")  # yes | no | no_notes_needed
    chapter_notes = Column(Text, nullable=True)    # Editor notes for (re)generation
    status = Column(String(50), default="pending") # pending | draft | regenerated | approved

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    book = relationship("Book", back_populates="chapters")
