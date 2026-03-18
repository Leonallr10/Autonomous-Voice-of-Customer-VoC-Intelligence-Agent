# VoC Pipeline Flow

The system works as follows:

```
Amazon/Flipkart URL
        │
        ▼
Python Scraper (Playwright / BeautifulSoup)
        │
        ▼
Raw Reviews
        │
        ▼
SQLite / CSV Storage
        │
        ▼
LLM Analysis (Gemini API)
Sentiment + Theme Tagging
        │
        ▼
Database Update
        │
        ▼
Weekly Scheduler
        │
        ▼
Reports + Conversational Agent
```

## Step-by-step mapping

| Step | What happens | Code / Script |
|------|----------------|----------------|
| **Amazon/Flipkart URL** | Input: product page URL(s) from `.env` (`VOC_AMAZON_URL_1`, etc.) or interactive/CLI | `run_pipeline.py --interactive` or `run_pipeline.py --url "..."` |
| **Python Scraper** | Playwright (Amazon JS-rendered pages) or BeautifulSoup; fetches review HTML and parses to structured rows | `voc_agent.tools.scraping`: `scrape_from_urls()`, `scrape_product_reviews()` |
| **Raw Reviews** | Persisted as JSON in `data/scraped/` (e.g. `pipeline_raw_<run_id>.json`) | `voc_agent.tools.scraped_json.save_scraped_json_to_path()` |
| **SQLite / CSV Storage** | Reviews ingested into `data/voc_reviews.db`; optional CSV export to `data/exports/` | `voc_agent.tools.ingestion`: `ingest_reviews_to_db()`, `export_reviews_to_csv()` |
| **LLM Analysis** | Gemini (or OpenAI) API: sentiment Positive/Negative/Neutral + theme tags per review | `voc_agent.tools.analysis`: `analyze_reviews_sentiment_themes()` |
| **Database Update** | Sentiment and themes written back to SQLite per review | `voc_agent.db.set_review_analysis()` |
| **Weekly Scheduler** | Cron/APScheduler runs the full pipeline on a schedule (e.g. Mondays 09:00) | `voc_agent.scheduler`, `scripts/run_weekly.py` |
| **Reports + Agent** | Global and Weekly Delta action reports in `reports/`; conversational agent queries DB | `voc_agent.tools.reports`, `scripts/run_agent_cli.py` |

## How to run the full pipeline

- **Pipeline (scrape + store + CSV + analysis; no reports by default):**  
  `python scripts/run_pipeline.py`  
  Add `--reports` to also generate Global and Weekly reports (slower).

- **With URLs from .env:**  
  `python scripts/run_pipeline.py`

- **With interactive prompts (URLs, max reviews, sort):**  
  `python scripts/run_pipeline.py --interactive`

- **With CLI URLs:**  
  `python scripts/run_pipeline.py --url "https://www.amazon.in/..." --max 100 --sort recent`

- **Weekly report only (last 7 days of reviews):**  
  `python scripts/run_weekly_report.py`  
  Writes `reports/weekly_delta_YYYY_MM_DD.md`. Run separately so the main pipeline stays fast.

- **Weekly run (once):**  
  `python scripts/run_weekly.py`

- **Weekly scheduler (repeating):**  
  `python -m voc_agent.scheduler`

- **Conversational agent (after pipeline has run):**  
  `python scripts/run_agent_cli.py "Your question here"`

## Report files (PRD structure)

- **Global:** `reports/global_action_items.md` — Dataset Overview, Sentiment by Product, Theme Distribution, Competitor Comparison, Top Complaints, Top Praises, Action Items by Team, Evidence.
- **Weekly:** `reports/weekly_delta_YYYY_MM_DD.md` — Weekly Summary, Theme Trends, Emerging Complaints/Praise, Weekly Action Items, Evidence.
