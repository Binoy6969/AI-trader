from __future__ import annotations

import os
from .base import Order, OrderResult


class ZerodhaBroker:
    """Zerodha Kite Connect adapter skeleton.

    NOTE: This is a minimal, safe skeleton. You must install kiteconnect and
    provide valid credentials/tokens. Keep PAPER_TRADING=true until tested.
    """

    name = "zerodha"

    def __init__(self):
        self.kite = None

    def connect(self) -> None:
        try:
            from kiteconnect import KiteConnect  # type: ignore
        except Exception as e:
            raise RuntimeError("kiteconnect not installed. pip install kiteconnect") from e
        api_key = os.getenv("KITE_API_KEY")
        access_token = os.getenv("KITE_ACCESS_TOKEN")
        if not api_key or not access_token:
            raise RuntimeError("Missing KITE_API_KEY/KITE_ACCESS_TOKEN env vars")
        self.kite = KiteConnect(api_key=api_key)
        self.kite.set_access_token(access_token)

    def get_ltp(self, symbol: str) -> float:
        data = self.kite.ltp(symbol)
        return float(list(data.values())[0]["last_price"])

    def get_candles(self, symbol: str, timeframe: str, lookback: int = 200) -> list[dict]:
        raise NotImplementedError("Wire instrument_token + kite.historical_data() for your instrument")

    def place_order(self, order: Order) -> OrderResult:
        try:
            variety = self.kite.VARIETY_REGULAR
            params = {
                "variety": variety,
                "exchange": self.kite.EXCHANGE_NFO,
                "tradingsymbol": order.symbol,
                "transaction_type": self.kite.TRANSACTION_TYPE_BUY if order.side == "BUY" else self.kite.TRANSACTION_TYPE_SELL,
                "quantity": order.quantity,
                "order_type": order.order_type,
                "product": self.kite.PRODUCT_MIS,
            }
            if order.price is not None:
                params["price"] = order.price
            if order.trigger_price is not None:
                params["trigger_price"] = order.trigger_price
            oid = self.kite.place_order(**params)
            return OrderResult(ok=True, order_id=str(oid), status="PLACED", fill_price=order.price)
        except Exception as e:
            return OrderResult(ok=False, order_id="", status="ERROR", message=str(e))

    def cancel_order(self, order_id: str) -> OrderResult:
        try:
            self.kite.cancel_order(variety=self.kite.VARIETY_REGULAR, order_id=order_id)
            return OrderResult(ok=True, order_id=order_id, status="CANCELLED")
        except Exception as e:
            return OrderResult(ok=False, order_id=order_id, status="ERROR", message=str(e))

    def get_positions(self) -> list[dict]:
        return self.kite.positions().get("day", [])

    def square_off_all(self) -> list[OrderResult]:
        results = []
        for p in self.get_positions():
            qty = abs(int(p.get("quantity", 0)))
            if qty == 0:
                continue
            side = "SELL" if p.get("quantity", 0) > 0 else "BUY"
            results.append(self.place_order(Order(symbol=p["tradingsymbol"], side=side, quantity=qty, order_type="MARKET")))
        return results
