import pandas as pd
import numpy as np
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


def transform_top_coins(raw: list[dict]) -> pd.DataFrame:
    """Clean and normalize the top-coins market data."""
    df = pd.DataFrame(raw)

    keep_cols = [
        "id", "symbol", "name", "current_price", "market_cap",
        "market_cap_rank", "fully_diluted_valuation", "total_volume",
        "high_24h", "low_24h", "price_change_24h", "price_change_percentage_24h",
        "market_cap_change_24h", "market_cap_change_percentage_24h",
        "circulating_supply", "total_supply", "max_supply", "ath", "atl",
        "price_change_percentage_1h_in_currency",
        "price_change_percentage_24h_in_currency",
        "price_change_percentage_7d_in_currency",
        "last_updated",
    ]
    existing = [c for c in keep_cols if c in df.columns]
    df = df[existing].copy()

    df.rename(columns={
        "price_change_percentage_1h_in_currency": "pct_change_1h",
        "price_change_percentage_24h_in_currency": "pct_change_24h",
        "price_change_percentage_7d_in_currency": "pct_change_7d",
    }, inplace=True)

    numeric_cols = [
        "current_price", "market_cap", "total_volume", "high_24h", "low_24h",
        "price_change_24h", "price_change_percentage_24h", "circulating_supply",
        "total_supply", "max_supply", "ath", "atl",
        "pct_change_1h", "pct_change_24h", "pct_change_7d",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df["last_updated"] = pd.to_datetime(df["last_updated"], utc=True, errors="coerce")
    df["fetched_at"] = datetime.now(timezone.utc)

    df["volatility_24h"] = ((df["high_24h"] - df["low_24h"]) / df["low_24h"] * 100).round(4)
    df["volume_to_market_cap"] = (df["total_volume"] / df["market_cap"]).round(6)
    df["supply_ratio"] = np.where(
        df["max_supply"].notna() & (df["max_supply"] > 0),
        (df["circulating_supply"] / df["max_supply"]).round(4),
        np.nan,
    )

    df["market_cap"] = df["market_cap"].fillna(0)
    df["total_volume"] = df["total_volume"].fillna(0)
    df["pct_change_1h"] = df["pct_change_1h"].fillna(0)
    df["pct_change_24h"] = df["pct_change_24h"].fillna(0)
    df["pct_change_7d"] = df["pct_change_7d"].fillna(0)

    df.drop_duplicates(subset=["id"], inplace=True)
    df.reset_index(drop=True, inplace=True)

    logger.info(f"Transformed top_coins: {len(df)} rows, {len(df.columns)} columns.")
    return df


def transform_history(history_raw: dict) -> pd.DataFrame:
    """Flatten per-coin historical price/volume/market-cap data."""
    frames = []
    for coin_id, data in history_raw.items():
        prices = pd.DataFrame(data.get("prices", []), columns=["timestamp_ms", "price"])
        volumes = pd.DataFrame(data.get("total_volumes", []), columns=["timestamp_ms", "volume"])
        mcaps = pd.DataFrame(data.get("market_caps", []), columns=["timestamp_ms", "market_cap"])

        df = prices.merge(volumes, on="timestamp_ms", how="outer")
        df = df.merge(mcaps, on="timestamp_ms", how="outer")

        df["coin_id"] = coin_id
        df["date"] = pd.to_datetime(df["timestamp_ms"], unit="ms", utc=True).dt.date
        df.drop(columns=["timestamp_ms"], inplace=True)

        df["price"] = pd.to_numeric(df["price"], errors="coerce")
        df["volume"] = pd.to_numeric(df["volume"], errors="coerce")
        df["market_cap"] = pd.to_numeric(df["market_cap"], errors="coerce")

        df.dropna(subset=["price"], inplace=True)

        df["price_pct_change"] = df["price"].pct_change().round(6)
        df["rolling_avg_7d"] = df["price"].rolling(7, min_periods=1).mean().round(4)
        df["rolling_std_7d"] = df["price"].rolling(7, min_periods=1).std().round(4)

        frames.append(df)

    if not frames:
        return pd.DataFrame()

    result = pd.concat(frames, ignore_index=True)
    logger.info(f"Transformed history: {len(result)} rows for {len(history_raw)} coins.")
    return result


def transform_global_stats(raw: dict) -> pd.DataFrame:
    """Flatten global crypto market stats into a single-row DataFrame."""
    data = raw.get("data", {})
    row = {
        "fetched_at": datetime.now(timezone.utc),
        "active_cryptocurrencies": data.get("active_cryptocurrencies"),
        "total_market_cap_usd": data.get("total_market_cap", {}).get("usd"),
        "total_volume_usd": data.get("total_volume", {}).get("usd"),
        "btc_dominance": data.get("market_cap_percentage", {}).get("btc"),
        "eth_dominance": data.get("market_cap_percentage", {}).get("eth"),
        "market_cap_change_24h_pct": data.get("market_cap_change_percentage_24h_usd"),
    }
    df = pd.DataFrame([row])
    logger.info("Transformed global_stats: 1 row.")
    return df


def transform_trending(raw: dict) -> pd.DataFrame:
    """Flatten trending coins data."""
    coins = raw.get("coins", [])
    rows = []
    for item in coins:
        coin = item.get("item", {})
        rows.append({
            "fetched_at": datetime.now(timezone.utc),
            "coin_id": coin.get("id"),
            "symbol": coin.get("symbol"),
            "name": coin.get("name"),
            "market_cap_rank": coin.get("market_cap_rank"),
            "score": coin.get("score"),
            "price_btc": coin.get("price_btc"),
        })
    df = pd.DataFrame(rows)
    logger.info(f"Transformed trending: {len(df)} coins.")
    return df


def transform_all(raw: dict) -> dict[str, pd.DataFrame]:
    """Run all transformations and return a dict of DataFrames."""
    return {
        "top_coins": transform_top_coins(raw["top_coins"]),
        "history": transform_history(raw["history"]),
        "global_stats": transform_global_stats(raw["global_stats"]),
        "trending": transform_trending(raw["trending"]),
    }
