"""Paper-trading runner (simulated).

This runner demonstrates the live loop using the PaperBroker.
For real paper/live trading, wire a broker data feed (candles/LTP/option chain)
and run the same TradeManager/RiskManager logic.

Usage:
  python run_paper.py --config config/config.yaml --data data/sample_nifty_5min.csv --symbol NIFTY
"""
from __future__ import annotations

import argparse
import time

from src.utils import load_config, setup_logger, now_ist
from src.data.data_loader import load_candles_csv
from src.indicators.indicators import add_all_indicators
from src.strategy.signal_engine import evaluate_signal
from src.risk.risk_manager import RiskManager
from src.broker.paper import PaperBroker
from src.execution.trade_manager import TradeManager
from src.alerts.alerts import Alerter


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/config.yaml")
    ap.add_argument("--data", required=True, help="CSV data to simulate ticks/candles")
    ap.add_argument("--symbol", default="NIFTY")
    ap.add_argument("--sleep", type=float, default=0.0, help="Seconds between candles (0 for fast sim)")
    args = ap.parse_args()

    cfg = load_config(args.config)
    cfg["app"]["mode"] = "paper"
    logger = setup_logger(level=cfg.get("app", {}).get("log_level", "INFO"))
    alerter = Alerter(cfg, logger)
    broker = PaperBroker()
    rm = RiskManager(cfg)
    tm = TradeManager(cfg, broker, logger)

    df = add_all_indicators(load_candles_csv(args.data), cfg)
    logger.info("Paper run started | symbol=%s rows=%s capital=%.2f", args.symbol, len(df), cfg["capital"]["allocated"])
    alerter.send("BOT_START", f"Paper bot started for {args.symbol}")

    for i in range(60, len(df)):
        row = df.iloc[i]
        ltp = float(row["close"])
        broker.set_price(args.symbol, ltp)

        # manage open position
        if tm.has_open_position():
            ev = tm.on_price(ltp, candle_high=float(row["high"]), candle_low=float(row["low"]), now=row["datetime"])
            if ev:
                alerter.send(ev["event"], f"{args.symbol} pnl={ev.get('pnl'):.2f} price={ev.get('price')}")
                if tm.position and tm.position.status == "CLOSED":
                    rm.record_trade_close(tm.position.realized_pnl)
                    alerter.send("POSITION_CLOSED", str(tm.close_summary()))
                    tm.position = None
            if args.sleep:
                time.sleep(args.sleep)
            continue

        ok, reason = rm.can_trade()
        if not ok:
            logger.info("Trading halted: %s", reason)
            alerter.send("HALT", reason)
            break

        sig = evaluate_signal(df, cfg, i)
        if sig.side is None:
            continue

        # option premium simulation: use candle close as premium proxy for demo
        entry = ltp
        sl_price = entry * (1 - cfg["exit"]["sl_pct"] / 100.0)
        qty = rm.position_size(entry, sl_price, lot_size=1)
        if qty <= 0:
            logger.info("Position size 0 (capital/SL too small for this price). Skipping.")
            continue

        pos = tm.open_position(symbol=f"{args.symbol}-OPT-{sig.side}", side=sig.side, qty=qty, entry_price=entry, entry_time=row["datetime"])
        if pos:
            alerter.send("ENTRY", f"{pos.side} {pos.symbol} qty={pos.qty} entry={pos.entry_price} sl={pos.sl_price} tp1={pos.tp1_price}")
        if args.sleep:
            time.sleep(args.sleep)

    # square off at end
    if tm.has_open_position():
        last = float(df.iloc[-1]["close"])
        ev = tm.force_exit(last, "PAPER_EOD_SQUARE_OFF")
        if tm.position:
            rm.record_trade_close(tm.position.realized_pnl)
            alerter.send("SQUARE_OFF", str(tm.close_summary()))
            tm.position = None

    print("\n=== PAPER RUN SUMMARY ===")
    print(f"Day PnL: {rm.state.day_pnl:.2f}")
    print(f"Trades: {rm.state.trades_today}")
    print(f"Halted: {rm.state.halted} ({rm.state.halt_reason})")


if __name__ == "__main__":
    main()
