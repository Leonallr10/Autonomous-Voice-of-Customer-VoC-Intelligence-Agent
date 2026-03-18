"""Configuration for VoC pipeline (Requirements 1.1–1.4)."""
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"

DB_PATH = DATA_DIR / "voc_reviews.db"
CSV_EXPORT_DIR = DATA_DIR / "exports"
DELTA_LOG_DIR = LOGS_DIR / "delta"
SCRAPED_JSON_DIR = DATA_DIR / "scraped"

for d in (DATA_DIR, LOGS_DIR, CSV_EXPORT_DIR, DELTA_LOG_DIR, SCRAPED_JSON_DIR):
    d.mkdir(parents=True, exist_ok=True)

# 1.1 Product URLs for scraping (from .env or pass URLs to pipeline)
PRODUCTS = {
    "master_buds_1": {
        "name": "Master Buds 1",
        "product_id": "master_buds_1",
        "amazon_url": os.getenv("VOC_AMAZON_URL_1", ""),
        "flipkart_url": os.getenv("VOC_FLIPKART_URL_1", ""),
    },
    "master_buds_max": {
        "name": "Master Buds Max",
        "product_id": "master_buds_max",
        "amazon_url": os.getenv("VOC_AMAZON_URL_2", ""),
        "flipkart_url": os.getenv("VOC_FLIPKART_URL_2", ""),
    },
}
