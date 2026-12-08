from __future__ import annotations

import csv
import json
import logging
import os
from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

IST = "Asia/Kolkata"

def _ist_tz():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(IST)
    except Exception:
        from datetime import timezone, timedelta
        return timezone(timedelta(hours=5, minutes=30))  # IST fallback


def load_config(config_path: str = "config/config.yaml") -> dict[str, Any]:
    load_dotenv()
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # env overrides
    cfg.setdefault("app", {})
    cfg.setdefault("broker", {})
    cfg.setdefault("capital", {})
    cfg["app"]["mode"] = os.getenv("BOT_MODE", cfg["app"].get("mode", "paper"))
    cfg["broker"]["name"] = os.getenv("BROKER", cfg["broker"].get("name", "paper"))
    cfg["app"]["live_confirm_env"] = os.getenv("LIVE_CONFIRM", "false")
    # Custom capital amount override (INR)
    capital_env = os.getenv("CAPITAL_AMOUNT")
    if capital_env:
        try:
            cfg["capital"]["allocated"] = float(capital_env)
        except ValueError:
            pass
    if float(cfg["capital"].get("allocated", 0)) <= 0:
        raise ValueError("capital.allocated must be > 0. Set a custom amount in config.yaml or CAPITAL_AMOUNT env.")
    return cfg


def ensure_dirs() -> None:
    for p in ("logs", "reports", "data/cache"):
        Path(p).mkdir(parents=True, exist_ok=True)


def setup_logger(name: str = "bot", level: str = "INFO", log_file: str = "logs/bot.log") -> logging.Logger:
    ensure_dirs()
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    fh = logging.FileHandler(log_file)
    fh.setFormatter(fmt)
    logger.addHandler(sh)
    logger.addHandler(fh)
    return logger


def now_ist() -> datetime:
    return datetime.now(_ist_tz())


def to_jsonable(obj: Any) -> Any:
    if is_dataclass(obj):
        return asdict(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, Path):
        return str(obj)
    return obj


def append_csv(path: str, row: dict[str, Any]) -> None:
    ensure_dirs()
    p = Path(path)
    exists = p.exists()
    with p.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        if not exists:
            writer.writeheader()
        writer.writerow({k: json.dumps(v, default=to_jsonable) if isinstance(v, (dict, list)) else v for k, v in row.items()})


def is_live_confirmed(cfg: dict[str, Any]) -> bool:
    token = cfg.get("app", {}).get("live_confirm_token")
    return cfg.get("app", {}).get("mode") == "live" and cfg.get("app", {}).get("live_confirm_env") == token
