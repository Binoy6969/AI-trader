from __future__ import annotations

import os
from .base import Order, OrderResult


class GrowwBroker:
    """Groww adapter (best-effort skeleton).

    Groww's official public trading API availability/SDK may vary.
    This adapter expects a Python client/library you provide and credentials in env:
      GROWW_ACCESS_TOKEN (and any other keys required by your client)

    Implement get_ltp/get_candles/place_order mapping per your Groww API/client.
    """

    name = "groww"

    def __init__(self):
        self.client = None

    def connect(self) -> None:
        token = os.getenv("GROWW_ACCESS_TOKEN")
        if not token:
            raise RuntimeError("Missing GROWW_ACCESS_TOKEN env var")
        # Try common SDK names; otherwise require manual wiring.
        for mod_name in ("growwapi", "groww"):
            try:
                mod = __import__(mod_name)
                # user must adapt this to actual SDK shape
                self.client = getattr(mod, "GrowwAPI", None)
                if self.client:
                    self.client = self.client(token)
                    return
                self.client = mod
                return
            except Exception:
                continue
        raise NotImplementedError(
            "No Groww Python SDK detected. Install/provide Groww API client and wire src/broker/groww.py."
        )

    def get_ltp(self, symbol: str) -> float:
        raise NotImplementedError("Wire Groww LTP/quote API for symbol/instrument mapping.")

    def get_candles(self, symbol: str, timeframe: str, lookback: int = 200) -> list[dict]:
        raise NotImplementedError("Wire Groww historical candles API.")

    def place_order(self, order: Order) -> OrderResult:
        raise NotImplementedError("Wire Groww place order API (symbol, side, qty, order type, SL/trigger).")

    def cancel_order(self, order_id: str) -> OrderResult:
        raise NotImplementedError("Wire Groww cancel order API.")

    def get_positions(self) -> list[dict]:
        raise NotImplementedError("Wire Groww positions API.")

    def square_off_all(self) -> list[OrderResult]:
        return []
