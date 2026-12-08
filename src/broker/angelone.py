from __future__ import annotations

import os
from .base import Order, OrderResult


class AngelOneBroker:
    """Angel One SmartAPI adapter (skeleton).

    Requires: pip install smartapi-python pyotp
    Env: ANGEL_API_KEY, ANGEL_CLIENT_CODE, ANGEL_PASSWORD, ANGEL_TOTP_SECRET
    """

    name = "angelone"

    def __init__(self):
        self.smart = None
        self.auth_token = None

    def connect(self) -> None:
        try:
            from SmartApi import SmartConnect  # type: ignore
            import pyotp  # type: ignore
        except Exception as e:
            raise RuntimeError("smartapi-python/pyotp not installed. pip install smartapi-python pyotp") from e
        api_key = os.getenv("ANGEL_API_KEY")
        client_code = os.getenv("ANGEL_CLIENT_CODE")
        password = os.getenv("ANGEL_PASSWORD")
        totp_secret = os.getenv("ANGEL_TOTP_SECRET")
        if not all([api_key, client_code, password, totp_secret]):
            raise RuntimeError("Missing ANGEL_API_KEY/ANGEL_CLIENT_CODE/ANGEL_PASSWORD/ANGEL_TOTP_SECRET")
        self.smart = SmartConnect(api_key=api_key)
        totp = pyotp.TOTP(totp_secret).now()
        data = self.smart.generateSession(client_code, password, totp)
        if not data or not data.get("status"):
            raise RuntimeError(f"Angel One login failed: {data}")
        self.auth_token = data["data"]["jwtToken"]

    def get_ltp(self, symbol: str) -> float:
        raise NotImplementedError("Wire SmartAPI ltpData with exchange/token mapping.")

    def get_candles(self, symbol: str, timeframe: str, lookback: int = 200) -> list[dict]:
        raise NotImplementedError("Wire SmartAPI getCandleData with symboltoken/interval mapping.")

    def place_order(self, order: Order) -> OrderResult:
        try:
            params = {
                "variety": "NORMAL",
                "tradingsymbol": order.symbol,
                "symboltoken": order.meta.get("symboltoken"),
                "transactiontype": "BUY" if order.side == "BUY" else "SELL",
                "exchange": order.meta.get("exchange", "NFO"),
                "ordertype": "MARKET" if order.order_type == "MARKET" else "STOPLOSS_MARKET",
                "producttype": "INTRADAY",
                "duration": "DAY",
                "price": order.price or 0,
                "triggerprice": order.trigger_price or 0,
                "quantity": order.quantity,
            }
            res = self.smart.placeOrder(params)
            ok = bool(res)
            return OrderResult(ok=ok, order_id=str(res), status="PLACED" if ok else "ERROR", message=str(res), fill_price=order.price)
        except Exception as e:
            return OrderResult(ok=False, order_id="", status="ERROR", message=str(e))

    def cancel_order(self, order_id: str) -> OrderResult:
        try:
            res = self.smart.cancelOrder(order_id, variety="NORMAL")
            return OrderResult(ok=bool(res), order_id=order_id, status="CANCELLED", message=str(res))
        except Exception as e:
            return OrderResult(ok=False, order_id=order_id, status="ERROR", message=str(e))

    def get_positions(self) -> list[dict]:
        res = self.smart.position()
        if isinstance(res, dict):
            return res.get("data") or []
        return []

    def square_off_all(self) -> list[OrderResult]:
        results = []
        for p in self.get_positions():
            qty = abs(int(float(p.get("netqty", 0) or 0)))
            if qty == 0:
                continue
            side = "SELL" if float(p.get("netqty", 0)) > 0 else "BUY"
            results.append(self.place_order(Order(symbol=p.get("tradingsymbol", ""), side=side, quantity=qty, order_type="MARKET", meta={"symboltoken": p.get("symboltoken"), "exchange": p.get("exchange", "NFO")})))
        return results
