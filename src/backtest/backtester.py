from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.data.data_loader import load_candles_csv
from src.indicators.indicators import add_all_indicators
from src.strategy.signal_engine import evaluate_signal
from src.risk.risk_manager import RiskManager
from src.broker.paper import PaperBroker
from src.execution.trade_manager import TradeManager
from src.utils import append_csv


def _apply_charges(pnl: float, entry: float, exit_price: float, qty: int, cfg: dict) -> float:
    if not cfg.get("backtest", {}).get("include_charges", True):
        return pnl
    # conservative rough intraday option-buying charges estimate (INR)
    turnover = (entry + exit_price) * qty
    brokerage = min(40.0, 0.0003 * turnover)  # rough cap
    stt = 0.001 * exit_price * qty  # on sell side options approx
    exchange = 0.00035 * turnover
    gst = 0.18 * (brokerage + exchange)
    stamp = 0.00003 * entry * qty
    total = brokerage + stt + exchange + gst + stamp
    return pnl - total


def run_backtest(cfg: dict, logger, candles_path: str, symbol: str = "SYMBOL") -> dict:
    df = load_candles_csv(candles_path)
    tf = cfg["timeframes"]["entry"]
    # resample only when source is finer than target; skip for daily/weekly data
    try:
        delta = df["datetime"].diff().dropna().dt.total_seconds().median()
        tf_seconds = {"1min":60,"3min":180,"5min":300,"15min":900,"30min":1800}.get(tf, 300)
        if tf not in ("1min",) and delta is not None and delta < tf_seconds:
            df = df.set_index("datetime").resample({"5min":"5min","15min":"15min"}.get(tf, tf)).agg(
                {"open":"first","high":"max","low":"min","close":"last","volume":"sum"}
            ).dropna().reset_index()
    except Exception:
        pass
    df = add_all_indicators(df, cfg)

    rm = RiskManager(cfg)
    broker = PaperBroker()
    tm = TradeManager(cfg, broker, logger)

    trades = []
    equity = cfg["capital"]["allocated"]
    peak = equity
    max_dd = 0.0

    for i in range(60, len(df)):
        row = df.iloc[i]
        price = float(row["close"])
        broker.set_price(symbol, price)

        # manage open position
        if tm.has_open_position():
            ev = tm.on_price(price, candle_high=float(row["high"]), candle_low=float(row["low"]), now=row["datetime"])
            if ev or (tm.position and tm.position.status == "CLOSED"):
                # if closed by event, record
                if tm.position and tm.position.status == "CLOSED":
                    s = tm.close_summary()
                    # Approx exit price from realized pnl for charge calculation
                    approx_exit = s["entry"] + (s["realized_pnl"] / s["qty"]) if s.get("qty") else s["entry"]
                    net = _apply_charges(s["realized_pnl"], s["entry"], approx_exit, s["qty"], cfg)
                    s["realized_pnl"] = round(net, 2)
                    s["gross_pnl"] = round(s.get("realized_pnl", 0), 2)
                    rm.record_trade_close(s["realized_pnl"])
                    equity += s["realized_pnl"]
                    peak = max(peak, equity)
                    max_dd = max(max_dd, peak - equity)
                    trades.append(s)
                    tm.position = None
            continue

        # risk checks
        ok, reason = rm.can_trade()
        if not ok:
            logger.info("Backtest halted: %s", reason)
            break

        sig = evaluate_signal(df, cfg, i)
        if sig.side is None:
            continue

        entry = float(row["close"]) * (1 + cfg.get("backtest", {}).get("slippage_pct", 0.0) / 100.0)
        sl_pct = cfg["exit"]["sl_pct"] / 100.0
        sl_price = entry * (1 - sl_pct)
        qty = rm.position_size(entry, sl_price, lot_size=1)
        if qty <= 0:
            continue
        tm.open_position(symbol=symbol, side=sig.side, qty=qty, entry_price=entry, entry_time=row["datetime"])
        rm.state.trades_today += 0  # counted on close

    # close any open at end
    if tm.has_open_position():
        last = float(df.iloc[-1]["close"])
        tm.force_exit(last, "EOD_BACKTEST_END")
        s = tm.close_summary()
        approx_exit = s["entry"] + (s["realized_pnl"] / s["qty"]) if s.get("qty") else s["entry"]
        net = _apply_charges(s["realized_pnl"], s["entry"], approx_exit, s["qty"], cfg)
        s["realized_pnl"] = round(net, 2)
        rm.record_trade_close(s["realized_pnl"])
        equity += s["realized_pnl"]
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
        trades.append(s)
        tm.position = None

    wins = [t for t in trades if t.get("realized_pnl", 0) > 0]
    losses = [t for t in trades if t.get("realized_pnl", 0) <= 0]
    gross_profit = sum(t["realized_pnl"] for t in wins)
    gross_loss = abs(sum(t["realized_pnl"] for t in losses))
    report = {
        "symbol": symbol,
        "trades": len(trades),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate_pct": round((len(wins) / len(trades) * 100), 2) if trades else 0.0,
        "gross_profit": round(gross_profit, 2),
        "gross_loss": round(gross_loss, 2),
        "net_pnl": round(sum(t.get("realized_pnl", 0) for t in trades), 2),
        "profit_factor": round((gross_profit / gross_loss), 2) if gross_loss else None,
        "max_drawdown": round(max_dd, 2),
        "ending_equity": round(equity, 2),
        "expectancy": round(sum(t.get("realized_pnl", 0) for t in trades) / len(trades), 2) if trades else 0.0,
    }

    Path("reports").mkdir(parents=True, exist_ok=True)
    pd.DataFrame(trades).to_csv(f"reports/backtest_trades_{symbol}.csv", index=False)
    Path(f"reports/backtest_report_{symbol}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info("Backtest report: %s", report)
    return report
