import logging
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from etl.extract import extract_all
from etl.transform import transform_all
from etl.load import load_all
from notifications.notifier import send_failure_alert, send_success_alert

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


def run_pipeline():
    logger.info("=" * 60)
    logger.info("ETL Pipeline started.")
    logger.info("=" * 60)

    try:
        logger.info("STEP 1: EXTRACT")
        raw_data = extract_all()

        logger.info("STEP 2: TRANSFORM")
        transformed = transform_all(raw_data)

        top = transformed["top_coins"]
        logger.info(f"Top coin: {top.iloc[0]['name']} @ ${top.iloc[0]['current_price']:,.2f}")

        logger.info("STEP 3: LOAD")
        load_all(transformed)

        logger.info("=" * 60)
        logger.info("ETL Pipeline completed successfully.")
        logger.info("=" * 60)

        send_success_alert()
        return transformed

    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        send_failure_alert(str(e))
        raise


if __name__ == "__main__":
    run_pipeline()
