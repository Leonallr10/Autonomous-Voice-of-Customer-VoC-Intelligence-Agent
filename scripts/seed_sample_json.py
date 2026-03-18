"""
Generate sample scraped data in ScrapeHero format and save to data/scraped/ as JSON.
Columns: title, content, date, variant, images, verified, author, rating, product, url
Ref: https://github.com/scrapehero-code/amazon-review-scraper
Optionally load these JSON files into the SQLite DB.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voc_agent.config import SCRAPED_JSON_DIR
from voc_agent.tools.sample_data import save_sample_scraped_json
from voc_agent.tools.scraped_json import load_scraped_json
from voc_agent.db import init_db


def main():
    target = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    do_ingest = "--ingest" in sys.argv or "-i" in sys.argv

    print("Generating sample data (ScrapeHero columns) -> data/scraped/ ...")
    paths = save_sample_scraped_json(total_target=target)
    for p in paths:
        print("  ", p)

    if do_ingest:
        print("\nIngesting JSON files into SQLite...")
        from voc_agent.tools.ingestion import ingest_reviews_to_db
        init_db()
        for path in sorted(SCRAPED_JSON_DIR.glob("*.json")):
            rows = load_scraped_json(path)
            if not rows:
                continue
            by_product = {}
            for r in rows:
                pid = r["product_id"]
                by_product.setdefault(pid, []).append(r)
            summary = ingest_reviews_to_db(by_product)
            print(f"  {path.name}: {summary}")
    else:
        print("\nTo load these into the DB run: python scripts/seed_sample_json.py 500 --ingest")


if __name__ == "__main__":
    main()
