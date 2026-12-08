from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class Signal:
    side: str | None  # CE or PE
    reason: str
    confirmations: dict[str, bool]
    score: int


def _trend_ema_vwap(row: pd.Series, cfg: dict) -> tuple[bool, bool, str]:
    ema_bull = row["ema_fast"] > row["ema_mid"] > row["ema_slow"] and row["close"] >= row["ema_mid"]
    ema_bear = row["ema_fast"] < row["ema_mid"] < row["ema_slow"] and row["close"] <= row["ema_mid"]
    use_vwap = cfg["indicators"]["vwap"]["enabled"]
    vwap_bull = row["close"] >= row.get("vwap", row["close"]) if use_vwap else True
    vwap_bear = row["close"] <= row.get("vwap", row["close"]) if use_vwap else True
    return ema_bull and vwap_bull, ema_bear and vwap_bear, "ema_vwap"


def _momentum_rsi(row: pd.Series, cfg: dict) -> tuple[bool, bool, str]:
    r = cfg["indicators"]["rsi"]
    rsi = row["rsi"]
    bull = r["bull_min"] <= rsi <= r["bull_max"]
    bear = r["bear_min"] <= rsi <= r["bear_max"]
    return bull, bear, "rsi"


def _strength_adx(row: pd.Series, cfg: dict) -> tuple[bool, bool, str]:
    a = cfg["indicators"]["adx"]
    strong = row["adx"] >= a["min_threshold"]
    bull = strong and row["plus_di"] > row["minus_di"]
    bear = strong and row["minus_di"] > row["plus_di"]
    return bull, bear, "adx"


def _trigger_macd(row: pd.Series, prev: pd.Series, cfg: dict) -> tuple[bool, bool, str]:
    bull = row["macd"] > row["macd_signal"] and row["macd_hist"] >= prev["macd_hist"]
    bear = row["macd"] < row["macd_signal"] and row["macd_hist"] <= prev["macd_hist"]
    # avoid dead zone
    if abs(row["macd"]) < 0.01 and abs(row["macd_hist"]) < 0.01:
        bull = False
        bear = False
    return bull, bear, "macd"


def _breakout_supertrend_bb(row: pd.Series, cfg: dict) -> tuple[bool, bool, str]:
    st_bull = row["supertrend_dir"] == 1 and row["close"] >= row["supertrend"]
    st_bear = row["supertrend_dir"] == -1 and row["close"] <= row["supertrend"]
    bb_bull = row["close"] >= row["bb_mid"]
    bb_bear = row["close"] <= row["bb_mid"]
    return st_bull and bb_bull, st_bear and bb_bear, "supertrend_bb"


def evaluate_signal(df: pd.DataFrame, cfg: dict[str, Any], i: int = -1) -> Signal:
    if len(df) < 60:
        return Signal(None, "not_enough_data", {}, 0)
    row = df.iloc[i]
    prev = df.iloc[i - 1]

    checks = [
        _trend_ema_vwap(row, cfg),
        _momentum_rsi(row, cfg),
        _strength_adx(row, cfg),
        _trigger_macd(row, prev, cfg),
        _breakout_supertrend_bb(row, cfg),
    ]

    conf = {}
    ce_score = 0
    pe_score = 0
    for ce_ok, pe_ok, name in checks:
        conf[f"{name}_ce"] = bool(ce_ok)
        conf[f"{name}_pe"] = bool(pe_ok)
        ce_score += int(ce_ok)
        pe_score += int(pe_ok)

    # hard vetoes
    if row["adx"] < cfg["indicators"]["adx"]["min_threshold"]:
        return Signal(None, "veto_adx_choppy", conf, max(ce_score, pe_score))

    vix = cfg.get("indicators", {}).get("india_vix", {})
    if vix.get("enabled") and "india_vix" in row.index and pd.notna(row["india_vix"]):
        if not (vix.get("min", 0) <= float(row["india_vix"]) <= vix.get("max", 999)):
            return Signal(None, "veto_india_vix", conf, max(ce_score, pe_score))

    min_conf = cfg["strategy"]["min_confluence"]
    if ce_score >= min_conf and ce_score > pe_score:
        return Signal("CE", "ce_confluence", conf, ce_score)
    if pe_score >= min_conf and pe_score > ce_score:
        return Signal("PE", "pe_confluence", conf, pe_score)
    return Signal(None, "no_confluence", conf, max(ce_score, pe_score))
