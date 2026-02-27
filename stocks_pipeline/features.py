from __future__ import annotations

import numpy as np
import pandas as pd


FEATURE_COLUMNS = [
    "days_to_expiry",
    "moneyness",
    "spread",
    "volume",
    "openInterest",
    "impliedVolatility",
    "underlying_close",
    "underlying_return_5d",
    "underlying_volatility_20d",
]

TARGET_COLUMN = "target_last_price"


def build_underlying_features(history_df: pd.DataFrame) -> pd.DataFrame:
    prices = history_df.copy()
    prices["Date"] = pd.to_datetime(prices["Date"]).dt.tz_localize(None)
    prices = prices.sort_values(["symbol", "Date"])
    prices["underlying_return_5d"] = prices.groupby("symbol")["Close"].pct_change(5)
    prices["underlying_volatility_20d"] = (
        prices.groupby("symbol")["Close"].pct_change().rolling(20).std().reset_index(level=0, drop=True)
    )
    prices = prices.rename(columns={"Close": "underlying_close"})
    return prices[["Date", "symbol", "underlying_close", "underlying_return_5d", "underlying_volatility_20d"]]


def build_training_frame(history_df: pd.DataFrame, options_df: pd.DataFrame) -> pd.DataFrame:
    underlyings = build_underlying_features(history_df)
    options = options_df.copy()
    options["snapshot_date"] = pd.to_datetime(options["snapshot_ts"]).dt.tz_localize(None).dt.normalize()
    options["days_to_expiry"] = (pd.to_datetime(options["expiry"]) - options["snapshot_date"]).dt.days

    merged = options.merge(
        underlyings,
        left_on=["symbol", "snapshot_date"],
        right_on=["symbol", "Date"],
        how="left",
    ).drop(columns=["Date"])

    merged["moneyness"] = (merged["strike"] - merged["underlying_close"]) / merged["underlying_close"]
    merged["spread"] = merged["ask"] - merged["bid"]
    merged[TARGET_COLUMN] = merged["lastPrice"]

    numeric_cols = FEATURE_COLUMNS + [TARGET_COLUMN]
    merged[numeric_cols] = merged[numeric_cols].replace([np.inf, -np.inf], np.nan)
    merged = merged.dropna(subset=numeric_cols)
    return merged
