"""
Run VoC pipeline (Requirements 1.1–1.4): scrape → SQLite/CSV → delta log (weekly).

  1.1 Scraping from product URLs (Playwright/BeautifulSoup)
  1.4 Clean data (Rating, Title, Text, Date, Product ID) → SQLite + CSV
  1.3 On weekly run: sample log of new reviews in logs/delta/

Usage:
  python scripts/run_pipeline.py                     # URLs from .env (VOC_AMAZON_URL_1, etc.)
  python scripts/run_pipeline.py --interactive      # prompt for URLs only (fetches all reviews)
  python scripts/run_pipeline.py --url "https://..."
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voc_agent.agent import run_full_pipeline


# Fetch all reviews: no max limit, no rating filter
FETCH_ALL_MAX_REVIEWS = 10000

def main():
    urls = None
    sort_by = None

    if "--interactive" in sys.argv:
        scripts_dir = Path(__file__).resolve().parent
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        from run_scrape_interactive import prompt_amazon_urls
        urls = prompt_amazon_urls()
        print("\nRunning pipeline (fetch all reviews → SQLite/CSV)...\n")
    else:
        i = 1
        while i < len(sys.argv):
            if sys.argv[i] == "--url" and i + 1 < len(sys.argv):
                urls = urls or []
                urls.append(sys.argv[i + 1])
                i += 2
                continue
            if sys.argv[i] == "--sort" and i + 1 < len(sys.argv):
                sort_by = sys.argv[i + 1]
                i += 2
                continue
            i += 1

    summary = run_full_pipeline(
        urls=urls,
        max_per_product=FETCH_ALL_MAX_REVIEWS,
        sort_by=sort_by if sort_by in ("recent", "helpful", "rating_high", "rating_low") else None,
        rating_low=None,
        rating_high=None,
        save_raw_json=True,
        export_csv_after_ingest=True,
    )
    print("Pipeline summary:", summary)
    if summary.get("scrape_errors"):
        print("\nScrape errors:")
        for e in summary["scrape_errors"]:
            print(f"  - {e}")
    return 0 if summary.get("steps") else 1


if __name__ == "__main__":
    sys.exit(main())
