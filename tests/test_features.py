import pandas as pd

from stocks_pipeline.features import FEATURE_COLUMNS, TARGET_COLUMN, build_training_frame
from stocks_pipeline.model import OptionModelTrainer


def _mock_history() -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", periods=40, freq="D")
    return pd.DataFrame(
        {
            "Date": dates,
            "Open": [100 + i for i in range(40)],
            "High": [101 + i for i in range(40)],
            "Low": [99 + i for i in range(40)],
            "Close": [100 + i * 0.5 for i in range(40)],
            "Volume": [1_000_000 + i * 500 for i in range(40)],
            "symbol": ["RELIANCE.NS"] * 40,
        }
    )


def _mock_options() -> pd.DataFrame:
    snapshot_ts = pd.Timestamp("2025-02-09 10:00:00")
    rows = []
    for option_type in ("call", "put"):
        for i in range(10):
            rows.append(
                {
                    "contractSymbol": f"REL{option_type[0].upper()}{i}",
                    "lastTradeDate": snapshot_ts,
                    "strike": 95 + i,
                    "lastPrice": 5 + i * 0.2,
                    "bid": 4.8 + i * 0.2,
                    "ask": 5.2 + i * 0.2,
                    "change": 0.1,
                    "percentChange": 1.2,
                    "volume": 1000 + i * 10,
                    "openInterest": 2000 + i * 20,
                    "impliedVolatility": 0.25 + i * 0.01,
                    "inTheMoney": bool(i % 2),
                    "option_type": option_type,
                    "expiry": pd.Timestamp("2025-02-27"),
                    "symbol": "RELIANCE.NS",
                    "snapshot_ts": snapshot_ts,
                }
            )
    return pd.DataFrame(rows)


def test_training_frame_contains_required_columns() -> None:
    frame = build_training_frame(_mock_history(), _mock_options())
    for col in FEATURE_COLUMNS + [TARGET_COLUMN, "option_type"]:
        assert col in frame.columns
    assert not frame.empty


def test_model_trainer_runs_for_call_and_put() -> None:
    frame = build_training_frame(_mock_history(), _mock_options())
    trainer = OptionModelTrainer(random_state=7)

    call_model, call_mae = trainer.train_for_type(frame, option_type="call")
    put_model, put_mae = trainer.train_for_type(frame, option_type="put")

    assert hasattr(call_model, "predict")
    assert hasattr(put_model, "predict")
    assert call_mae >= 0
    assert put_mae >= 0
