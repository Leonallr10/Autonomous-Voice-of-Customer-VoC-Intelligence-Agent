"""
Test pipeline with live Amazon/Flipkart URLs (Requirements 1.1, 1.4).
Set VOC_AMAZON_URL_1, VOC_AMAZON_URL_2 in .env. No analysis or reports.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voc_agent.config import PRODUCTS
from voc_agent.db import init_db, count_reviews
from voc_agent.tools.scraping import scrape_product_reviews
from voc_agent.tools.ingestion import ingest_reviews_to_db


def main():
    print("VoC — test with LIVE URLs (1.1 scrape → 1.4 SQLite)\n")
    for key, info in PRODUCTS.items():
        a = (info.get("amazon_url") or "").strip()
        f = (info.get("flipkart_url") or "").strip()
        print(f"  {info['product_id']}: Amazon={bool(a)}, Flipkart={bool(f)}")
    if not any((p.get("amazon_url") or p.get("flipkart_url") for p in PRODUCTS.values())):
        print("\n  No URLs set. Add VOC_AMAZON_URL_1, VOC_AMAZON_URL_2 to .env")
        sys.exit(1)

    print("\n1. Scraping...")
    scraped = scrape_product_reviews(max_per_product=100)
    total = sum(len(v) for v in scraped.values())
    for pid, reviews in scraped.items():
        print(f"   {pid}: {len(reviews)} reviews")
    if total == 0:
        print("\n   Got 0 reviews. Install: playwright install chromium")
        sys.exit(1)

    print("\n2. Ingesting into SQLite...")
    init_db()
    summary = ingest_reviews_to_db(scraped)
    print("   ", summary)
    print("   Total in DB:", count_reviews())
    print("\nDone. Data in data/voc_reviews.db and data/exports/ (run pipeline with --url for CSV export).")


if __name__ == "__main__":
    main()
