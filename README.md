# Indian Stocks Options Prediction Pipeline

This repository provides an end-to-end Python pipeline for Indian equities (NSE symbols) to:

1. Collect underlying stock OHLCV data.
2. Collect option chain snapshots (calls and puts).
3. Build model-ready features.
4. Train separate regressors for call and put option prices.
5. Generate latest option price predictions.
6. Load daily option-chain data to Snowflake with MERGE (upsert).

## What this predicts

The current baseline predicts **option `lastPrice`** for both:

- `option_type = call`
- `option_type = put`

using option chain + underlying-derived features such as moneyness, spread, implied volatility, and rolling underlying returns/volatility.

---

## Project structure

- `stocks_pipeline/data.py`: raw data ingestion from Yahoo Finance (`yfinance`)
- `stocks_pipeline/features.py`: feature engineering + training frame creation
- `stocks_pipeline/model.py`: model training/saving/loading
- `stocks_pipeline/pipeline.py`: CLI orchestration for the full pipeline
- `stocks_pipeline/snowflake_loader.py`: Snowflake table creation + CSV load + MERGE upsert
- `sql/snowflake_option_chain.sql`: Snowflake DDL + daily MERGE statement
- `tests/test_features.py`: unit tests for frame generation and training flow

---

## Quickstart

### 1) Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 2) Run pipeline

```bash
options-pipeline --symbols RELIANCE.NS TCS.NS INFY.NS --lookback-days 365 --expiries-per-symbol 2
```

### 3) Outputs

Artifacts are saved in `artifacts/` by default:

- `artifacts/datasets/underlying_history.csv`
- `artifacts/datasets/option_chain_snapshots.csv`
- `artifacts/datasets/training_frame.csv`
- `artifacts/datasets/latest_predictions.csv`
- `artifacts/models/call_model.joblib`
- `artifacts/models/put_model.joblib`

---

## Snowflake load (your account)

From the details you shared:

- Account URL: `RMMDLAD-SK94574.snowflakecomputing.com`
- Account identifier: `RMMDLAD-SK94574`
- Role: `ACCOUNTADMIN`
- Warehouse: `STOCKS_LOAD_DATA`
- Database: `STOCKS_DB`
- Schema: `STOCKS_SCH`

### Create tables + MERGE SQL

Run `sql/snowflake_option_chain.sql` in Snowflake worksheet to create:

1. `OPTION_CHAIN_STAGING`
2. `OPTION_CHAIN_FACT`

And define the daily MERGE upsert logic.

### Load CSV and MERGE from CLI

After generating `artifacts/datasets/option_chain_snapshots.csv`, run:

```bash
options-snowflake-load \
  --account RMMDLAD-SK94574 \
  --user SAISUMAN \
  --password '<YOUR_PASSWORD>' \
  --role ACCOUNTADMIN \
  --warehouse STOCKS_LOAD_DATA \
  --database STOCKS_DB \
  --schema STOCKS_SCH \
  --csv-path artifacts/datasets/option_chain_snapshots.csv
```

This command:

- creates the two tables if they do not exist,
- loads the CSV into `OPTION_CHAIN_STAGING`,
- runs `MERGE` to insert new rows and update existing rows in `OPTION_CHAIN_FACT`.

---

## Notes for production hardening

For real trading/research workflows, consider adding:

- NSE-native data source with retries + backfills.
- Historical option chain storage schedule (Task/Stream or orchestration).
- Better target definitions (next-day mid-price, delta-adjusted returns, etc.).
- Time-split validation and walk-forward evaluation.
- Hyperparameter tuning and model monitoring.
