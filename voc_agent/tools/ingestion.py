"""Data ingestion: clean and append reviews to SQLite/CSV (Requirement 1.4)."""
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
import csv
import re

from voc_agent.config import DB_PATH, CSV_EXPORT_DIR, DELTA_LOG_DIR, PRODUCTS
from voc_agent.db import init_db, insert_reviews_batch, get_reviews, get_existing_external_ids


def _sanitize_filename(name: str) -> str:
    """Make a string safe for use as filename (no path chars, no empty)."""
    s = re.sub(r'[<>:"/\\|?*]', "_", (name or "export").strip())
    return s[:200] if s else "export"


def _product_id_to_name_map(product_id_to_name: Optional[dict] = None) -> dict:
    """Build product_id -> display name. Uses PRODUCTS config when product_id_to_name not provided."""
    if product_id_to_name:
        return dict(product_id_to_name)
    out = {}
    for key, info in PRODUCTS.items():
        pid = info.get("product_id", key)
        out[pid] = info.get("name", pid)
    return out


def ingest_reviews_to_db(reviews_by_product: dict) -> dict:
    """
    Clean and append reviews into SQLite.
    reviews_by_product: { product_id: [ { rating, title, text, review_date, source, external_id } ] }
    Returns { product_id: { inserted, skipped } }.
    """
    init_db()
    summary = {}
    for product_id, rows in reviews_by_product.items():
        if not rows:
            summary[product_id] = {"inserted": 0, "skipped": 0}
            continue
        inserted, skipped = insert_reviews_batch(rows, DB_PATH)
        summary[product_id] = {"inserted": inserted, "skipped": skipped}
    return summary


def get_new_reviews_since(since_iso: str, product_id: Optional[str] = None) -> list[dict]:
    """Return reviews scraped after since_iso (for weekly delta)."""
    return get_reviews(product_id=product_id, since_scraped_at=since_iso, db_path=DB_PATH)


# Requirement 1.4: Rating, Title, Text, Date, Product ID (+ source, scraped_at)
EXPORT_CSV_FIELDS = ["s.no", "product name", "product_id", "rating", "title", "text", "review_date", "source", "scraped_at"]


def export_reviews_to_csv(
    product_id: Optional[str] = None,
    product_ids: Optional[list[str]] = None,
    limit: Optional[int] = None,
    product_id_to_name: Optional[dict] = None,
    since_scraped_at: Optional[str] = None,
) -> list[Path]:
    """
    Export reviews to CSV in data/exports.
    Columns: s.no, product name, product_id, rating, title, text, review_date, source, scraped_at (Requirement 1.4).
    When since_scraped_at is set, only exports reviews from that time (this run only) so CSV matches scraped data.
    Returns list of written file paths.
    """
    name_map = _product_id_to_name_map(product_id_to_name)
    if product_ids:
        rows = []
        for pid in product_ids:
            rows.extend(get_reviews(
                product_id=pid, limit=limit, since_scraped_at=since_scraped_at, db_path=DB_PATH,
            ))
    else:
        rows = get_reviews(
            product_id=product_id, limit=limit, since_scraped_at=since_scraped_at, db_path=DB_PATH,
        )
    if not rows:
        CSV_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        path = CSV_EXPORT_DIR / f"{_sanitize_filename('reviews')}.csv"
        path.write_text(",".join(EXPORT_CSV_FIELDS) + "\n", encoding="utf-8")
        return [path]

    # Group by product_id for one file per product (filename = product name)
    by_product: dict[str, list] = {}
    for r in rows:
        pid = r.get("product_id", "")
        by_product.setdefault(pid, []).append(r)

    paths = []
    for pid, product_rows in by_product.items():
        product_name = name_map.get(pid, pid)
        fname = _sanitize_filename(product_name) + ".csv"
        path = CSV_EXPORT_DIR / fname
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(EXPORT_CSV_FIELDS)
            for sno, r in enumerate(product_rows, start=1):
                writer.writerow([
                    sno,
                    product_name,
                    r.get("product_id") or "",
                    r.get("rating"),
                    r.get("title") or "",
                    r.get("text") or "",
                    r.get("review_date") or "",
                    r.get("source") or "",
                    r.get("scraped_at") or "",
                ])
        paths.append(path)
    return paths


def log_delta_sample(new_reviews: list[dict], run_id: str) -> Path:
    """
    Requirement 1.3: Output a sample log of new reviews from current iteration (delta proof).
    """
    DELTA_LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = DELTA_LOG_DIR / f"delta_sample_{run_id}.jsonl"
    with open(path, "w", encoding="utf-8") as f:
        for r in new_reviews[:50]:  # sample up to 50
            line = (
                f'{{"id":{r.get("id")}, "product_id":"{r.get("product_id","")}", '
                f'"title":"{str(r.get("title",""))[:80]}", "scraped_at":"{r.get("scraped_at","")}"}}\n'
            )
            f.write(line)
    return path
