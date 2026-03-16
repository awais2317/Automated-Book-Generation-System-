"""
Excel input service.

Reads book inputs from a local .xlsx / .xls file.
Expected columns: title, notes_on_outline_before (optional)
"""
import os
from typing import List

import pandas as pd


def read_books_from_excel(file_path: str) -> List[dict]:
    """
    Parse the Excel file and return a list of book dicts.
    Rows with an empty title are silently skipped.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Excel file not found: {file_path}")

    df = pd.read_excel(file_path, engine="openpyxl")

    if "title" not in df.columns:
        raise ValueError("Excel file must contain a 'title' column.")

    books: List[dict] = []
    for _, row in df.iterrows():
        title = str(row["title"]).strip() if pd.notna(row.get("title")) else ""
        if not title or title.lower() == "nan":
            continue

        notes = (
            str(row["notes_on_outline_before"]).strip()
            if "notes_on_outline_before" in df.columns and pd.notna(row.get("notes_on_outline_before"))
            else None
        )
        books.append({"title": title, "notes_on_outline_before": notes})

    return books


def create_sample_excel(file_path: str) -> None:
    """Write a sample input Excel to *file_path* for quick testing."""
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Books"

    headers = ["title", "notes_on_outline_before"]
    ws.append(headers)

    rows = [
        [
            "The Art of Modern Leadership",
            "Focus on servant leadership in tech companies. "
            "Include real-world examples from Silicon Valley startups. "
            "Target audience: mid-level managers transitioning to senior roles.",
        ],
        [
            "Introduction to Machine Learning",
            "Target complete beginners — no math background assumed. "
            "Include practical Python code examples using scikit-learn. "
            "Each chapter should end with a hands-on mini-project.",
        ],
    ]
    for row in rows:
        ws.append(row)

    # Auto-size columns
    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 80)

    wb.save(file_path)
    print(f"Sample Excel created at: {file_path}")
