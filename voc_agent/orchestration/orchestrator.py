"""
Orchestration layer: controls the workflow of the VoC agent.

Coordinates:
- Scraping method (from URLs vs from configured PRODUCTS)
- Pipeline steps: scrape → save raw JSON → ingest to DB → export CSV → delta log (weekly)
"""
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

from voc_agent.config import (
    SCRAPED_JSON_DIR,
    CSV_EXPORT_DIR,
    DB_PATH,
    PRODUCTS,
)
from voc_agent.db import init_db
from voc_agent.tools.scraping import (
    scrape_product_reviews,
    scrape_from_urls,
    extract_product_name_from_amazon_url,
)
from voc_agent.tools.scraped_json import save_scraped_json_to_path
from voc_agent.tools.ingestion import (
    ingest_reviews_to_db,
    get_new_reviews_since,
    log_delta_sample,
    export_reviews_to_csv,
)


class ScrapeMethod(str, Enum):
    """How the orchestrator obtains review data."""

    FROM_URLS = "from_urls"       # Ad-hoc URLs provided at runtime
    FROM_PRODUCTS = "from_products"  # Configured PRODUCTS from config (weekly/scheduled)


class WorkflowStep(str, Enum):
    """Pipeline steps the orchestrator runs."""

    INIT_DB = "init_db"
    SCRAPE = "scrape"
    SAVE_RAW_JSON = "save_raw_json"
    INGEST = "ingest"
    EXPORT_CSV = "export_csv"
    DELTA_LOG = "delta_log"


class Orchestrator:
    """
    Orchestration layer that controls the agent workflow.

    Coordinates the scraping method and runs the full pipeline:
    scrape → (optional) save raw JSON → ingest to DB → export CSV → (weekly) delta log.
    """

    def __init__(
        self,
        default_scrape_method: ScrapeMethod = ScrapeMethod.FROM_PRODUCTS,
    ):
        self.default_scrape_method = default_scrape_method

    def _resolve_scrape_method(self, urls: Optional[list[str]]) -> ScrapeMethod:
        """Resolve which scraping method to use from input."""
        if urls:
            return ScrapeMethod.FROM_URLS
        return ScrapeMethod.FROM_PRODUCTS

    def _run_scrape(
        self,
        method: ScrapeMethod,
        urls: Optional[list[str]] = None,
        max_per_product: int = 100,
        sort_by: Optional[str] = None,
        rating_low: Optional[int] = None,
        rating_high: Optional[int] = None,
    ) -> tuple[dict, dict, dict, list[str]]:
        """
        Run the scraping step using the coordinated method.

        Returns:
            (reviews_by_product, source_urls, product_id_to_name, errors)
        """
        errors: list[str] = []
        if method == ScrapeMethod.FROM_URLS and urls:
            scraped, source_urls, errors = scrape_from_urls(
                urls,
                max_per_product=max_per_product,
                sort_by=sort_by,
                rating_low=rating_low,
                rating_high=rating_high,
            )
            product_id_to_name = {
                pid: extract_product_name_from_amazon_url(source_urls.get(pid, ""))
                for pid in scraped
            }
            return scraped, source_urls, product_id_to_name, errors

        # FROM_PRODUCTS: use configured PRODUCTS
        scraped = scrape_product_reviews(
            max_per_product=max_per_product,
            sort_by=sort_by,
            rating_low=rating_low,
            rating_high=rating_high,
        )
        source_urls = {
            info["product_id"]: (info.get("amazon_url") or info.get("flipkart_url") or "")
            for info in PRODUCTS.values()
        }
        product_id_to_name = {
            info["product_id"]: info.get("name", info["product_id"])
            for info in PRODUCTS.values()
        }
        return scraped, source_urls, product_id_to_name, errors

    def run(
        self,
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
        Execute the full workflow: coordinate scraping method, then run all steps.

        Returns a summary dict with run_id, steps, ingestion counts, paths, and any errors.
        """
        now = datetime.now(timezone.utc)
        run_id = run_id or now.strftime("%Y%m%d_%H%M")
        since_iso = since_iso or (now - timedelta(days=7)).strftime("%Y-%m-%dT00:00:00Z")
        summary = {"run_id": run_id, "since": since_iso, "steps": [], "scrape_method": None}

        # Step: init DB
        init_db()
        summary["steps"].append(WorkflowStep.INIT_DB.value)

        # Step: scrape (method coordinated here)
        method = self._resolve_scrape_method(urls)
        summary["scrape_method"] = method.value

        scraped, source_urls, product_id_to_name, scrape_errors = self._run_scrape(
            method,
            urls=urls,
            max_per_product=max_per_product,
            sort_by=sort_by,
            rating_low=rating_low,
            rating_high=rating_high,
        )

        total_scraped = sum(len(v) for v in scraped.values())
        if total_scraped == 0:
            summary["steps"].append(f"{WorkflowStep.SCRAPE.value}: 0 reviews")
            if scrape_errors:
                summary["scrape_errors"] = scrape_errors
            return summary

        summary["steps"].append(f"{WorkflowStep.SCRAPE.value}: {total_scraped} reviews")

        # Step: save raw JSON (optional)
        if save_raw_json and scraped:
            raw_path = SCRAPED_JSON_DIR / f"pipeline_raw_{run_id}.json"
            save_scraped_json_to_path(scraped, source_urls, raw_path)
            summary["raw_json"] = str(raw_path)
            summary["steps"].append(WorkflowStep.SAVE_RAW_JSON.value)

        # Step: ingest to DB
        run_start_iso = (now - timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%S") + "Z"
        ingest_reviews_to_db(scraped)
        summary["ingestion"] = {k: len(v) for k, v in scraped.items()}
        summary["steps"].append(WorkflowStep.INGEST.value)

        # Step: export CSV
        if export_csv_after_ingest:
            csv_paths = export_reviews_to_csv(
                product_ids=list(scraped.keys()),
                limit=total_scraped + 50,
                product_id_to_name=product_id_to_name,
                since_scraped_at=run_start_iso if urls else None,
            )
            summary["csv_export"] = [str(p) for p in csv_paths]
            summary["steps"].append(WorkflowStep.EXPORT_CSV.value)

        # Step: delta log (weekly run: no ad-hoc URLs)
        if not urls:
            new_reviews = get_new_reviews_since(since_iso)
            summary["new_reviews_count"] = len(new_reviews)
            log_delta_sample(new_reviews, run_id=run_id)
            summary["steps"].append(f"{WorkflowStep.DELTA_LOG.value} ({len(new_reviews)} new)")

        return summary


def run_workflow(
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
    Run the full workflow using the default orchestrator.

    Convenience function that creates an Orchestrator and runs it.
    """
    orchestrator = Orchestrator()
    return orchestrator.run(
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
