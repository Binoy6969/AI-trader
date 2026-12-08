from __future__ import annotations

import os
import requests


class Alerter:
    def __init__(self, cfg: dict, logger):
        self.cfg = cfg.get("alerts", {})
        self.logger = logger

    def send(self, title: str, message: str) -> None:
        text = f"[{title}] {message}"
        if self.cfg.get("console", True):
            self.logger.info("ALERT %s", text)
        if self.cfg.get("telegram", False):
            self._telegram(text)

    def _telegram(self, text: str) -> None:
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat_id = os.getenv("TELEGRAM_CHAT_ID")
        if not token or not chat_id:
            self.logger.warning("Telegram alert enabled but TELEGRAM_BOT_TOKEN/CHAT_ID missing")
            return
        try:
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            requests.post(url, json={"chat_id": chat_id, "text": text}, timeout=10)
        except Exception as e:
            self.logger.error("Telegram alert failed: %s", e)
