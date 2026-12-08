from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Order:
    symbol: str
    side: str          # BUY or SELL
    quantity: int
    order_type: str    # MARKET | SL-M | SL-L
    price: float | None = None
    trigger_price: float | None = None
    tag: str = ""
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class OrderResult:
    ok: bool
    order_id: str
    status: str
    message: str = ""
    fill_price: float | None = None
    raw: dict[str, Any] = field(default_factory=dict)


class Broker(Protocol):
    name: str

    def connect(self) -> None: ...
    def get_ltp(self, symbol: str) -> float: ...
    def get_candles(self, symbol: str, timeframe: str, lookback: int = 200) -> list[dict]: ...
    def place_order(self, order: Order) -> OrderResult: ...
    def cancel_order(self, order_id: str) -> OrderResult: ...
    def get_positions(self) -> list[dict]: ...
    def square_off_all(self) -> list[OrderResult]: ...
