from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from .base import Order, OrderResult


class PaperBroker:
    """Simple paper broker for simulation/backtest integration."""

    name = "paper"

    def __init__(self):
        self._ids = itertools.count(1)
        self.positions: dict[str, dict] = {}
        self.orders: list[dict] = []
        self.prices: dict[str, float] = {}

    def connect(self) -> None:
        return None

    def set_price(self, symbol: str, price: float) -> None:
        self.prices[symbol] = float(price)

    def get_ltp(self, symbol: str) -> float:
        return float(self.prices.get(symbol, 0.0))

    def get_candles(self, symbol: str, timeframe: str, lookback: int = 200) -> list[dict]:
        return []  # backtest feeds candles directly

    def place_order(self, order: Order) -> OrderResult:
        oid = f"PAPER-{next(self._ids)}"
        fill = order.price if order.price is not None else self.get_ltp(order.symbol)
        # market fallback
        if fill == 0.0 and order.trigger_price:
            fill = float(order.trigger_price)
        rec = {"order_id": oid, "order": order, "fill_price": fill, "status": "FILLED"}
        self.orders.append(rec)
        pos = self.positions.setdefault(order.symbol, {"symbol": order.symbol, "qty": 0, "avg_price": 0.0})
        if order.side.upper() == "BUY":
            new_qty = pos["qty"] + order.quantity
            if new_qty > 0:
                pos["avg_price"] = ((pos["avg_price"] * pos["qty"]) + (fill * order.quantity)) / new_qty
            pos["qty"] = new_qty
        else:
            pos["qty"] = max(0, pos["qty"] - order.quantity)
        return OrderResult(ok=True, order_id=oid, status="FILLED", message="paper_fill", fill_price=fill, raw=rec)

    def cancel_order(self, order_id: str) -> OrderResult:
        return OrderResult(ok=True, order_id=order_id, status="CANCELLED", message="paper_cancel")

    def get_positions(self) -> list[dict]:
        return [p for p in self.positions.values() if p.get("qty", 0) != 0]

    def square_off_all(self) -> list[OrderResult]:
        results = []
        for p in self.get_positions():
            res = self.place_order(Order(symbol=p["symbol"], side="SELL", quantity=p["qty"], order_type="MARKET"))
            results.append(res)
        return results
