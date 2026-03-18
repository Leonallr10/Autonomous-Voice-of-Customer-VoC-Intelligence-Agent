# VoC Intelligence Agent — Demo Guide

This document describes how to demonstrate the **scheduled run**, **reports**, and **conversational querying** for the Autonomous Voice of Customer agent.

---

## 1. One-time setup and initial dataset

```bash
# From project root
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Edit .env: set OPENAI_API_KEY (or OPENCLAW_*)

python scripts/seed_initial_data.py 800
```

**Result:**

- `data/voc_reviews.db` created with ~800 sample reviews (Master Buds 1 and Master Buds Max).
- Sentiment and theme analysis applied.
- `reports/global_action_items_all_<timestamp>.md` — first Global Action Item report.

---

## 2. Scheduled / weekly run

**Option A — Single run (no scheduler):**

```bash
python scripts/run_weekly.py
```

**Result:**

- New reviews scraped or sample delta loaded → ingested into DB.
- `logs/delta/delta_sample_<run_id>.jsonl` — **delta proof** (sample of new reviews in this run).
- Sentiment/themes run on any unanalyzed reviews.
- `reports/global_action_items_*.md` and `reports/weekly_delta_action_items_*.md` updated.

**Option B — Scheduler (repeating weekly):**

```bash
python -m voc_agent.scheduler
```

Runs the same pipeline on a cron schedule (default: Mondays 09:00). Stop with Ctrl+C.

**Option C — GitHub Actions:**  
Add a workflow that runs `python scripts/run_weekly.py` on a cron (e.g. `0 9 * * 1`). See README.

---

## 3. Reports

- **Global Action Items**  
  Path: `reports/global_action_items_all_<timestamp>.md`  
  Content: Action items derived from **all** accumulated reviews, segmented by Product, Marketing, Support, QA.

- **Weekly Delta Action Items**  
  Path: `reports/weekly_delta_action_items_<timestamp>.md`  
  Content: Action items from **new reviews** since the last cutoff, with emphasis on sudden spikes in complaints or praise.

Open the `.md` files in any editor or viewer to show stakeholders.

---

## 4. Conversational querying (grounded answers)

```bash
python scripts/run_agent_cli.py "What does Product B do better than Product A on comfort and ANC?"
```

Or run without arguments and type questions at the prompt, e.g.:

- “How many reviews do we have per product?”
- “What are the top themes for negative reviews for Master Buds Max?”
- “Summarize delivery-related complaints.”

The agent uses **only** the SQLite database (reviews + analysis) to answer; it does not invent data.

---

## 5. Optional Loom / video demo

For a short demo video you can:

1. Show the repo and README.
2. Run `scripts/seed_initial_data.py 800` and open the generated report.
3. Run `scripts/run_weekly.py` and show `logs/delta/` and the new reports.
4. Run `scripts/run_agent_cli.py` with the sample query above and show the grounded answer.

Record the screen (e.g. Loom) and add the link here or in the README.

---

## Success criteria (PRD)

- **Agent autonomy**: The agent uses tools for ingestion and storage (scrape/load → ingest → analyze → report).
- **Delta handling**: New weekly reviews are identified, stored without duplication, and logged in `logs/delta/`.
- **Actionability**: Reports are segmented by Product, Marketing, Support, QA with specific (non-generic) items.
- **Grounding**: Answers and reports cite or reflect the underlying reviews; no hallucination.
