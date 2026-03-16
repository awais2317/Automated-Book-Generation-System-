"""
main.py — Application entry point.

Run with:
    uvicorn main:app --reload --port 8000
"""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from database.connection import engine
from database.models import Base
from routers import books, outline, chapters, compilation, workflow

# ── Create all tables on startup (idempotent) ─────────────────────────────────
Base.metadata.create_all(bind=engine)

# ── Ensure output + frontend directories exist ────────────────────────────────
os.makedirs("output", exist_ok=True)
os.makedirs("frontend", exist_ok=True)

# ── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="Automated Book Generation System",
    description=(
        "A modular, AI-powered pipeline for generating complete books with "
        "human-in-the-loop editing at every stage.\n\n"
        "**Stages:**\n"
        "1. Input + Outline (generate / review / regenerate)\n"
        "2. Chapter Generation (context-chained, review-gated)\n"
        "3. Final Compilation → .docx download\n\n"
        "Use `POST /workflow/{id}/auto-advance` to drive the pipeline automatically."
    ),
    version="1.0.0",
    contact={"name": "Book Generation System"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register routers ──────────────────────────────────────────────────────────
app.include_router(books.router)
app.include_router(outline.router)
app.include_router(chapters.router)
app.include_router(compilation.router)
app.include_router(workflow.router)

# ── Serve frontend SPA ────────────────────────────────────────────────────────
app.mount("/ui", StaticFiles(directory="frontend", html=True), name="frontend")


# ── Root & health ─────────────────────────────────────────────────────────────
@app.get("/", tags=["Health"])
def root():
    return FileResponse("frontend/index.html")


@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy"}
