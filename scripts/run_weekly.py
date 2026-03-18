"""Run the weekly VoC pipeline once (for Cron or GitHub Actions)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voc_agent.agent import run_weekly_pipeline


if __name__ == "__main__":
    summary = run_weekly_pipeline()
    print(summary)
