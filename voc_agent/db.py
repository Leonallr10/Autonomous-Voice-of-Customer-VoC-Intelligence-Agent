"""SQLite schema and data access for VoC reviews."""
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional
from voc_agent.config import DB_PATH

# Requirement 1.4: Agent Data Management — Rating, Title, Text, Date, Product ID
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    external_id TEXT,
    rating INTEGER,
    title TEXT,
    text TEXT NOT NULL,
    review_date TEXT,
    source TEXT,
    scraped_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(product_id, external_id)
);
CREATE INDEX IF NOT EXISTS idx_reviews_product ON reviews(product_id);
CREATE INDEX IF NOT EXISTS idx_reviews_scraped_at ON reviews(scraped_at);
CREATE INDEX IF NOT EXISTS idx_reviews_external_id ON reviews(product_id, external_id);
"""


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    db_path = db_path or DB_PATH
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[Path] = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


def insert_review(
    product_id: str,
    title: str,
    text: str,
    rating: Optional[int] = None,
    review_date: Optional[str] = None,
    source: Optional[str] = None,
    external_id: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> Optional[int]:
    """Insert a review. Returns review id or None if duplicate."""
    conn = get_connection(db_path)
    scraped_at = datetime.utcnow().isoformat() + "Z"
    created_at = scraped_at
    try:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO reviews (product_id, external_id, rating, title, text, review_date, source, scraped_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (product_id, external_id or "", rating, title or "", text, review_date, source or "scraper", scraped_at, created_at),
        )
        conn.commit()
        if cur.rowcount:
            return cur.lastrowid
        cur = conn.execute("SELECT id FROM reviews WHERE product_id = ? AND external_id = ?", (product_id, external_id or ""))
        row = cur.fetchone()
        return row["id"] if row else None
    finally:
        conn.close()


def insert_reviews_batch(rows: list[dict], db_path: Optional[Path] = None) -> tuple[int, int]:
    """Insert many reviews. Returns (inserted_count, skipped_duplicate_count)."""
    conn = get_connection(db_path)
    now = datetime.utcnow().isoformat() + "Z"
    inserted = 0
    skipped = 0
    try:
        for r in rows:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO reviews (product_id, external_id, rating, title, text, review_date, source, scraped_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    r.get("product_id", ""),
                    r.get("external_id", ""),
                    r.get("rating"),
                    r.get("title", ""),
                    r.get("text", ""),
                    r.get("review_date"),
                    r.get("source", "scraper"),
                    now,
                    now,
                ),
            )
            if cur.rowcount:
                inserted += 1
            else:
                skipped += 1
        conn.commit()
        return inserted, skipped
    finally:
        conn.close()


def get_existing_external_ids(product_id: str, db_path: Optional[Path] = None) -> set[str]:
    conn = get_connection(db_path)
    try:
        cur = conn.execute("SELECT external_id FROM reviews WHERE product_id = ? AND external_id != ''", (product_id,))
        return {row["external_id"] for row in cur.fetchall()}
    finally:
        conn.close()


def get_reviews(
    product_id: Optional[str] = None,
    since_scraped_at: Optional[str] = None,
    limit: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> list[dict]:
    conn = get_connection(db_path)
    try:
        q = "SELECT * FROM reviews WHERE 1=1"
        params = []
        if product_id:
            q += " AND product_id = ?"
            params.append(product_id)
        if since_scraped_at:
            q += " AND scraped_at >= ?"
            params.append(since_scraped_at)
        q += " ORDER BY scraped_at DESC"
        if limit:
            q += " LIMIT ?"
            params.append(limit)
        cur = conn.execute(q, params)
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def run_query(sql: str, params: tuple = (), db_path: Optional[Path] = None) -> list[dict]:
    """Run a read-only SELECT and return rows as dicts."""
    conn = get_connection(db_path)
    try:
        cur = conn.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def count_reviews(product_id: Optional[str] = None, db_path: Optional[Path] = None) -> int:
    conn = get_connection(db_path)
    try:
        if product_id:
            cur = conn.execute("SELECT COUNT(*) FROM reviews WHERE product_id = ?", (product_id,))
        else:
            cur = conn.execute("SELECT COUNT(*) FROM reviews")
        return cur.fetchone()[0]
    finally:
        conn.close()
