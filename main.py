"""
Usage:
    python main.py all          # Run ETL → Train ML → Start scheduler + dashboard
    python main.py etl          # Run ETL pipeline once
    python main.py ml           # Train ML models
    python main.py scheduler    # Start scheduler (runs ETL every 6h)
    python main.py dashboard    # Launch Plotly Dash dashboard
"""

import sys
import os
import logging
import threading

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("main.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("main")


def run_etl():
    logger.info(">>> Running ETL pipeline...")
    from etl.pipeline import run_pipeline
    run_pipeline()
    logger.info(">>> ETL pipeline done.")


def run_ml():
    logger.info(">>> Training ML models...")
    from ml.model import train_models
    _, _, results = train_models(use_db=False)
    logger.info(">>> ML training done.\n" + results.to_string(index=False))


def run_scheduler():
    logger.info(">>> Starting scheduler (runs ETL every 6h in background)...")
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.interval import IntervalTrigger
    from dotenv import load_dotenv
    load_dotenv()

    interval_hours = int(os.getenv("SCHEDULE_INTERVAL_HOURS", 6))
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        run_etl,
        trigger=IntervalTrigger(hours=interval_hours),
        id="crypto_etl_job",
        name="Crypto ETL Pipeline",
        replace_existing=True,
        misfire_grace_time=300,
        coalesce=True,
    )
    scheduler.start()
    logger.info(f">>> Scheduler running — next ETL in {interval_hours}h.")
    return scheduler


def run_dashboard():
    logger.info(">>> Launching dashboard at http://localhost:8050 ...")
    from dashboard.dashboard import app
    app.run(debug=False, host="0.0.0.0", port=8050)


def run_all():
    logger.info("=" * 60)
    logger.info("STARTING FULL PIPELINE: ETL → ML → Scheduler + Dashboard")
    logger.info("=" * 60)

    run_etl()

    run_ml()

    scheduler = run_scheduler()

    try:
        run_dashboard()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped. Goodbye.")


COMMANDS = {
    "etl": run_etl,
    "ml": run_ml,
    "scheduler": lambda: (run_scheduler(), threading.Event().wait()),
    "dashboard": run_dashboard,
    "all": run_all,
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        print(f"Available commands: {', '.join(COMMANDS)}")
        sys.exit(1)

    cmd = sys.argv[1]
    logger.info(f"Command: python main.py {cmd}")
    COMMANDS[cmd]()
