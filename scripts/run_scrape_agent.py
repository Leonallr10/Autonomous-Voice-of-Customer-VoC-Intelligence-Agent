"""
Auto-scrape agent: scrape Amazon product reviews with a maximum of 1000 reviews per product.

Pagination uses page number URLs (pageNumber=2, 3, ...), e.g.:
  Page 1: https://www.amazon.in/product-reviews/{ASIN}/ref=cm_cr_dp_d_show_all_btm?ie=UTF8
  Page 2: https://www.amazon.in/product-reviews/{ASIN}/ref=cm_cr_arp_d_paging_btm_next_2?ie=UTF8&pageNumber=2
  Page 3: https://www.amazon.in/product-reviews/{ASIN}/ref=cm_cr_arp_d_paging_btm_next_3?ie=UTF8&pageNumber=3
  ...

Usage:
  python scripts/run_scrape_agent.py                    # prompt for URLs
  python scripts/run_scrape_agent.py --interactive        # same
  python scripts/run_scrape_agent.py --url "https://www.amazon.in/.../dp/B0GDQ28DY5/..."
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voc_agent.agent import run_full_pipeline
from voc_agent.tools.scraping import AGENT_MAX_REVIEWS


def prompt_amazon_urls() -> list[str]:
    """Prompt for Amazon product URL(s). Comma-separated."""
    print("\nAmazon Product URLs * (one or more, comma-separated)")
    while True:
        line = input("  URL(s): ").strip()
        if not line:
            continue
        urls = [p.strip() for p in line.split(",") if p.strip()]
        if urls:
            return urls
    return []


def main():
    urls = []
    i = 1
    while i < len(sys.argv):
        if sys.argv[i] == "--url" and i + 1 < len(sys.argv):
            urls.append(sys.argv[i + 1])
            i += 2
            continue
        i += 1
    if not urls:
        urls = prompt_amazon_urls()

    if not urls:
        print("No URLs provided.")
        return 1

    print(f"\nRunning scrape agent (max {AGENT_MAX_REVIEWS} reviews per product, pageNumber=2,3,...)...\n")
    summary = run_full_pipeline(
        urls=urls,
        max_per_product=AGENT_MAX_REVIEWS,
        sort_by=None,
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
