"""
LLM Service — wraps all OpenAI calls.

All prompts are defined here so they can be tuned independently of
the business-logic services that call them.
"""
import json
import os

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")


# ─── Internal helper ─────────────────────────────────────────────────────────

def _chat(prompt: str, temperature: float = 0.7) -> str:
    response = _client.chat.completions.create(
        model=_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
    )
    return response.choices[0].message.content.strip()


# ─── Outline ─────────────────────────────────────────────────────────────────

def generate_outline(title: str, notes: str = "") -> str:
    """Generate a full book outline from a title and optional pre-notes."""
    notes_section = f"\nEditor Notes (incorporate these):\n{notes}\n" if notes else ""
    prompt = f"""You are an expert book author and developmental editor.

Generate a detailed, professional book outline for the following title.
{notes_section}
Book Title: {title}

Requirements:
- Clearly numbered chapters (at least 6–10 chapters)
- A brief paragraph for each chapter describing its scope and purpose
- Include Introduction and Conclusion sections
- Structure should read as a coherent narrative arc

Format:
## Introduction
[description]

## Chapter 1: [Title]
[description]

## Chapter 2: [Title]
[description]
...

## Conclusion
[description]
"""
    return _chat(prompt)


def regenerate_outline(title: str, previous_outline: str, notes_after: str) -> str:
    """Regenerate an outline, incorporating the editor's post-review notes."""
    prompt = f"""You are an expert book author and developmental editor.

The editor has reviewed the book outline below and provided feedback notes.
Regenerate the outline fully, incorporating ALL the feedback while keeping a clean structure.

Book Title: {title}

Previous Outline:
{previous_outline}

Editor Feedback:
{notes_after}

Produce the improved outline using the same chapter-heading format as before.
"""
    return _chat(prompt)


def parse_chapters_from_outline(outline: str, book_title: str) -> list[dict]:
    """
    Extract an ordered list of {chapter_number, title} dicts from a free-text outline.
    Returns an empty list if parsing fails.
    """
    prompt = f"""Extract the ordered list of chapters (including Introduction and Conclusion if present) from the book outline below.

Book Title: {book_title}

Outline:
{outline}

Return ONLY a valid JSON array. Each element must have:
  "chapter_number"  (integer, 1-based)
  "title"           (string)

Example:
[
  {{"chapter_number": 1, "title": "Introduction"}},
  {{"chapter_number": 2, "title": "The Early Years"}}
]

Return ONLY the JSON array — no markdown, no extra text.
"""
    raw = _chat(prompt, temperature=0.1)
    # Strip markdown code fences if the model wraps the JSON
    clean = raw.strip()
    if clean.startswith("```"):
        parts = clean.split("```")
        # Take the content between first and second fence
        clean = parts[1].lstrip("json").strip() if len(parts) > 1 else clean
    try:
        return json.loads(clean)
    except json.JSONDecodeError:
        return []


# ─── Chapter ─────────────────────────────────────────────────────────────────

def generate_chapter(
    book_title: str,
    chapter_number: int,
    chapter_title: str,
    outline: str,
    previous_summaries: str = "",
    notes: str = "",
) -> str:
    """Write a complete chapter, optionally using previous-chapter summaries and editor notes."""
    context_section = (
        f"\nSummaries of previous chapters (use for consistency):\n{previous_summaries}\n"
        if previous_summaries
        else ""
    )
    notes_section = f"\nEditor notes for this chapter (follow closely):\n{notes}\n" if notes else ""

    prompt = f"""You are a professional book author writing a chapter for a published work.

Book Title: {book_title}
Chapter {chapter_number}: {chapter_title}

Full Book Outline (for structural context):
{outline}
{context_section}{notes_section}
Write the complete chapter now. Requirements:
- Approximately 1 500–2 500 words
- Engaging, well-structured prose with clear paragraphs
- Maintain thematic consistency with the book outline
- Use sub-headings (## style) where appropriate
- Do NOT include "Chapter X:" in the very first line — start directly with the content
"""
    return _chat(prompt)


def generate_chapter_summary(
    chapter_number: int, chapter_title: str, content: str
) -> str:
    """Produce a concise summary of a chapter for use as context in subsequent chapters."""
    prompt = f"""Summarise the following book chapter in 2–3 concise paragraphs.
Focus on key ideas, arguments, events, or narrative developments that a subsequent chapter author would need to know.

Chapter {chapter_number}: {chapter_title}

{content}
"""
    return _chat(prompt, temperature=0.3)
