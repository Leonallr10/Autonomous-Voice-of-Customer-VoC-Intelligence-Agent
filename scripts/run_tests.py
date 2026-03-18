"""Tests for VoC pipeline (Requirements 1.1–1.4). Optional: python scripts/run_tests.py --scrape"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def run_interactive_scrape_first():
    import subprocess
    script = Path(__file__).resolve().parent / "run_scrape_interactive.py"
    if not script.exists():
        return
    subprocess.run([sys.executable, str(script)], check=False)
    print("  Continuing with tests...\n")


def test_1_db_and_seed():
    """Test 1: DB init + seed sample reviews (1.4)."""
    from voc_agent.db import init_db, count_reviews
    from voc_agent.tools.sample_data import get_initial_sample_reviews
    from voc_agent.tools.ingestion import ingest_reviews_to_db
    init_db()
    data = get_initial_sample_reviews(total_target=100)
    summary = ingest_reviews_to_db(data)
    total = count_reviews()
    assert total >= 90, f"Expected ~100 reviews, got {total}"
    print(f"  [PASS] DB + seed: {total} reviews, ingestion {summary}")
    return True


def test_2_count_per_product():
    """Test 2: Count reviews per product."""
    from voc_agent.db import run_query
    from voc_agent.config import DB_PATH
    rows = run_query(
        "SELECT product_id, COUNT(*) as c FROM reviews GROUP BY product_id",
        db_path=DB_PATH,
    )
    assert len(rows) >= 1, "Expected at least one product"
    print(f"  [PASS] Count per product: {rows}")
    return True


def test_3_delta_log():
    """Test 3: Requirement 1.3 — get new reviews since + delta sample log."""
    from datetime import datetime, timedelta, timezone
    from voc_agent.db import init_db
    from voc_agent.tools.ingestion import get_new_reviews_since, log_delta_sample
    init_db()
    since = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%dT00:00:00Z")
    new_reviews = get_new_reviews_since(since)
    path = log_delta_sample(new_reviews, run_id="test_run")
    assert path.exists(), f"Delta log not created: {path}"
    print(f"  [PASS] Delta log: {path} ({len(new_reviews)} new reviews)")
    return True


def main():
    if "--scrape" in sys.argv:
        run_interactive_scrape_first()
    print("VoC pipeline tests (Requirements 1.1–1.4)\n")
    tests = [
        ("DB + seed", test_1_db_and_seed),
        ("Count per product", test_2_count_per_product),
        ("Delta sample log (1.3)", test_3_delta_log),
    ]
    failed = []
    for name, fn in tests:
        try:
            print(f"Test: {name} ...")
            fn()
        except Exception as e:
            print(f"  [FAIL] {e}")
            failed.append(name)
    print()
    if failed:
        print(f"Failed: {failed}")
        sys.exit(1)
    print("All tests passed.")


if __name__ == "__main__":
    main()
