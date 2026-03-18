"""Generate sample public-style reviews for Master Buds 1 and Master Buds Max (initial dataset).
ScrapeHero-style columns: title, content, date, variant, images, verified, author, rating, product, url."""
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from voc_agent.config import PRODUCTS, SCRAPED_JSON_DIR

# Used only for sample data variety (not stored in DB for Requirements 1.1–1.4)
SAMPLE_THEMES = ["Sound Quality", "Battery Life", "Comfort/Fit", "App Experience", "Price/Value", "Delivery", "Build Quality", "ANC"]

SAMPLE_AUTHORS = ["Diane J.", "Alex M.", "Sam R.", "Jordan K.", "Casey L.", "Riley W.", "Morgan P.", "Blair T.", "E. Diaz", "Angel B."]
SAMPLE_VARIANTS = ["Black", "White", "Silver", "Blue", "Size: One Size", "Color: Black"]

SAMPLE_TITLES_POSITIVE = [
    "Great sound and comfort",
    "Best buy for the price",
    "Solid build, long battery",
    "ANC works well",
    "Comfortable for long use",
]
SAMPLE_TITLES_NEGATIVE = [
    "Left earbud stopped working",
    "Battery drains too fast",
    "Uncomfortable after an hour",
    "ANC is weak",
    "App keeps disconnecting",
]
SAMPLE_BODIES = [
    "Sound quality is clear and bass is good. Use them daily for commute.",
    "Battery lasts as advertised. Case is compact.",
    "Fit is secure. Good for gym and running.",
    "App is easy to use. EQ helps tune the sound.",
    "Price was fair during sale. Happy with the purchase.",
    "Delivery was fast. Packing was good.",
    "Build feels premium. No creaks.",
    "ANC blocks most of the office noise. Very useful.",
    "After a week the right bud sometimes doesn't connect.",
    "Wish the battery lasted longer on a single charge.",
    "Ear tips hurt after 2 hours. Maybe need different size.",
    "App crashes when opening settings.",
    "For the price expected better ANC.",
    "Delivery was delayed by 3 days.",
    "Hinge of the case feels loose.",
]


def generate_sample_reviews(
    product_id: str,
    count: int = 500,
    start_date_days_ago: int = 90,
) -> list[dict]:
    """Generate count sample reviews for product_id with varied sentiment and themes."""
    reviews = []
    for i in range(count):
        is_positive = random.random() > 0.35
        titles = SAMPLE_TITLES_POSITIVE if is_positive else SAMPLE_TITLES_NEGATIVE
        title = random.choice(titles)
        body = random.choice(SAMPLE_BODIES)
        if not is_positive:
            body = body + " " + random.choice(SAMPLE_BODIES[-7:])
        rating = random.randint(4, 5) if is_positive else random.randint(1, 3)
        days_ago = random.randint(0, start_date_days_ago)
        review_date = (datetime.utcnow() - timedelta(days=days_ago)).strftime("%Y-%m-%d")
        themes = random.sample(SAMPLE_THEMES, k=random.randint(1, 3))
        external_id = f"sample_{product_id}_{i}_{hash(body[:50]) % 10**8}"
        reviews.append({
            "product_id": product_id,
            "external_id": external_id,
            "rating": rating,
            "title": title,
            "text": body,
            "review_date": review_date,
            "source": "sample",
        })
    return reviews


def get_initial_sample_reviews(total_target: int = 800) -> dict:
    """
    Return { product_id: [reviews] } for both products, ~total_target reviews combined.
    Use for initial dataset (500-1000 per PRD).
    """
    pids = [p["product_id"] for p in PRODUCTS.values()]
    per_product = max(400, total_target // len(pids))
    out = {}
    for pid in pids:
        out[pid] = generate_sample_reviews(pid, count=per_product)
    return out


def generate_sample_reviews_scrapehero_format(
    product_id: str,
    product_name: str,
    count: int = 100,
    start_date_days_ago: int = 90,
    base_url: str = "",
) -> list[dict]:
    """
    Generate sample reviews in ScrapeHero/amazon-review-scraper column format:
    title, content, date, variant, images, verified, author, rating, product, url
    """
    rows = []
    for i in range(count):
        is_positive = random.random() > 0.35
        titles = SAMPLE_TITLES_POSITIVE if is_positive else SAMPLE_TITLES_NEGATIVE
        title = random.choice(titles)
        body = random.choice(SAMPLE_BODIES)
        if not is_positive:
            body = body + " " + random.choice(SAMPLE_BODIES[-7:])
        rating = random.randint(4, 5) if is_positive else random.randint(1, 3)
        days_ago = random.randint(0, start_date_days_ago)
        dt = datetime.utcnow() - timedelta(days=days_ago)
        date_str = dt.strftime("%d %b %Y")
        rows.append({
            "title": title,
            "content": body,
            "date": date_str,
            "variant": random.choice(SAMPLE_VARIANTS) if random.random() > 0.5 else "",
            "images": "",
            "verified": "Yes" if random.random() > 0.3 else "",
            "author": random.choice(SAMPLE_AUTHORS),
            "rating": f"{rating}.0",
            "product": product_name,
            "url": base_url or f"https://www.amazon.in/dp/sample-{product_id}",
        })
    return rows


def save_sample_scraped_json(total_target: int = 500) -> list[Path]:
    """
    Generate sample data in ScrapeHero format and save to data/scraped/ as JSON.
    Returns list of written file paths.
    """
    SCRAPED_JSON_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M")
    paths = []
    for key, info in PRODUCTS.items():
        pid = info["product_id"]
        name = info.get("name", pid)
        url = info.get("amazon_url") or info.get("flipkart_url") or ""
        per_product = max(250, total_target // len(PRODUCTS))
        rows = generate_sample_reviews_scrapehero_format(pid, name, count=per_product, base_url=url)
        path = SCRAPED_JSON_DIR / f"sample_{pid}_{ts}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False)
        paths.append(path)
    return paths
