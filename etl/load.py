import os
import logging
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


def get_engine():
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "crypto_etl")
    user = os.getenv("DB_USER", "postgres")
    password = os.getenv("DB_PASSWORD", "0000")
    url = f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}"
    return create_engine(url, pool_pre_ping=True)


def create_schema(engine):
    """Create all tables if they do not exist."""
    ddl = """
    CREATE TABLE IF NOT EXISTS top_coins (
        id                          VARCHAR(100),
        symbol                      VARCHAR(20),
        name                        VARCHAR(100),
        current_price               DOUBLE PRECISION,
        market_cap                  DOUBLE PRECISION,
        market_cap_rank             INTEGER,
        fully_diluted_valuation     DOUBLE PRECISION,
        total_volume                DOUBLE PRECISION,
        high_24h                    DOUBLE PRECISION,
        low_24h                     DOUBLE PRECISION,
        price_change_24h            DOUBLE PRECISION,
        price_change_percentage_24h DOUBLE PRECISION,
        market_cap_change_24h       DOUBLE PRECISION,
        market_cap_change_percentage_24h DOUBLE PRECISION,
        circulating_supply          DOUBLE PRECISION,
        total_supply                DOUBLE PRECISION,
        max_supply                  DOUBLE PRECISION,
        ath                         DOUBLE PRECISION,
        atl                         DOUBLE PRECISION,
        pct_change_1h               DOUBLE PRECISION,
        pct_change_24h              DOUBLE PRECISION,
        pct_change_7d               DOUBLE PRECISION,
        volatility_24h              DOUBLE PRECISION,
        volume_to_market_cap        DOUBLE PRECISION,
        supply_ratio                DOUBLE PRECISION,
        last_updated                TIMESTAMPTZ,
        fetched_at                  TIMESTAMPTZ DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS coin_history (
        coin_id         VARCHAR(100),
        date            DATE,
        price           DOUBLE PRECISION,
        volume          DOUBLE PRECISION,
        market_cap      DOUBLE PRECISION,
        price_pct_change DOUBLE PRECISION,
        rolling_avg_7d  DOUBLE PRECISION,
        rolling_std_7d  DOUBLE PRECISION,
        fetched_at      TIMESTAMPTZ DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS global_stats (
        fetched_at                  TIMESTAMPTZ DEFAULT NOW(),
        active_cryptocurrencies     INTEGER,
        total_market_cap_usd        DOUBLE PRECISION,
        total_volume_usd            DOUBLE PRECISION,
        btc_dominance               DOUBLE PRECISION,
        eth_dominance               DOUBLE PRECISION,
        market_cap_change_24h_pct   DOUBLE PRECISION
    );

    CREATE TABLE IF NOT EXISTS trending_coins (
        fetched_at      TIMESTAMPTZ DEFAULT NOW(),
        coin_id         VARCHAR(100),
        symbol          VARCHAR(20),
        name            VARCHAR(100),
        market_cap_rank INTEGER,
        score           INTEGER,
        price_btc       DOUBLE PRECISION
    );
    """
    with engine.connect() as conn:
        conn.execute(text(ddl))
        conn.commit()
    logger.info("Database schema verified/created.")


def load_dataframe(df: pd.DataFrame, table: str, engine, if_exists: str = "append"):
    if df is None or df.empty:
        logger.warning(f"Skipping load for '{table}': empty DataFrame.")
        return
    df.to_sql(table, engine, if_exists=if_exists, index=False, method="multi", chunksize=500)
    logger.info(f"Loaded {len(df)} rows into '{table}'.")


def save_to_csv(df: pd.DataFrame, filename: str):
    path = f"data/processed/{filename}"
    os.makedirs("data/processed", exist_ok=True)
    df.to_csv(path, index=False)
    logger.info(f"Saved processed data to {path}")


def load_all(transformed: dict):
    engine = get_engine()
    create_schema(engine)

    load_dataframe(transformed["top_coins"], "top_coins", engine)
    load_dataframe(transformed["history"], "coin_history", engine)
    load_dataframe(transformed["global_stats"], "global_stats", engine)
    load_dataframe(transformed["trending"], "trending_coins", engine)

    save_to_csv(transformed["top_coins"], "top_coins_latest.csv")
    save_to_csv(transformed["history"], "coin_history_latest.csv")

    logger.info("All data loaded successfully.")
    return engine
