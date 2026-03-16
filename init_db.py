"""
init_db.py

Creates the PostgreSQL database and all tables.
Run once, before starting the server for the first time.

Usage:
    python init_db.py
"""
import os
import sys

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "")
if not DATABASE_URL:
    print("ERROR: DATABASE_URL is not set. Copy .env.example to .env and fill in your credentials.")
    sys.exit(1)

# Attempt to auto-create the database if it doesn't exist
try:
    import psycopg2
    from psycopg2 import sql
    from urllib.parse import urlparse

    parsed = urlparse(DATABASE_URL)
    db_name = parsed.path.lstrip("/")
    admin_url = DATABASE_URL.replace(f"/{db_name}", "/postgres")

    conn = psycopg2.connect(admin_url)
    conn.autocommit = True
    cur = conn.cursor()

    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
    if not cur.fetchone():
        cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
        print(f"Database '{db_name}' created.")
    else:
        print(f"Database '{db_name}' already exists.")

    cur.close()
    conn.close()
except Exception as e:
    print(f"Note: Could not auto-create database (you may need to create it manually): {e}")

# Create all tables via SQLAlchemy
from database.connection import engine
from database.models import Base  # noqa: F401 — import registers all models

Base.metadata.create_all(bind=engine)
print("All tables created (or verified) successfully.")
print("\nYou can now start the server:")
print("    uvicorn main:app --reload --port 8000")
