from __future__ import annotations

from pathlib import Path

import pandas as pd


REQUIRED_COLS = {"datetime", "open", "high", "low", "close"}


def load_candles_csv(path: str) -> pd.DataFrame:
    """Load OHLCV candles from CSV.

    Expected columns: datetime,open,high,low,close[,volume][,oi]
    datetime should be IST or ISO parseable.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Data file not found: {path}")
    df = pd.read_csv(p)
    df.columns = [c.strip().lower() for c in df.columns]
    missing = REQUIRED_COLS - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in {path}: {missing}")
    df["datetime"] = pd.to_datetime(df["datetime"])
    if df["datetime"].dt.tz is None:
        try:
            try:
                from zoneinfo import ZoneInfo
                tz = ZoneInfo("Asia/Kolkata")
            except Exception:
                from datetime import timezone, timedelta
                tz = timezone(timedelta(hours=5, minutes=30))
            df["datetime"] = df["datetime"].dt.tz_localize(tz)
        except Exception:
            pass
    if "volume" not in df.columns:
        df["volume"] = 0
    df = df.sort_values("datetime").reset_index(drop=True)
    return df


def resample_candles(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    rule_map = {"1min": "1min", "3min": "3min", "5min": "5min", "15min": "15min", "30min": "30min"}
    rule = rule_map.get(timeframe, timeframe)
    d = df.set_index("datetime")
    o = d["open"].resample(rule).first()
    h = d["high"].resample(rule).max()
    l = d["low"].resample(rule).min()
    c = d["close"].resample(rule).last()
    v = d["volume"].resample(rule).sum() if "volume" in d else o * 0
    out = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}).dropna().reset_index()
    return out
