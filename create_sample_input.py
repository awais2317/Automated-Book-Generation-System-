"""
create_sample_input.py

Run this script once to create a sample Excel input file for testing.

Usage:
    python create_sample_input.py
"""
from services.excel_service import create_sample_excel

if __name__ == "__main__":
    create_sample_excel("sample_input.xlsx")
    print("Done. Upload sample_input.xlsx via POST /books/import-excel")
