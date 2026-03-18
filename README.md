<<<<<<< HEAD
# Autonomous Voice of Customer (VoC) Intelligence Agent

An autonomous, coding-level AI agent that ingests, processes, and analyzes **public e-commerce reviews** to generate structured product and competitor intelligence. It runs on a weekly schedule to scrape new reviews, manage its own SQLite database, and output actionable insights for Product, Marketing, and Support teams.

**Tech stack:** Python 3.11+, SQLite/CSV, OpenAI-compatible LLM API (OpenClaw/ClawdBot) with **Tool Use / Function Calling**.

---

## Features

- **Agent-driven data pipeline**: Web-scraping tools (BeautifulSoup/httpx) to fetch reviews from product URLs; incremental ingestion into SQLite; delta sampling with proof log.
- **Weekly automation**: Scheduler (APScheduler, Cron, or GitHub Actions) for a weekly ingestion and report cycle.
- **NLP & themes**: Sentiment (Positive/Negative/Neutral) and predefined theme tagging (Sound Quality, Battery Life, Comfort/Fit, App Experience, Price/Value, Delivery, Build Quality, ANC).
- **Action item reports**: Global and Weekly Delta reports segmented by Product, Marketing, Support, and QA.
- **Conversational querying**: “Voice of Customer Analyst” agent answers questions **grounded only in the managed database** to avoid hallucination.

---

## Setup

### 1. Clone and install

```bash
cd "Autonomous Voice of Customer"
python -m venv .venv
.venv\Scripts\activate   # Windows
# source .venv/bin/activate  # Linux/macOS
pip install -r requirements.txt
# For Amazon scraping (reviews are JS-rendered), install Playwright's browser:
playwright install chromium
```

### 2. Environment variables

Copy `.env.example` to `.env` and set **one** of:

- **Gemini (recommended):** `GEMINI_API_KEY` from [Google AI Studio](https://aistudio.google.com/app/apikey), and optionally `VOC_LLM_PROVIDER=gemini`, `VOC_LLM_MODEL=gemini-1.5-flash`.
- **OpenAI:** `OPENCLAW_OPENAI_BASE_URL` (or `OPENAI_BASE_URL`), `OPENCLAW_API_KEY` (or `OPENAI_API_KEY`), and optionally `VOC_LLM_MODEL=gpt-4o-mini`.

Optional: **`VOC_AMAZON_URL_1`** / **`VOC_FLIPKART_URL_2`** for live scraping, **`VOC_CRON_WEEKLY`** for schedule.

### 3. Initialize database and seed (optional)

```bash
python scripts/seed_initial_data.py 800
```

This creates `data/voc_reviews.db`, seeds ~800 sample reviews, runs sentiment/theme analysis, and generates an initial Global Action Item report in `reports/`.

---

## Pipeline flow

The system runs in this order: **URL → Scraper (Playwright/BeautifulSoup) → Raw reviews (JSON) → SQLite/CSV → LLM (Gemini) sentiment + theme tagging → DB update → Weekly scheduler → Reports + Conversational agent.** See [docs/PIPELINE.md](docs/PIPELINE.md) for the full diagram and step mapping.

- **Pipeline (fast, no reports):** `python scripts/run_pipeline.py` — scrape, store, export CSV, analyze. Add `--reports` to also generate Global + Weekly reports.
- **Weekly report only (last 7 days):** `python scripts/run_weekly_report.py` — analyzes reviews from the last 7 days and writes `reports/weekly_delta_YYYY_MM_DD.md`.
- **Scrape-only with prompts:** `python scripts/run_scrape_interactive.py` (saves main + weekly JSON only; no DB/LLM).

---

## Usage

### Conversational agent (query grounded in DB)

```bash
python scripts/run_agent_cli.py "What does Master Buds Max do better than Master Buds 1 on comfort and ANC?"
# or
python scripts/run_agent_cli.py
# then type your question at the prompt.
```

### Run weekly pipeline once

```bash
python scripts/run_weekly.py
```

This will: scrape (or load sample delta if no URLs), ingest, log delta sample, run analysis, and optionally reports. For **reports only** (no scrape): run `python scripts/run_weekly_report.py` for the weekly delta, or use pipeline with `--reports` for both global and weekly.

### Scheduler (APScheduler)

```bash
python -m voc_agent.scheduler
```

Runs the weekly pipeline on a cron schedule (default: Mondays 09:00). Configure with `VOC_CRON_WEEKLY` (e.g. `0 9 * * 1`).

### GitHub Actions (weekly run)

Use a workflow that runs `scripts/run_weekly.py` on a schedule, e.g.:

```yaml
on:
  schedule:
    - cron: '0 9 * * 1'
jobs:
  voc-weekly:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install -r requirements.txt
      - run: python scripts/run_weekly.py
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

---

## Scraped data (JSON)

Scraped reviews are stored in **`data/scraped/`** as JSON files (one per product per run), using the [ScrapeHero-style](https://github.com/scrapehero-code/amazon-review-scraper) columns: **title, content, date, variant, images, verified, author, rating, product, url.**

- Live scrape: `scrape_product_reviews()` writes `data/scraped/<product_id>_<timestamp>.json`.
- Sample data in the same format: `python scripts/seed_sample_json.py 500` (optionally add `--ingest` to load into SQLite).

---

## Project layout

| Path | Description |
|------|-------------|
| `voc_agent/` | Agent, tools, DB, config, scheduler |
| `voc_agent/agent.py` | LLM agent loop with function calling and tool definitions |
| `voc_agent/tools/` | Scraping, ingestion, analysis, reports, sample data, scraped_json |
| `data/scraped/` | JSON files of scraped reviews (ScrapeHero column set) |
| `voc_agent/db.py` | SQLite schema and access |
| `scripts/run_weekly.py` | One-off weekly pipeline |
| `scripts/run_agent_cli.py` | Conversational CLI |
| `scripts/seed_sample_json.py` | Generate sample JSON in data/scraped/ (optional --ingest) |
| `scripts/seed_initial_data.py` | Seed DB and generate first report |
| `data/` | SQLite DB, CSV exports |
| `reports/` | Global and Weekly Delta action item reports (Markdown) |
| `logs/delta/` | Delta sample logs (proof of new reviews per run) |
| `SOUL.md` | Agent identity, personality, and instructions |

---

## Deliverables (PRD)

1. **Code repository**: This repo (Python scheduler, agent framework, tool definitions).
2. **Documentation**: This README (setup, env vars, scheduler, usage).
3. **Agent identity**: `SOUL.md`.
4. **Initial dataset**: After `scripts/seed_initial_data.py`, `data/voc_reviews.db` and optional CSV under `data/exports/`.
5. **Delta proof**: `logs/delta/delta_sample_<run_id>.jsonl` after each weekly run.
6. **Automated reports**: `reports/global_action_items_*.md` and `reports/weekly_delta_action_items_*.md`.
7. **Demo**: See `DEMO.md` (and optional Loom link) for scheduled run, reports, and conversational querying.

---

## Data privacy

Only **publicly available** review data is used. No proprietary or internal company data is processed.
=======
>>>>>>> 692025c345d1898311ac25a8038edbe5ea1bbb59
"# Autonomous-Voice-of-Customer-VoC-Intelligence-Agent" 
