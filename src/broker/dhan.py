from __future__ import annotations

import os
from .base import Order, OrderResult


class DhanBroker:
    """DhanHQ adapter (skeleton).

    Requires: pip install dhanhq
    Env: DHAN_CLIENT_ID, DHAN_ACCESS_TOKEN
    Note: Symbol/instrument mapping (security_id, exchange segment) must be wired
    for your instrument master before live use.
    """

    name = "dhan"

    def __init__(self):
        self.client = None

    def connect(self) -> None:
        try:
            from dhanhq import dhanhq  # type: ignore
        except Exception as e:
            raise RuntimeError("dhanhq not installed. pip install dhanhq") from e
        client_id = os.getenv("DHAN_CLIENT_ID")
        access_token = os.getenv("DHAN_ACCESS_TOKEN")
        if not client_id or not access_token:
            raise RuntimeError("Missing DHAN_CLIENT_ID/DHAN_ACCESS_TOKEN env vars")
        self.client = dhanhq(client_id, access_token)

    def get_ltp(self, symbol: str) -> float:
        # symbol should be mapped to (exchange_segment, security_id) in real integration
        raise NotImplementedError("Map symbol to Dhan security_id and call quote/ltp API.")

    def get_candles(self, symbol: str, timeframe: str, lookback: int = 200) -> list[dict]:
        raise NotImplementedError("Wire Dhan historical data API with security_id/timeframe mapping.")

    def place_order(self, order: Order) -> OrderResult:
        try:
            # Minimal mapping example; adjust for actual Dhan SDK signature.
            txn = self.client.BUY if order.side == "BUY" else self.client.SELL
            order_type = self.client.MARKET if order.order_type == "MARKET" else self.client.SL_MARKET
            res = self.client.place_order(
                security_id=order.meta.get("security_id", order.symbol),
                exchange_segment=order.meta.get("exchange_segment", self.client.NSE_FNO),
                transaction_type=txn,
                quantity=order.quantity,
                order_type=order_type,
                product_type=self.client.INTRA,
                price=order.price or 0,
                trigger_price=order.trigger_price or 0,
                tag=order.tag,
            )
            ok = isinstance(res, dict) and res.get("status") == "success"
            return OrderResult(
                ok=ok,
                order_id=str(res.get("data", {}).get("orderId", "")) if isinstance(res, dict) else "",
                status="PLACED" if ok else "ERROR",
                message=str(res),
                fill_price=order.price,
                raw=res if isinstance(res, dict) else {"raw": res},
            )
        except Exception as e:
            return OrderResult(ok=False, order_id="", status="ERROR", message=str(e))

    def cancel_order(self, order_id: str) -> OrderResult:
        try:
            res = self.client.cancel_order(order_id)
            ok = isinstance(res, dict) and res.get("status") == "success"
            return OrderResult(ok=ok, order_id=order_id, status="CANCELLED" if ok else "ERROR", message=str(res))
        except Exception as e:
            return OrderResult(ok=False, order_id=order_id, status="ERROR", message=str(e))

    def get_positions(self) -> list[dict]:
        res = self.client.get_positions()
        if isinstance(res, dict):
            return res.get("data", []) or []
        return []

    def square_off_all(self) -> list[OrderResult]:
        results = []
        for p in self.get_positions():
            qty = abs(int(p.get("netQty", 0) or 0))
            if qty == 0:
                continue
            side = "SELL" if int(p.get("netQty", 0)) > 0 else "BUY"
            results.append(self.place_order(Order(symbol=str(p.get("tradingSymbol", "")), side=side, quantity=qty, order_type="MARKET", meta={"security_id": p.get("securityId"), "exchange_segment": p.get("exchangeSegment")})))
        return results
