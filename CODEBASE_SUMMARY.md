# Autonomous Voice of Customer — Codebase Summary (Detailed)

This document summarizes the **entire codebase**: purpose, architecture, modules, data flow, and entry points.

---

## 1. Project purpose

**Autonomous Voice of Customer (VoC) Intelligence Agent** — an AI agent that:

1. **Ingests** public e-commerce reviews (Amazon/Flipkart) via web scraping or sample data.
2. **Stores** them in SQLite with incremental/delta handling and optional CSV export.
3. **Analyzes** each review with an LLM (Gemini or OpenAI): sentiment (Positive/Negative/Neutral) and theme tagging.
4. **Reports** actionable insights: Global Action Item Report and Weekly Delta Report (by Product, Marketing, Support, QA).
5. **Answers** natural-language questions **grounded only in the database** (no hallucination).

**Tech stack:** Python 3.11+, SQLite, Playwright + BeautifulSoup for scraping, Gemini or OpenAI-compatible LLM, APScheduler for weekly runs.

---

## 2. High-level architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  ENTRY POINTS (scripts/)                                                     │
│  run_pipeline.py | run_scrape_interactive.py | run_agent_cli.py |           │
│  run_weekly_report.py | report_generator.py | seed_initial_data.py |         │
│  run_weekly.py | run_tests.py | test_live_scrape.py | check_api_key.py       │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  CORE (voc_agent/)                                                           │
│  agent.py ............ Orchestration: full pipeline + conversational agent   │
│  config.py ............ Paths, env, PRODUCTS, REVIEW_THEMES, DEPARTMENTS     │
│  db.py ............... SQLite schema, insert/get_reviews, analysis storage  │
│  llm.py ............... Unified LLM: OpenAI or Gemini (chat_completion)       │
│  scheduler.py ......... APScheduler weekly job → run_weekly_pipeline         │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  TOOLS (voc_agent/tools/)                                                    │
│  scraping.py ......... Amazon/Flipkart scrape (Playwright/BeautifulSoup)     │
│  scraped_json.py ..... ScrapeHero-style JSON save/load (data/scraped/)        │
│  ingestion.py ........ DB ingest, CSV export, delta log                     │
│  analysis.py ......... LLM sentiment + theme tagging                         │
│  reports.py .......... Global/Weekly/Run reports (tables + LLM action items) │
│  gemini_reports.py ... Gemini 2.5 Flash direct API for rich reports          │
│  sample_data.py ...... Generate sample reviews for seeding                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  DATA & OUTPUT                                                               │
│  data/voc_reviews.db ..... SQLite (reviews + review_analysis)                │
│  data/scraped/ ........... Raw JSON per product/run                           │
│  data/exports/ ........... CSV per product                                   │
│  reports/ ................ global_action_items.md, weekly_delta_*.md,       │
│                              run_report_<run_id>.md                          │
│  logs/delta/ ............. delta_sample_<run_id>.jsonl                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Directory and file layout

