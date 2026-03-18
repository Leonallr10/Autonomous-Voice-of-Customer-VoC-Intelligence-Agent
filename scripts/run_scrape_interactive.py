"""
Interactive scrape: prompt for Amazon URLs and results filename. Fetches all reviews (no max, no rating filter).
Saves main scraped data to a user-specified filename and weekly data to a separate filename.
Run: python scripts/run_scrape_interactive.py
"""
import sys
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voc_agent.config import SCRAPED_JSON_DIR
from voc_agent.tools.scraping import scrape_from_urls
from voc_agent.tools.scraped_json import save_scraped_json_to_path

# Fetch all reviews: no max limit, no rating filter
FETCH_ALL_MAX_REVIEWS = 10000


def prompt_amazon_urls() -> list[str]:
    """Prompt for Amazon product URL(s). Comma-separated or one per line."""
    print("\nAmazon Product URLs *")
    print("  (One or more URLs, separated by commas)")
    while True:
        line = input("  URL(s): ").strip()
        if not line:
            continue
        urls = [p.strip() for p in line.split(",") if p.strip()]
        if urls:
            return urls
    return []


def prompt_results_filename() -> str:
    """Prompt for results filename (without path; .json added if missing)."""
    print("\nResults Filename *")
    print("  (Main scraped data will be saved as this name; weekly data as <name>_weekly_<date>.json)")
    while True:
        raw = input("  Filename (e.g. amazon_reviews_20260307): ").strip()
        if raw:
            return raw.replace(" ", "_")
        print("  Enter a non-empty filename.")


def main():
    print("VoC — Interactive scrape (fetch all reviews)")
    urls = prompt_amazon_urls()
    results_filename = prompt_results_filename()

    base = Path(results_filename)
    if base.suffix.lower() == ".json":
        base = base.with_suffix("")
    base_name = base.name or "scraped"

    main_path = SCRAPED_JSON_DIR / f"{base_name}.json"
    weekly_date = datetime.now(timezone.utc).strftime("%Y%m%d")
    weekly_path = SCRAPED_JSON_DIR / f"{base_name}_weekly_{weekly_date}.json"

    print("\nScraping (all reviews, no rating filter)...")
    print(f"  URLs: {len(urls)}")
    reviews_by_product, source_urls, scrape_errors = scrape_from_urls(
        urls,
        max_per_product=FETCH_ALL_MAX_REVIEWS,
        rating_low=None,
        rating_high=None,
    )
    total = sum(len(r) for r in reviews_by_product.values())
    if total == 0:
        if scrape_errors:
            print("  Scrape errors:")
            for e in scrape_errors:
                print(f"    {e}")
        print("  No reviews scraped. Check URLs, Playwright install (pip install playwright && playwright install chromium), and try again.")
        sys.exit(1)

    save_scraped_json_to_path(reviews_by_product, source_urls, main_path)
    print(f"  Saved main results: {main_path} ({total} reviews)")

    save_scraped_json_to_path(reviews_by_product, source_urls, weekly_path)
    print(f"  Saved weekly data:  {weekly_path}")

    print("\nDone.")


if __name__ == "__main__":
    main()
