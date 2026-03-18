"""VoC pipeline: Requirements 1.1–1.4 (scraping, weekly automation, delta log, SQLite/CSV)."""
from voc_agent.config import PROJECT_ROOT, DATA_DIR, DB_PATH, PRODUCTS
from voc_agent.db import init_db, get_connection, insert_review, get_reviews, run_query
from voc_agent.agent import run_full_pipeline, run_weekly_pipeline

__all__ = [
    "init_db",
    "get_connection",
    "insert_review",
    "get_reviews",
    "run_query",
    "run_full_pipeline",
    "run_weekly_pipeline",
    "PROJECT_ROOT",
    "DATA_DIR",
    "DB_PATH",
    "PRODUCTS",
]
