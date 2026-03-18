"""
VoC pipeline: Requirements 1.1–1.4 only.

  1.1 Agent Scraping: Web-scraping tools (Playwright, BeautifulSoup) to fetch reviews from product URLs.
  1.2 Weekly Automation: Scheduler runs weekly ingestion cycle.
  1.3 Incremental Sampling: Identify only new reviews; output sample log of new reviews (delta pipeline proof).
  1.4 Agent Data Management: Clean scraped data (Rating, Title, Text, Date, Product ID) and append to SQLite/CSV.

The workflow is controlled by the orchestration layer (voc_agent.orchestration),
which coordinates the scraping method and pipeline steps.
"""
from typing import Optional

from voc_agent.orchestration import run_workflow


def run_full_pipeline(
    urls: Optional[list[str]] = None,
    max_per_product: int = 100,
    sort_by: Optional[str] = None,
    rating_low: Optional[int] = None,
    rating_high: Optional[int] = None,
    save_raw_json: bool = True,
    export_csv_after_ingest: bool = True,
    run_id: Optional[str] = None,
    since_iso: Optional[str] = None,
) -> dict:
    """
    Requirement 1.1 + 1.4: Scrape from product URLs → clean data → SQLite + CSV.
    Requirement 1.3: On weekly run (no urls), output sample log of new reviews (delta proof).

    Delegates to the orchestration layer, which coordinates the scraping method
    (from_urls vs from_products) and runs the full workflow.
    """
    return run_workflow(
        urls=urls,
        max_per_product=max_per_product,
        sort_by=sort_by,
        rating_low=rating_low,
        rating_high=rating_high,
        save_raw_json=save_raw_json,
        export_csv_after_ingest=export_csv_after_ingest,
        run_id=run_id,
        since_iso=since_iso,
    )


def run_weekly_pipeline() -> dict:
    """
    Requirement 1.2: Weekly ingestion cycle (scheduler runs this).
    Uses configured PRODUCTS URLs; fetches all reviews (no max, no rating filter) → 1.4 SQLite/CSV → 1.3 delta sample log.
    """
    return run_full_pipeline(
        urls=None,
        max_per_product=10000,
        rating_low=None,
        rating_high=None,
        save_raw_json=True,
        export_csv_after_ingest=True,
    )
