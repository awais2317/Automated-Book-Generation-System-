# Automated Book Generation System

A modular, FastAPI-based AI pipeline that generates complete books with **human-in-the-loop editing** at every stage — outline, chapters, and final compilation.

---

## Tech Stack

| Component | Tool |
|-----------|------|
| API Framework | **FastAPI** (Python 3.11+) |
| Database | **PostgreSQL** (local) |
| ORM | SQLAlchemy 2.x |
| AI Model | **OpenAI GPT-4o** |
| Input Source | Local **Excel (.xlsx)** |
| Notifications | **Email** via SMTP |
| Output Format | **.docx** (Word Document) |
| API Docs | Built-in Swagger UI |

---

## Architecture

```
Excel (.xlsx)  ──OR──  POST /books/
        │
        ▼
┌─────────────────────────────────────┐
│  STAGE 1: Outline Generation         │
│                                     │
│  1. Pre-notes gate check             │
│  2. GPT-4o generates outline         │
│  3. Email notification → editor     │
│  4. Editor sets status_outline_notes│
│     • no_notes_needed → proceed     │
│     • yes → add notes → regenerate  │
│     • no  → pause                   │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  STAGE 2: Chapter Generation         │
│                                     │
│  1. Parse outline → Chapter rows    │
│  2. For each chapter:               │
│     a. Collect summaries of ch 1…N-1│
│     b. GPT-4o writes chapter + note │
│     c. GPT-4o summarises chapter    │
│     d. Email notification → editor  │
│     e. Editor sets notes_status     │
│        • no_notes_needed → next ch  │
│        • yes → add notes → regen    │
│        • no  → pause                │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  STAGE 3: Final Compilation          │
│                                     │
│  1. final_review_notes_status gate  │
│  2. Compile all chapters → .docx   │
│  3. Email notification              │
│  4. GET /books/{id}/download        │
└─────────────────────────────────────┘
```

---

## Project Structure

```
.
├── main.py                    ← FastAPI app + startup
├── requirements.txt
├── .env.example               ← Copy to .env and fill in
├── init_db.py                 ← One-time DB + table creation
├── create_sample_input.py     ← Generates sample_input.xlsx
│
├── database/
│   ├── connection.py          ← SQLAlchemy engine + get_db()
│   ├── models.py              ← Book, Chapter ORM models
│   └── schemas.py             ← Pydantic request/response schemas
│
├── services/
│   ├── llm_service.py         ← All OpenAI calls + prompt templates
│   ├── outline_service.py     ← Stage 1 business logic
│   ├── chapter_service.py     ← Stage 2 business logic + context chaining
│   ├── compilation_service.py ← Stage 3 .docx builder
│   ├── notification_service.py← SMTP email helpers
│   └── excel_service.py       ← Excel reader
│
├── routers/
│   ├── books.py               ← CRUD + Excel import
│   ├── outline.py             ← /generate-outline, /regenerate-outline
│   ├── chapters.py            ← /chapters/* (init, generate, regenerate)
│   ├── compilation.py         ← /compile, /download
│   └── workflow.py            ← /workflow/{id}/auto-advance
│
└── output/                    ← Generated .docx files land here
```

---

## Setup

### 1. Prerequisites

- Python 3.11+
- PostgreSQL running locally
- OpenAI API key

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
copy .env.example .env   # Windows
# or
cp .env.example .env     # Linux/macOS
```

Edit `.env`:

```env
DATABASE_URL=postgresql://postgres:yourpassword@localhost:5432/book_generation
OPENAI_API_KEY=sk-...
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=you@gmail.com
SMTP_PASSWORD=your-app-password       # Gmail App Password
NOTIFICATION_EMAIL=editor@domain.com
```

> **Tip:** SMTP fields are optional. If left empty, email notifications print to the console instead of being sent.

### 4. Initialise the database

```bash
python init_db.py
```

This creates the `book_generation` database (if it doesn't exist) and all tables.

### 5. Start the server

```bash
uvicorn main:app --reload --port 8000
```

Open Swagger UI: **http://localhost:8000/docs**

---

## API Reference

### Books

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/books/` | Create a single book |
| `POST` | `/books/import-excel` | Bulk import from `.xlsx` |
| `GET` | `/books/` | List all books |
| `GET` | `/books/{id}` | Get book + chapters |
| `PUT` | `/books/{id}` | Update notes / gate status |
| `DELETE` | `/books/{id}` | Delete book and chapters |

### Stage 1 — Outline

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/books/{id}/generate-outline` | Generate outline from title + pre-notes |
| `POST` | `/books/{id}/regenerate-outline` | Regenerate with `notes_on_outline_after` |

### Stage 2 — Chapters

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/books/{id}/chapters/initialize` | Parse outline → create chapter rows |
| `POST` | `/books/{id}/chapters/generate-next` | Generate the next pending chapter |
| `POST` | `/books/{id}/chapters/{cid}/generate` | Generate a specific chapter |
| `POST` | `/books/{id}/chapters/{cid}/regenerate` | Regenerate with `chapter_notes` |
| `GET` | `/books/{id}/chapters` | List all chapters |
| `GET` | `/books/{id}/chapters/{cid}` | Get a chapter |
| `PUT` | `/books/{id}/chapters/{cid}` | Update notes / gate status |

