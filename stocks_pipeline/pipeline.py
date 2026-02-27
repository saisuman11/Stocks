from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from .config import PipelineConfig
from .data import build_raw_dataset
from .features import FEATURE_COLUMNS, build_training_frame
from .model import OptionModelTrainer


def run_pipeline(config: PipelineConfig) -> dict[str, float]:
    config.output_dir.mkdir(parents=True, exist_ok=True)
    config.datasets_dir.mkdir(parents=True, exist_ok=True)
    config.models_dir.mkdir(parents=True, exist_ok=True)

    history_df, options_df = build_raw_dataset(
        symbols=config.symbols,
        lookback_days=config.lookback_days,
        expiries_per_symbol=config.expiries_per_symbol,
    )

    history_path = config.datasets_dir / "underlying_history.csv"
    options_path = config.datasets_dir / "option_chain_snapshots.csv"
    history_df.to_csv(history_path, index=False)
    options_df.to_csv(options_path, index=False)

    training_frame = build_training_frame(history_df=history_df, options_df=options_df)
    training_path = config.datasets_dir / "training_frame.csv"
    training_frame.to_csv(training_path, index=False)

    trainer = OptionModelTrainer(random_state=config.random_state)
    results = {}
    for option_type in ("call", "put"):
        model, mae = trainer.train_for_type(training_frame, option_type=option_type)
        model_path = config.models_dir / f"{option_type}_model.joblib"
        trainer.save_model(model, model_path)
        results[f"{option_type}_mae"] = float(mae)

    latest_rows = (
        training_frame.sort_values("snapshot_ts")
        .groupby(["symbol", "option_type", "expiry", "strike"], as_index=False)
        .tail(1)
        .copy()
    )

    predictions = []
    for option_type in ("call", "put"):
        model = trainer.load_model(config.models_dir / f"{option_type}_model.joblib")
        subset = latest_rows[latest_rows["option_type"] == option_type].copy()
        subset["predicted_last_price"] = model.predict(subset[FEATURE_COLUMNS])
        predictions.append(subset)

    prediction_df = pd.concat(predictions, ignore_index=True)
    prediction_path = config.datasets_dir / "latest_predictions.csv"
    prediction_df.to_csv(prediction_path, index=False)

    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Indian options call/put prediction pipeline")
    parser.add_argument(
        "--symbols",
        nargs="+",
        default=["RELIANCE.NS", "TCS.NS", "INFY.NS"],
        help="NSE symbols supported by Yahoo Finance",
    )
    parser.add_argument("--lookback-days", type=int, default=365)
    parser.add_argument("--expiries-per-symbol", type=int, default=2)
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts"))
    parser.add_argument("--random-state", type=int, default=42)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = PipelineConfig(
        symbols=args.symbols,
        lookback_days=args.lookback_days,
        expiries_per_symbol=args.expiries_per_symbol,
        output_dir=args.output_dir,
        random_state=args.random_state,
    )

    metrics = run_pipeline(config)
    print("Training completed with MAE metrics:")
    for metric, value in metrics.items():
        print(f"  {metric}: {value:.4f}")


if __name__ == "__main__":
    main()
