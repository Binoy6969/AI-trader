"""Run backtest on CSV candle data.

Usage:
  python run_backtest.py --config config/config.yaml --data data/sample_nifty_5min.csv --symbol NIFTY

CSV columns required: datetime,open,high,low,close[,volume]
"""
from __future__ import annotations

import argparse

from src.utils import load_config, setup_logger
from src.backtest.backtester import run_backtest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/config.yaml")
    ap.add_argument("--data", required=True, help="Path to CSV candle data")
    ap.add_argument("--symbol", default="NIFTY")
    args = ap.parse_args()

    cfg = load_config(args.config)
    logger = setup_logger(level=cfg.get("app", {}).get("log_level", "INFO"))
    logger.info("Starting backtest | symbol=%s data=%s", args.symbol, args.data)
    report = run_backtest(cfg, logger, candles_path=args.data, symbol=args.symbol)
    print("\n=== BACKTEST REPORT ===")
    for k, v in report.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
