from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import yfinance as yf


REQUIRED_OPTION_COLUMNS = [
    "contractSymbol",
    "lastTradeDate",
    "strike",
    "lastPrice",
    "bid",
    "ask",
    "change",
    "percentChange",
    "volume",
    "openInterest",
    "impliedVolatility",
    "inTheMoney",
]


def _ensure_option_columns(df: pd.DataFrame) -> pd.DataFrame:
    for column in REQUIRED_OPTION_COLUMNS:
        if column not in df.columns:
            df[column] = pd.NA
    return df[REQUIRED_OPTION_COLUMNS].copy()


def fetch_underlying_history(symbol: str, lookback_days: int) -> pd.DataFrame:
    ticker = yf.Ticker(symbol)
    end = datetime.utcnow()
    start = end - timedelta(days=lookback_days)
    history = ticker.history(start=start.date(), end=end.date(), interval="1d")
    if history.empty:
        raise ValueError(f"No underlying price history found for {symbol}")

    history = history.reset_index()[["Date", "Open", "High", "Low", "Close", "Volume"]]
    history["symbol"] = symbol
    return history


def fetch_option_chain_snapshot(symbol: str, expiries_to_fetch: int = 1) -> pd.DataFrame:
    ticker = yf.Ticker(symbol)
    expiries = ticker.options[:expiries_to_fetch]
    if not expiries:
        raise ValueError(f"No options expiries found for {symbol}")

    frames: list[pd.DataFrame] = []
    snapshot_time = datetime.utcnow()

    for expiry in expiries:
        chain = ticker.option_chain(expiry)
        for option_type, raw_df in (("call", chain.calls), ("put", chain.puts)):
            option_df = _ensure_option_columns(raw_df)
            option_df["option_type"] = option_type
            option_df["expiry"] = pd.to_datetime(expiry)
            option_df["symbol"] = symbol
            option_df["snapshot_ts"] = snapshot_time
            frames.append(option_df)

    if not frames:
        raise ValueError(f"Option chain snapshots were empty for {symbol}")

    return pd.concat(frames, ignore_index=True)


def build_raw_dataset(symbols: list[str], lookback_days: int, expiries_per_symbol: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    history_frames = []
    options_frames = []
    for symbol in symbols:
        history_frames.append(fetch_underlying_history(symbol=symbol, lookback_days=lookback_days))
        options_frames.append(fetch_option_chain_snapshot(symbol=symbol, expiries_to_fetch=expiries_per_symbol))

    return pd.concat(history_frames, ignore_index=True), pd.concat(options_frames, ignore_index=True)