### Stage 3 — Compilation

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/books/{id}/compile` | Compile all chapters to `.docx` |
| `GET` | `/books/{id}/download` | Download the compiled `.docx` |

### Workflow (auto-pilot)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/workflow/{id}/auto-advance` | Advance pipeline one step automatically |
| `GET` | `/workflow/{id}/status` | Human-readable pipeline status |

---

## Step-by-step Walkthrough

### Option A — Manual (full control)

```bash
# 1. Create a sample Excel and import it
python create_sample_input.py
# Upload sample_input.xlsx via POST /books/import-excel (Swagger UI)

# 2. Generate outline  (book id = 1)
curl -X POST http://localhost:8000/books/1/generate-outline

# 3. Review outline in GET /books/1, then approve
curl -X PUT http://localhost:8000/books/1 \
  -H "Content-Type: application/json" \
  -d '{"status_outline_notes": "no_notes_needed"}'

# 4. Initialise chapters
curl -X POST http://localhost:8000/books/1/chapters/initialize

# 5. Generate chapters (repeat until all_complete)
curl -X POST http://localhost:8000/books/1/chapters/generate-next

# 6. Approve a chapter
curl -X PUT http://localhost:8000/books/1/chapters/1 \
  -H "Content-Type: application/json" \
  -d '{"chapter_notes_status": "no_notes_needed"}'

# 7. Compile
curl -X PUT http://localhost:8000/books/1 \
  -H "Content-Type: application/json" \
  -d '{"final_review_notes_status": "no_notes_needed"}'
curl -X POST http://localhost:8000/books/1/compile

# 8. Download
curl -o book.docx http://localhost:8000/books/1/download
```

### Option B — Auto-advance (minimal interaction)

Set all gate fields to `no_notes_needed` once you approve each stage, then simply keep calling:

```bash
curl -X POST http://localhost:8000/workflow/1/auto-advance
```

The endpoint advances one step per call and tells you what it did and what's needed next.

---

## Database Schema

### `books`

| Column | Type | Notes |
|--------|------|-------|
| id | int PK | |
| title | varchar(500) | Required |
| notes_on_outline_before | text | Editor pre-notes; required to generate outline |
| outline | text | GPT-generated |
| notes_on_outline_after | text | Editor post-review notes |
| status_outline_notes | varchar(50) | `yes` / `no` / `no_notes_needed` |
| final_review_notes | text | |
| final_review_notes_status | varchar(50) | `yes` / `no` / `no_notes_needed` |
| book_output_status | varchar(50) | Pipeline stage tracker |
| docx_path | varchar(1000) | Absolute path to compiled file |
| created_at / updated_at | timestamptz | |

### `chapters`

| Column | Type | Notes |
|--------|------|-------|
| id | int PK | |
| book_id | int FK → books | |
| chapter_number | int | 1-based ordering |
| title | varchar(500) | |
| content | text | Full GPT-generated chapter |
| summary | text | GPT summary stored for context chaining |
| chapter_notes_status | varchar(50) | `yes` / `no` / `no_notes_needed` |
| chapter_notes | text | Editor notes for (re)generation |
| status | varchar(50) | `pending` / `draft` / `regenerated` / `approved` |
| created_at / updated_at | timestamptz | |

---

## Chapter Context Chaining

Before generating Chapter N, the system:

1. Queries all chapters where `chapter_number < N` and `summary IS NOT NULL`
2. Formats them as:
   ```
   Chapter 1 — Introduction:
   <summary text>

   ---

   Chapter 2 — The Early Years:
   <summary text>
   ```
3. Injects this block into the GPT prompt:
   > *"Using the following chapter summaries, write Chapter N of the book titled X…"*

Summaries are stored per chapter in `chapters.summary` so they survive server restarts and can be re-used without calling the LLM again.

---

## Gate Status Reference

All three status fields follow the same pattern:

| Value | Meaning |
|-------|---------|
| `yes` | Editor wants to add notes before proceeding — system waits, sends notification |
| `no` | Default / paused state — no action taken |
| `no_notes_needed` | Approved — system advances to the next step |

---

## Notification Events

| Event | Trigger |
|-------|---------|
| Outline ready | After outline generation or regeneration |
| Waiting for notes | When gate = `yes` but no notes provided |
| Chapter ready | After each chapter generation |
| Book compiled | After successful `.docx` compilation |
| Error | On any unhandled exception |

---

## Design Decisions

- **PostgreSQL over Supabase** — local Postgres is simpler for development; the SQLAlchemy ORM means switching to Supabase Postgres requires only a `DATABASE_URL` change.
- **GPT-4o** — used for all generation tasks (outline, chapter, summary, outline-parse) because its instruction-following is reliable and context window is large enough for full-book context.
- **Summaries, not full chapters** — passing full previous chapters as context would exceed token limits quickly; summarising each chapter keeps the context compact and relevant.
- **No background tasks** — generation calls are synchronous by design so the API response always contains the result. For very long books, swap to `BackgroundTasks` or Celery + Redis without changing any service code.
- **Modular services** — all LLM prompts live in `llm_service.py` and all business logic in stage-specific service files, so you can swap OpenAI for another model by editing one file.
