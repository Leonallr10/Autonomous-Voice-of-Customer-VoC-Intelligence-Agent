"""Seed initial dataset (Requirement 1.4): sample reviews → SQLite. No analysis or reports."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voc_agent.db import init_db, count_reviews
from voc_agent.tools.sample_data import get_initial_sample_reviews
from voc_agent.tools.ingestion import ingest_reviews_to_db


if __name__ == "__main__":
    target = int(sys.argv[1]) if len(sys.argv) > 1 else 800
    init_db()
    data = get_initial_sample_reviews(total_target=target)
    summary = ingest_reviews_to_db(data)
    print("Ingestion:", summary)
    print("Total reviews:", count_reviews())
