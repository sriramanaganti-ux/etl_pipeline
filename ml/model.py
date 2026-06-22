import os
import sys
import logging
import numpy as np
import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sqlalchemy import text
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

MODEL_DIR = "ml/saved_models"


def load_data_from_db():
    from etl.load import get_engine
    engine = get_engine()
    query = """
        SELECT
            coin_id, date, price, volume, market_cap,
            price_pct_change, rolling_avg_7d, rolling_std_7d
        FROM coin_history
        ORDER BY coin_id, date
    """
    df = pd.read_sql(text(query), engine.connect())
    logger.info(f"Loaded {len(df)} rows from coin_history.")
    return df


def load_data_from_csv(path: str = "data/processed/coin_history_latest.csv"):
    df = pd.read_csv(path)
    logger.info(f"Loaded {len(df)} rows from {path}.")
    return df


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Engineer features for predicting next-day price change."""
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df.sort_values(["coin_id", "date"], inplace=True)

    df["target_pct_change"] = df.groupby("coin_id")["price_pct_change"].shift(-1)
    df["lag_1_pct_change"] = df.groupby("coin_id")["price_pct_change"].shift(1)
    df["lag_2_pct_change"] = df.groupby("coin_id")["price_pct_change"].shift(2)
    df["lag_3_pct_change"] = df.groupby("coin_id")["price_pct_change"].shift(3)
    df["volume_lag1"] = df.groupby("coin_id")["volume"].shift(1)
    df["vol_change"] = (df["volume"] - df["volume_lag1"]) / (df["volume_lag1"] + 1)
    df["price_to_rolling_avg"] = df["price"] / (df["rolling_avg_7d"] + 1e-10)
    df["volatility"] = df["rolling_std_7d"] / (df["rolling_avg_7d"] + 1e-10)

    df.dropna(subset=["target_pct_change"], inplace=True)
    df.dropna(subset=["lag_1_pct_change", "lag_2_pct_change", "lag_3_pct_change"], inplace=True)

    feature_cols = [
        "price", "volume", "market_cap",
        "lag_1_pct_change", "lag_2_pct_change", "lag_3_pct_change",
        "rolling_avg_7d", "rolling_std_7d",
        "vol_change", "price_to_rolling_avg", "volatility",
    ]
    df.replace([np.inf, -np.inf], np.nan, inplace=True)
    df.dropna(subset=feature_cols + ["target_pct_change"], inplace=True)

    return df, feature_cols


def evaluate(name: str, y_true, y_pred) -> dict:
    mae = mean_absolute_error(y_true, y_pred)
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))
    r2 = r2_score(y_true, y_pred)
    logger.info(f"[{name}] MAE={mae:.6f}  RMSE={rmse:.6f}  R²={r2:.4f}")
    return {"model": name, "mae": mae, "rmse": rmse, "r2": r2}


def train_models(use_db: bool = False):
    if use_db:
        df = load_data_from_db()
    else:
        df = load_data_from_csv()

    df, feature_cols = build_features(df)

    X = df[feature_cols].values
    y = df["target_pct_change"].values

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_test_sc = scaler.transform(X_test)

    models = {
        "LinearRegression": LinearRegression(),
        "Ridge": Ridge(alpha=1.0),
        "RandomForest": RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1),
        "GradientBoosting": GradientBoostingRegressor(n_estimators=100, random_state=42),
    }

    results = []
    best_r2 = -999
    best_name = None
    best_model = None

    for name, model in models.items():
        if name in ("LinearRegression", "Ridge"):
            model.fit(X_train_sc, y_train)
            preds = model.predict(X_test_sc)
        else:
            model.fit(X_train, y_train)
            preds = model.predict(X_test)

        metrics = evaluate(name, y_test, preds)
        results.append(metrics)

        if metrics["r2"] > best_r2:
            best_r2 = metrics["r2"]
            best_name = name
            best_model = model

    logger.info(f"\nBest model: {best_name} with R²={best_r2:.4f}")

    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(best_model, f"{MODEL_DIR}/best_model.pkl")
    joblib.dump(scaler, f"{MODEL_DIR}/scaler.pkl")

    results_df = pd.DataFrame(results)
    results_df.to_csv(f"{MODEL_DIR}/model_comparison.csv", index=False)
    logger.info(f"Models saved to {MODEL_DIR}/")

    return best_model, scaler, results_df


def predict(features: np.ndarray, model_name: str = "best_model") -> np.ndarray:
    model = joblib.load(f"{MODEL_DIR}/{model_name}.pkl")
    scaler = joblib.load(f"{MODEL_DIR}/scaler.pkl")
    features_sc = scaler.transform(features)
    return model.predict(features_sc)


if __name__ == "__main__":
    train_models(use_db=False)
