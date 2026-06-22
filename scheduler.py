import logging
import os
import sys
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from etl.pipeline import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("scheduler.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

INTERVAL_HOURS = int(os.getenv("SCHEDULE_INTERVAL_HOURS", 6))


def job():
    logger.info("Scheduler triggered ETL pipeline run.")
    try:
        run_pipeline()
    except Exception as e:
        logger.error(f"Scheduled pipeline run failed: {e}")


if __name__ == "__main__":
    scheduler = BlockingScheduler(timezone="UTC")

    scheduler.add_job(
        job,
        trigger=IntervalTrigger(hours=INTERVAL_HOURS),
        id="crypto_etl_job",
        name="Crypto ETL Pipeline",
        replace_existing=True,
        misfire_grace_time=300,
        coalesce=True,
    )

    logger.info(f"Scheduler started. ETL will run every {INTERVAL_HOURS} hour(s).")
    logger.info("Running initial pipeline now...")
    job()

    logger.info(f"Next scheduled run in {INTERVAL_HOURS} hour(s). Press Ctrl+C to stop.")
    try:
        scheduler.start()
    except KeyboardInterrupt:
        logger.info("Scheduler stopped by user.")
        scheduler.shutdown()