| Path | Role |
|------|------|
| **voc_agent/** | Main package |
| **voc_agent/config.py** | All configuration: paths (DATA_DIR, REPORTS_DIR, DB_PATH, SCRAPED_JSON_DIR, CSV_EXPORT_DIR, DELTA_LOG_DIR), API keys (GEMINI_API_KEY, OPENAI_API_KEY), PRODUCTS dict (master_buds_1, master_buds_max with amazon_url/flipkart_url from env), REVIEW_THEMES, DEPARTMENTS, USE_LIVE_URLS_ONLY. Loads `.env` via dotenv. |
| **voc_agent/db.py** | SQLite: `reviews` (id, product_id, external_id, rating, title, text, review_date, source, scraped_at, created_at) and `review_analysis` (review_id, sentiment, themes, analyzed_at). Functions: init_db, get_connection, insert_review, insert_reviews_batch, set_review_analysis, get_existing_external_ids, get_reviews (with product_id/since_scraped_at/limit, JOINs analysis), get_reviews_for_analysis (unanalyzed only), run_query, count_reviews. |
| **voc_agent/llm.py** | Single entry: `chat_completion(messages, max_tokens)`. Uses GEMINI_API_KEY → Google `genai` (Gemini), else OPENAI_API_KEY → OpenAI client. Gemini path builds one prompt from messages and retries on 429. |
| **voc_agent/agent.py** | **Pipeline:** `run_full_pipeline(urls, max_per_product, sort_by, rating_low, rating_high, save_raw_json, export_csv_after_ingest, generate_reports)` — scrape → save raw JSON → ingest → (optional delta log) → analyze → reports (run + global + weekly). **Conversational agent:** `run_agent(user_message)` with TOOLS_SCHEMA (scrape_reviews, ingest_reviews, get_new_reviews_since, log_delta_sample, analyze_sentiment_themes, generate_global_report, generate_weekly_delta_report, query_database, list_reviews, count_reviews, export_reviews_csv); uses OpenAI function calling or Gemini ReAct-style tool loop. **Weekly:** `run_weekly_pipeline()` calls run_full_pipeline with urls=None. |
| **voc_agent/scheduler.py** | BlockingScheduler with cron (default Mon 09:00, overridable via VOC_CRON_WEEKLY). Job runs `run_weekly_pipeline()`. |
| **voc_agent/tools/scraping.py** | **Amazon:** `_extract_asin_from_amazon_url`, `extract_product_name_from_amazon_url`. Parse: `_parse_rating_from_text`, `_parse_amazon_reviews_from_html` (data-hook review, review-body, review-title, etc.). **Fetch:** `fetch_reviews_amazon_playwright(url, product_id, max_reviews, sort_by, rating_low, rating_high)` — Playwright Chromium, product-reviews URL, scroll, then filter/sort by rating range; returns list of dicts or `{_error}`. `fetch_reviews_from_url` dispatches to Playwright for Amazon or httpx for others. **Scrape:** `scrape_product_reviews(product_key, max_per_product, sort_by, rating_low, rating_high)` uses PRODUCTS URLs; `scrape_from_urls(urls, ...)` returns (reviews_by_product, source_urls, errors). |
| **voc_agent/tools/scraped_json.py** | ScrapeHero schema: title, content, date, variant, images, verified, author, rating, product, url. `to_scrapehero_row(review, product_name, source_url)` normalizes internal → ScrapeHero. `save_scraped_json(reviews_by_product, source_urls)` → one JSON file per product in data/scraped/. `save_scraped_json_to_path(..., filepath)` → single JSON file. `load_scraped_json(path)` → list of dicts (internal format). |
| **voc_agent/tools/ingestion.py** | `ingest_reviews_to_db(reviews_by_product)` → insert via db.insert_reviews_batch per product. `get_new_reviews_since(since_iso)` → get_reviews(since_scraped_at=since_iso). CSV: `export_reviews_to_csv(product_id, product_ids, limit, product_id_to_name, since_scraped_at)` → data/exports/<product_name>.csv with columns s.no, product name, rating, title, text, review_date, source, scraped_at, sentiment, themes. `log_delta_sample(new_reviews, run_id)` → logs/delta/delta_sample_<run_id>.jsonl. |
| **voc_agent/tools/analysis.py** | `_analyze_single_review(text, title, rating, themes_list)` → calls LLM for one line "SENTIMENT|Theme1, Theme2", fallback by rating. `analyze_reviews_sentiment_themes(limit)` → get_reviews_for_analysis(limit), then set_review_analysis per review. |
| **voc_agent/tools/reports.py** | Helpers: _dataset_overview, _sentiment_by_product, _theme_distribution, _competitor_comparison, _top_complaints, _top_praises, _evidence_block. `_call_llm_action_items(scope, reviews_summary, departments)` → LLM for Product/Marketing/Support/QA bullets. `_build_global_report_md(reviews, title, now)` → full markdown sections. **Reports:** `generate_run_report(reviews, run_id)` → reports/run_report_<run_id>.md. `generate_global_action_report(product_id)` → reports/global_action_items.md (if GEMINI_API_KEY and reviews, uses gemini_reports.generate_global_report_gemini; else built-in MD). `generate_weekly_delta_report(since_iso, product_id)` → reports/weekly_delta_YYYY_MM_DD.md (if GEMINI_API_KEY uses gemini_reports.generate_weekly_report_gemini; else built-in MD with theme trends, emerging complaints/praise, LLM action items). |
| **voc_agent/tools/gemini_reports.py** | Gemini 2.5 Flash REST API (httpx). THEMES + THEME_KEYWORDS for keyword-based theme classification when DB has no themes. `_compute_stats(reviews)` → sentiment by product, theme_sentiment, product_theme_scores, complaint/praise samples, evidence. `_compute_weekly_delta(this_week, prev_reviews)` → theme_trends (mentions + % change). `_call_gemini(api_key, prompt)`. Prompts: `_build_global_prompt`, `_build_weekly_prompt` (structured Markdown sections). `generate_global_report_gemini(reviews, api_key, reports_dir)` → reports/global_action_items.md. `generate_weekly_report_gemini(this_week_reviews, prev_reviews, api_key, reports_dir)` → reports/weekly_delta_YYYY_MM_DD.md. |
| **voc_agent/tools/sample_data.py** | `generate_sample_reviews(product_id, count, start_date_days_ago)` → list of dicts (product_id, external_id, rating, title, text, review_date, source). `get_initial_sample_reviews(total_target)` → {product_id: [reviews]} for both PRODUCTS. `generate_sample_reviews_scrapehero_format`, `save_sample_scraped_json(total_target)` → data/scraped/ JSON files. |
| **scripts/run_pipeline.py** | Main CLI: --interactive (prompt URLs, max, rating range), --url/--max/--rating-low/--rating-high/--sort, --reports. Calls run_full_pipeline; prints summary, scrape_errors, and report paths. |
| **scripts/run_scrape_interactive.py** | Prompts: Amazon URLs, max reviews, rating range, results filename. Calls scrape_from_urls, saves main + weekly JSON to data/scraped/. No DB/LLM. |
| **scripts/run_agent_cli.py** | Runs run_agent(query) — query from argv or stdin. |
| **scripts/run_weekly_report.py** | --days N (default 7). Loads reviews since (now - days), runs analysis on unanalyzed, generates weekly delta report. |
| **scripts/report_generator.py** | Standalone Gemini reports: --json or DB, --global-only/--weekly-only, --out, --days. Uses GEMINI_API_KEY from config. |
| **scripts/run_weekly.py** | Single invocation of run_weekly_pipeline() (no scheduler). |
| **scripts/seed_initial_data.py** | seed_initial_data.py [N]: get_initial_sample_reviews(N), ingest, analyze, generate_global_action_report. |
| **scripts/seed_sample_json.py** | Writes sample ScrapeHero JSON to data/scraped/; optional --ingest. |
| **scripts/test_live_scrape.py** | Live scrape test: scrape_product_reviews, ingest, analyze, global + weekly reports. |
| **scripts/run_tests.py** | Test suite: DB init, seed, count, analysis, global report, agent query, weekly report; optional --scrape. |
| **scripts/check_api_key.py** | Validates API key (Gemini/OpenAI) from env. |

---

## 4. Data flow (end-to-end)

1. **Input:** Amazon/Flipkart product URL(s) from .env, interactive prompt, or CLI.
2. **Scrape:** Playwright opens product-reviews page (or product page fallback), scrolls to load more; BeautifulSoup parses `data-hook="review"`, review-body, title, rating, date. Optional rating filter (e.g. 1–4 stars) applied after fetch. Output: `{ product_id: [ { product_id, external_id, rating, title, text, review_date, source, ... } ] }`.
3. **Raw persistence:** Optional: save to data/scraped/pipeline_raw_<run_id>.json (ScrapeHero-style via scraped_json).
4. **Ingest:** insert_reviews_batch per product; UNIQUE(product_id, external_id) avoids duplicates. scraped_at = now.
5. **CSV export:** Optional: export_reviews_to_csv (by product, filename = product name) to data/exports/.
6. **Delta log:** For non-URL runs, get_new_reviews_since(since_iso) and log_delta_sample to logs/delta/.
7. **Analysis:** get_reviews_for_analysis(limit) → for each, LLM returns "SENTIMENT|Theme1,Theme2" → set_review_analysis(review_id, sentiment, themes).
8. **Reports:**  
   - **Run report:** This run’s reviews only → reports/run_report_<run_id>.md.  
   - **Global:** All reviews in DB → reports/global_action_items.md (Gemini 2.5 Flash if key set, else built-in).  
   - **Weekly:** Reviews with scraped_at >= since_iso (default 7 days ago) → reports/weekly_delta_YYYY_MM_DD.md (Gemini or built-in).
9. **Conversational agent:** User question → agent chooses tools (query_database, list_reviews, count_reviews, generate_*_report, etc.) → answers using only DB/report data.

---

## 5. Configuration (.env)

- **LLM:** GEMINI_API_KEY and/or OPENAI_API_KEY (or OPENCLAW_*). VOC_LLM_PROVIDER, VOC_LLM_MODEL.
- **Products:** VOC_AMAZON_URL_1, VOC_AMAZON_URL_2, VOC_FLIPKART_URL_1, VOC_FLIPKART_URL_2.
- **Behavior:** VOC_USE_LIVE_URLS_ONLY=1 (no sample fallback when scrape returns 0), VOC_CRON_WEEKLY (cron expression for scheduler).

---

## 6. Key design decisions

- **Deduplication:** (product_id, external_id) unique; external_id = hash(product_id|title|text[:200]|date).
- **Two report paths:** Built-in (tables + LLM action items via voc_agent.llm) and Gemini 2.5 Flash (gemini_reports.py) when GEMINI_API_KEY set; 429 falls back to built-in.
- **Scrape errors:** scrape_from_urls returns (reviews, source_urls, errors); pipeline prints errors and can still generate reports from existing DB when 0 scraped.
- **Agent:** OpenAI function calling vs Gemini ReAct (TOOL_CALL / FINAL) in one code path via _execute_tool and message loop.

---

## 7. Document references

- **README.md** — Setup, pipeline flow, usage, project layout.
- **docs/PIPELINE.md** — Step-by-step pipeline mapping and commands.
- **COMMANDS_AND_TESTS.md** — All commands and test options.
- **DEMO.md** — Demo flow for scheduled run and reports.
- **SOUL.md** — Product vision and principles.
- **docs/GEMINI_QUOTA_AND_BILLING.md** — Gemini rate limits and billing.

This file (CODEBASE_SUMMARY.md) is the single detailed technical summary of the whole codebase.
