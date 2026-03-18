# Gemini API: 429 Quota and Billing

## Do I need to pay?

**No.** Google provides a **free tier** for the Gemini API ([rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)) with no credit card required. New keys get free quota (e.g. requests per minute and per day).

## Why do I see "limit: 0" or 429 with a new key?

1. **Quota already used** – Free tier has daily and per-minute limits. If you (or someone else on the same Google project) already used today’s quota, you get 429 until it resets (often midnight Pacific).
2. **Region / project** – In some regions or project types, free tier for a specific model can be tight or show as 0. Waiting 24 hours or trying another model can help.
3. **Wrong package** – Make sure you did **not** run `pip install chromium`. That installs an unrelated package. For Playwright you only need `pip install playwright` then `playwright install chromium` to download the browser.

## What to do

1. **Wait** – Try again after **1 hour** or **tomorrow** so daily/per-minute limits can reset.
2. **Check usage** – [https://ai.dev/rate-limit](https://ai.dev/rate-limit) (when available) or your [Google AI Studio](https://aistudio.google.com/) project.
3. **Try another model** – In `.env` set:
   ```env
   VOC_LLM_MODEL=gemini-2.5-flash-lite
   ```
   or `gemini-2.5-flash` (they can have different free-tier limits).
4. **Billing (optional)** – You do **not** need to pay to use the free tier. If you want higher limits, you can enable billing in Google Cloud / AI Studio for pay-as-you-go; that is optional.

## Playwright: 0 reviews from Amazon

- Run **only**: `playwright install chromium` (after `pip install playwright`).
- Do **not** run `pip install chromium` — that is a different, unrelated package.
- If you already ran `pip install chromium`, you can uninstall it: `pip uninstall chromium`.
- After the correct install, run `python scripts/test_live_scrape.py` again. If you still get 0 reviews, Amazon may be blocking automated access; use sample data: `python scripts/seed_initial_data.py 800`.
