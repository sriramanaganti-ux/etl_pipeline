# Cryptocurrency Market Intelligence ETL Pipeline

## Business Case
This project builds a full ETL/ELT pipeline that collects real-time and historical cryptocurrency data from the **CoinGecko public API**, cleans and transforms it using **Pandas**, stores it in **PostgreSQL**, and provides rich dashboards and a machine learning price-prediction model.

---

## Architecture
```
CoinGecko API → Extract → Transform (Pandas) → Load (PostgreSQL)
                                                      ↓
                              APScheduler (every 6 hrs)
                                                      ↓
                         Jupyter Notebook (EDA & Viz) + Plotly Dash Dashboard
                                                      ↓
                              Scikit-learn ML Model (Price Regression)
```

---

## Project Structure
```
├── .env                        # Credentials (never commit this)
├── requirements.txt            # All Python dependencies
├── README.md
├── etl/
│   ├── extract.py              # Fetch data from CoinGecko API
│   ├── transform.py            # Clean & transform with Pandas
│   ├── load.py                 # Load into PostgreSQL
│   └── pipeline.py             # Orchestrate full ETL run
├── ml/
│   └── model.py                # Scikit-learn regression model
├── notifications/
│   └── notifier.py             # SMTP email alerts on pipeline failure
├── scheduler.py                # APScheduler - runs pipeline every 6 hours
├── dashboard/
│   └── dashboard.py            # Plotly Dash interactive dashboard
├── notebooks/
│   └── analysis.ipynb          # Jupyter EDA + visualizations
└── data/
    └── processed/              # Saved CSVs of processed data
```

---

## Setup Instructions

### 1. Create Virtual Environment
```bash
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Linux/Mac
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment
Edit `.env` with your PostgreSQL credentials (already set for postgres/0000).

### 4. Create PostgreSQL Database
```sql
CREATE DATABASE crypto_etl;
```

### 5. Run the ETL Pipeline (one-time)
```bash
python etl/pipeline.py
```

### 6. Start the Scheduler (runs every 6 hours)
```bash
python scheduler.py
```

### 7. Launch the Dashboard
```bash
python dashboard/dashboard.py
```
Open http://localhost:8050

### 8. Open Jupyter Notebook
```bash
jupyter notebook notebooks/analysis.ipynb
```

---

## Data Collected
- Top 100 cryptocurrencies by market cap
- Price (USD), market cap, 24h volume, % change (1h, 24h, 7d)
- Historical 90-day price data for top 10 coins
- Hourly snapshot timestamps

## ML Model
Linear Regression + Random Forest predicting 24h price change direction based on volume, market cap, and price momentum features.

---

## API Used
**CoinGecko API** — `https://api.coingecko.com/api/v3`
- Completely free, no API key required
- Rate limit: 10-30 calls/minute on free tier
