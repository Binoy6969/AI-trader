from __future__ import annotations

import os
from .base import Order, OrderResult


class IndMoneyBroker:
    """INDmoney adapter (best-effort skeleton).

    INDmoney does not have a commonly available official public retail trading API like Kite/Dhan.
    This adapter is a placeholder for an approved/official integration.

    If you have an official INDmoney API/client credentials, set:
      INDMONEY_API_KEY, INDMONEY_ACCESS_TOKEN (or as required)
    and implement the methods below per that API.
    """

    name = "indmoney"

    def __init__(self):
        self.client = None

    def connect(self) -> None:
        api_key = os.getenv("INDMONEY_API_KEY")
        token = os.getenv("INDMONEY_ACCESS_TOKEN")
        if not api_key or not token:
            raise RuntimeError("Missing INDMONEY_API_KEY/INDMONEY_ACCESS_TOKEN env vars")
        raise NotImplementedError(
            "INDmoney official trading API integration is not wired. "
            "Provide official API docs/SDK and implement src/broker/indmoney.py."
        )

    def get_ltp(self, symbol: str) -> float:
        raise NotImplementedError("Wire INDmoney quote/LTP API.")

    def get_candles(self, symbol: str, timeframe: str, lookback: int = 200) -> list[dict]:
        raise NotImplementedError("Wire INDmoney historical candles API.")

    def place_order(self, order: Order) -> OrderResult:
        raise NotImplementedError("Wire INDmoney place order API.")

    def cancel_order(self, order_id: str) -> OrderResult:
        raise NotImplementedError("Wire INDmoney cancel order API.")

    def get_positions(self) -> list[dict]:
        return []

    def square_off_all(self) -> list[OrderResult]:
        return []
