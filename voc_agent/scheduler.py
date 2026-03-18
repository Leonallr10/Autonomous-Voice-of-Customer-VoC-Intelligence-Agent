"""Weekly scheduler for VoC pipeline (Requirement 1.2). Use Cron, GitHub Actions, or APScheduler."""
import sys
from pathlib import Path

# Ensure project root on path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from voc_agent.agent import run_weekly_pipeline


def job():
    print("Running weekly VoC pipeline...")
    summary = run_weekly_pipeline()
    print("Weekly run complete:", summary)


if __name__ == "__main__":
    # Default: run every Monday at 09:00 (configurable via env VOC_CRON_WEEKLY)
    import os
    scheduler = BlockingScheduler()
    cron = os.environ.get("VOC_CRON_WEEKLY", "0 9 * * 1")  # min hour day month weekday = Mon 09:00
    # Parse "0 9 * * 1" -> minute=0, hour=9, day_of_week=1 (Monday)
    parts = cron.split()
    if len(parts) >= 5:
        minute, hour = int(parts[0]), int(parts[1])
        day_of_week = parts[4] if parts[4] != "*" else "mon"
        if day_of_week == "0":
            day_of_week = "sun"
        elif day_of_week == "1":
            day_of_week = "mon"
        elif day_of_week == "2":
            day_of_week = "tue"
        elif day_of_week == "3":
            day_of_week = "wed"
        elif day_of_week == "4":
            day_of_week = "thu"
        elif day_of_week == "5":
            day_of_week = "fri"
        elif day_of_week == "6":
            day_of_week = "sat"
        trigger = CronTrigger(minute=minute, hour=hour, day_of_week=day_of_week)
    else:
        trigger = CronTrigger(minute=0, hour=9, day_of_week="mon")
    scheduler.add_job(job, trigger)
    print("VoC weekly scheduler started. Next run: Mondays 09:00 (or per VOC_CRON_WEEKLY)")
    scheduler.start()
