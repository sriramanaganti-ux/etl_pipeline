import requests
import time
import logging
import os
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_URL = os.getenv("COINGECKO_BASE_URL", "https://api.coingecko.com/api/v3")


def _get(endpoint: str, params: dict = None, retries: int = 3) -> dict | list:
    url = f"{BASE_URL}{endpoint}"
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, params=params, timeout=30)
            if response.status_code == 429:
                wait = 60
                logger.warning(f"Rate limited. Waiting {wait}s before retry {attempt}...")
                time.sleep(wait)
                continue
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed (attempt {attempt}/{retries}): {e}")
            if attempt < retries:
                time.sleep(10 * attempt)
    raise RuntimeError(f"Failed to fetch {url} after {retries} attempts")


def fetch_top_coins(per_page: int = 100, page: int = 1) -> list[dict]:
    logger.info(f"Fetching top {per_page} coins (page {page})...")
    data = _get(
        "/coins/markets",
        params={
            "vs_currency": "usd",
            "order": "market_cap_desc",
            "per_page": per_page,
            "page": page,
            "sparkline": False,
            "price_change_percentage": "1h,24h,7d",
        },
    )
    logger.info(f"Fetched {len(data)} coins.")
    return data


def fetch_coin_history(coin_id: str, days: int = 90) -> dict:
    logger.info(f"Fetching {days}-day history for {coin_id}...")
    data = _get(
        f"/coins/{coin_id}/market_chart",
        params={"vs_currency": "usd", "days": days, "interval": "daily"},
    )
    return data


def fetch_global_stats() -> dict:
    logger.info("Fetching global crypto market stats...")
    return _get("/global")


def fetch_trending_coins() -> dict:
    logger.info("Fetching trending coins...")
    return _get("/search/trending")


def extract_all() -> dict:
    """Main extraction function — returns a dict of all raw datasets."""
    top_coins = fetch_top_coins(per_page=100)
    time.sleep(2)

    global_stats = fetch_global_stats()
    time.sleep(2)

    trending = fetch_trending_coins()
    time.sleep(2)

    top_coin_ids = [c["id"] for c in top_coins[:10]]
    history_data = {}
    for coin_id in top_coin_ids:
        try:
            history_data[coin_id] = fetch_coin_history(coin_id, days=90)
            time.sleep(1.5)
        except Exception as e:
            logger.warning(f"Could not fetch history for {coin_id}: {e}")

    return {
        "top_coins": top_coins,
        "global_stats": global_stats,
        "trending": trending,
        "history": history_data,
    }


if __name__ == "__main__":
    data = extract_all()
    logger.info(f"Extraction complete. Top coin: {data['top_coins'][0]['name']}")
