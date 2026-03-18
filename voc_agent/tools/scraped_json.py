"""
ScrapeHero-style scraped data: store in data/scraped/ as JSON.
Schema: title, content, date, variant, images, verified, author, rating, product, url
Ref: https://github.com/scrapehero-code/amazon-review-scraper
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from voc_agent.config import SCRAPED_JSON_DIR, PRODUCTS

# ScrapeHero / amazon-review-scraper column set
SCRAPED_JSON_FIELDS = [
    "title", "content", "date", "variant", "images", "verified", "author", "rating", "product", "url"
]


def to_scrapehero_row(
    review: dict,
    product_name: str,
    source_url: str = "",
) -> dict:
    """
    Convert our internal review dict to ScrapeHero-style row.
    Handles both internal format (title, text, review_date, rating, ...) and already-ScrapeHero format.
    """
    if "content" in review and review.get("product"):
        row = {k: review.get(k, "") for k in SCRAPED_JSON_FIELDS}
        if source_url and not row.get("url"):
            row["url"] = source_url
        return row
    # Internal format -> ScrapeHero
    rating = review.get("rating")
    if isinstance(rating, (int, float)):
        rating = f"{rating}.0"
    elif rating is None:
        rating = ""
    images = review.get("images")
    if isinstance(images, list):
        images = "\n".join(images) if images else ""
    elif images is None:
        images = ""
    return {
        "title": review.get("title") or "",
        "content": review.get("text") or review.get("content") or "",
        "date": review.get("review_date") or review.get("date") or "",
        "variant": review.get("variant") or "",
        "images": images,
        "verified": review.get("verified") or "",
        "author": review.get("author") or "",
        "rating": str(rating) if rating else "",
        "product": product_name,
        "url": review.get("url") or source_url,
    }


def _product_display_name(product_id: str) -> str:
    """Resolve product_id to display name (from PRODUCTS or product_id)."""
    if isinstance(product_id, str) and product_id in PRODUCTS:
        return PRODUCTS[product_id].get("name", product_id)
    if isinstance(product_id, str):
        for _pid, info in PRODUCTS.items():
            if info.get("product_id") == product_id:
                return info.get("name", product_id)
    return str(product_id)


def save_scraped_json(
    reviews_by_product: dict,
    source_urls: Optional[dict] = None,
) -> list[Path]:
    """
    Save scraped reviews to data/scraped/ as JSON (one file per product).
    Each file contains a list of objects with keys: title, content, date, variant, images, verified, author, rating, product, url.
    Returns list of written file paths.
    """
    source_urls = source_urls or {}
    SCRAPED_JSON_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M")
    paths = []
    for product_id, reviews in reviews_by_product.items():
        product_name = _product_display_name(product_id)
        url = source_urls.get(product_id, "")
        rows = [to_scrapehero_row(r, product_name, url) for r in reviews if isinstance(r, dict) and "_error" not in r]
        if not rows:
            continue
        path = SCRAPED_JSON_DIR / f"{product_id}_{ts}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False)
        paths.append(path)
    return paths


def save_scraped_json_to_path(
    reviews_by_product: dict,
    source_urls: Optional[dict],
    filepath: Path,
) -> Path:
    """
    Save all scraped reviews to a single JSON file at the given path.
    File contains a list of ScrapeHero-style rows (title, content, date, variant, images, verified, author, rating, product, url).
    Returns the written path.
    """
    source_urls = source_urls or {}
    filepath = Path(filepath)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    if filepath.suffix.lower() != ".json":
        filepath = filepath.with_suffix(".json")
    all_rows = []
    for product_id, reviews in reviews_by_product.items():
        product_name = _product_display_name(product_id)
        url = source_urls.get(product_id, "")
        for r in reviews:
            if not isinstance(r, dict) or "_error" in r:
                continue
            all_rows.append(to_scrapehero_row(r, product_name, url))
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(all_rows, f, indent=2, ensure_ascii=False)
    return filepath


def load_scraped_json(path: Path) -> list[dict]:
    """
    Load a ScrapeHero-style JSON file and return list of reviews in our internal format
    (for DB insert: product_id, external_id, rating, title, text, review_date, source, ...).
    product_id is inferred from filename (e.g. master_buds_1_20260307_1200.json) or from row "product".
    """
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)
    stem = path.stem
    default_product_id = stem.rsplit("_", 2)[0] if stem.count("_") >= 2 else "unknown"
    out = []
    for i, r in enumerate(rows):
        rating_raw = r.get("rating") or ""
        try:
            rating = int(float(str(rating_raw).split()[0])) if rating_raw else None
        except (ValueError, IndexError):
            rating = None
        product_name = r.get("product") or ""
        product_id = default_product_id
        for pid, info in PRODUCTS.items():
            if (info.get("name") or "").lower() == (product_name or "").lower():
                product_id = info.get("product_id", pid)
                break
        if product_id == "unknown" and product_name:
            product_id = product_name.lower().replace(" ", "_")
        text = r.get("content") or ""
        external_id = f"json_{path.stem}_{i}_{hash(text[:100]) % 10**8}"
        out.append({
            "product_id": product_id,
            "external_id": external_id,
            "rating": rating,
            "title": r.get("title") or "",
            "text": text,
            "review_date": r.get("date") or "",
            "source": "scraped_json",
            "variant": r.get("variant"),
            "author": r.get("author"),
            "verified": r.get("verified"),
            "url": r.get("url"),
        })
    return out
