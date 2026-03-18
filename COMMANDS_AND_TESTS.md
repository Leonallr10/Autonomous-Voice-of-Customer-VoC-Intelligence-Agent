# Commands to Run & Test Cases

After adding your API key to `.env`, run the following in order.

---

## 1. One-time setup (from project root)

```powershell
cd "d:\Leonal\Autonomous Voice of Customer"
.venv\Scripts\activate
pip install -r requirements.txt
```

*(If you already did this, skip.)*

---

## 2. Seed the database and generate first report

Loads ~800 sample reviews, runs sentiment/theme analysis, and creates the first Global Action report.

```powershell
python scripts/seed_initial_data.py 800
```

**What to check:**
- No errors.
- Output shows `Ingestion: {...}`, `Total reviews: 800` (or similar), `Analysis: {analyzed: ..., failed: ...}`, and `Global report: ...\reports\global_action_items_....md`.
- File exists: `data\voc_reviews.db`.
- File exists: `reports\global_action_items_all_*.md` (open it to see Product / Marketing / Support / QA sections).

---

## 3. Run automated test suite

Runs 6 tests: DB+seed, count per product, analysis, global report, agent query, weekly delta report.

```powershell
python scripts/run_tests.py
```

**What to check:**
- All 6 show `[PASS]`.
- If any `[FAIL]`, check that `.env` has `OPENAI_API_KEY` or `OPENCLAW_API_KEY` (and optionally `OPENCLAW_OPENAI_BASE_URL`).

---

## 4. Conversational agent (manual test cases)

Run the agent with different queries to verify grounding and behavior.

**Command (one query):**
```powershell
python scripts/run_agent_cli.py "Your question here"
```

**Command (interactive prompt):**
```powershell
python scripts/run_agent_cli.py
```
Then type a question and press Enter.

**Suggested test cases:**

| # | Test case | Command | What to check |
|---|-----------|---------|----------------|
| 1 | Total review count | `python scripts/run_agent_cli.py "How many reviews do we have in total?"` | Reply gives a number that matches DB (e.g. 800). |
| 2 | Per-product count | `python scripts/run_agent_cli.py "How many reviews per product?"` | Reply mentions Master Buds 1 and Master Buds Max with counts. |
| 3 | Comparative (comfort/ANC) | `python scripts/run_agent_cli.py "What does Master Buds Max do better than Master Buds 1 on comfort and ANC?"` | Answer is based on themes/sentiment in the data, not generic. |
| 4 | Negative themes | `python scripts/run_agent_cli.py "What are the top themes in negative reviews for Master Buds Max?"` | Reply lists themes (e.g. Battery, Comfort) and is grounded in data. |
| 5 | No hallucination | `python scripts/run_agent_cli.py "What did customer John say about delivery?"` | Agent should say it cannot find a specific customer or that data doesn’t support that. |

---

## 5. Weekly pipeline (delta + reports)

Runs one full weekly cycle: scrape/sample delta → ingest → delta log → analysis → both reports.

```powershell
python scripts/run_weekly.py
```

**What to check:**
- Script finishes without errors.
- `logs\delta\delta_sample_*.jsonl` exists (delta proof).
- `reports\global_action_items_*.md` and `reports\weekly_delta_action_items_*.md` are created/updated.
- Printed summary shows `run_id`, `new_reviews_count`, `global_report`, `weekly_report`.

---

## 6. Testing with real Amazon/Flipkart URLs (no sample data)

To use **only** live product page URLs (no sample data fallback):

1. **Set URLs in `.env`** (you already have VOC_AMAZON_URL_1 and VOC_AMAZON_URL_2 set):
   - `VOC_AMAZON_URL_1` = full Amazon product page for first product  
   - `VOC_AMAZON_URL_2` = full Amazon product page for second product  
   - Optional: `VOC_FLIPKART_URL_1`, `VOC_FLIPKART_URL_2`

2. **Run the live-URL test script** (scrapes → ingests → analysis → reports; never loads sample data):
   ```powershell
   python scripts/test_live_scrape.py
   ```
   - **First time:** install Playwright’s browser: `pip install playwright` then `playwright install chromium`.
   - If you see **0 reviews**, the browser may not be installed or Amazon may be blocking; use sample data for demos if needed.
   - If you get reviews, they are ingested and reports are generated.

3. **Optional: make the weekly pipeline use only live URLs** (no sample fallback when scrape returns 0):
   - In `.env` add: `VOC_USE_LIVE_URLS_ONLY=1`
   - Then: `python scripts/run_weekly.py`  
   - With this set, if the scraper gets 0 reviews, the pipeline will not load sample data; you’ll see “scraped 0” in the summary.

---

## 7. Optional: run scheduler (repeating weekly)

Runs the same pipeline on a schedule (default: Mondays 09:00). Stop with Ctrl+C.

```powershell
python -m voc_agent.scheduler
```

---

## Quick reference

| Goal | Command |
|------|--------|
| First-time setup + data + report | `python scripts/seed_initial_data.py 800` |
| Run all automated tests | `python scripts/run_tests.py` |
| Ask the agent one question | `python scripts/run_agent_cli.py "question"` |
| Interactive agent | `python scripts/run_agent_cli.py` |
| One weekly run | `python scripts/run_weekly.py` |
| Weekly scheduler | `python -m voc_agent.scheduler` |
| Test with live Amazon/Flipkart URLs only | `python scripts/test_live_scrape.py` |
