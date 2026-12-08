"""Live runner (REAL ORDERS) - safety gated.

DO NOT RUN until:
- you have backtested and paper traded
- API credentials are set in .env
- config is reviewed (capital, SL/TP, max loss, broker)
- you understand the risks

Safety gates:
- BOT_MODE=live
- LIVE_CONFIRM=YES_I_UNDERSTAND_LIVE_TRADING
- config.app.mode must be 'live'

Usage:
  BOT_MODE=live LIVE_CONFIRM=YES_I_UNDERSTAND_LIVE_TRADING BROKER=zerodha python run_live.py --config config/config.yaml
"""
from __future__ import annotations

import argparse
import time

from src.utils import load_config, setup_logger, is_live_confirmed
from src.broker.factory import create_broker
from src.alerts.alerts import Alerter


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/config.yaml")
    args = ap.parse_args()

    cfg = load_config(args.config)
    logger = setup_logger(level=cfg.get("app", {}).get("log_level", "INFO"))
    alerter = Alerter(cfg, logger)

    if not is_live_confirmed(cfg):
        raise SystemExit(
            "LIVE MODE BLOCKED. Set BOT_MODE=live and LIVE_CONFIRM=YES_I_UNDERSTAND_LIVE_TRADING "
            "and config.app.mode=live only after full testing."
        )

    broker = create_broker(cfg["broker"]["name"])
    broker.connect()
    logger.warning("LIVE TRADING STARTED with broker=%s. Manual kill switch: Ctrl+C", broker.name)
    alerter.send("LIVE_START", f"Live bot started with broker {broker.name}")

    # NOTE: Wire real candle/LTP/option-chain feed here.
    # This loop is a safe placeholder that shows the required structure.
    try:
        while True:
            logger.info("Live loop heartbeat. Wire broker data feed + strategy evaluation here.")
            time.sleep(5)
    except KeyboardInterrupt:
        logger.warning("Kill switch (Ctrl+C) received. Squaring off all positions...")
        try:
            results = broker.square_off_all()
            logger.info("Square off results: %s", results)
            alerter.send("KILL_SWITCH", f"Squared off: {results}")
        except Exception as e:
            logger.exception("Square off failed: %s", e)
            alerter.send("KILL_SWITCH_ERROR", str(e))
        raise


if __name__ == "__main__":
    main()
