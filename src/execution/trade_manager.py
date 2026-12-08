from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.broker.base import Order, Broker


@dataclass
class Position:
    symbol: str
    side: str  # CE or PE
    qty: int
    entry_price: float
    sl_price: float
    tp1_price: float
    tp2_price: float
    max_target_price: float
    entry_time: Any = None
    sl_order_id: str = ""
    tp1_hit: bool = False
    tp2_hit: bool = False
    closed_qty: int = 0
    realized_pnl: float = 0.0
    trail_active: bool = False
    best_price: float = 0.0
    status: str = "OPEN"  # OPEN, CLOSED
    notes: list[str] = field(default_factory=list)


class TradeManager:
    def __init__(self, cfg: dict, broker: Broker, logger):
        self.cfg = cfg
        self.broker = broker
        self.logger = logger
        self.position: Position | None = None

    def has_open_position(self) -> bool:
        return self.position is not None and self.position.status == "OPEN"

    def _calc_levels(self, entry: float, side: str) -> dict[str, float]:
        ex = self.cfg["exit"]
        sl_pct = ex["sl_pct"] / 100.0
        sl = entry * (1 - sl_pct)
        tp1 = entry * (1 + ex["tp1_pct"] / 100.0)
        tp2 = entry * (1 + ex["tp2_pct"] / 100.0)
        max_tp = entry * (1 + ex.get("max_target_pct", 100) / 100.0)
        # For option buying, CE/PE both profit when premium rises (we buy the option)
        return {"sl": round(sl, 2), "tp1": round(tp1, 2), "tp2": round(tp2, 2), "max_tp": round(max_tp, 2)}

    def open_position(self, symbol: str, side: str, qty: int, entry_price: float, entry_time=None) -> Position | None:
        if qty <= 0:
            self.logger.warning("Qty 0, skipping trade")
            return None
        levels = self._calc_levels(entry_price, side)
        # risk-reward check
        risk = entry_price - levels["sl"]
        reward = levels["tp1"] - entry_price
        rr = reward / risk if risk > 0 else 0
        min_rr = self.cfg["exit"].get("min_rr", 1.5)
        if rr < min_rr:
            self.logger.info("Trade rejected: RR %.2f < %.2f", rr, min_rr)
            return None

        # place entry
        entry_order = Order(symbol=symbol, side="BUY", quantity=qty, order_type="MARKET", price=entry_price, tag="ENTRY")
        res = self.broker.place_order(entry_order)
        if not res.ok:
            self.logger.error("Entry order failed: %s", res.message)
            return None
        fill = res.fill_price or entry_price

        # recompute levels from fill
        levels = self._calc_levels(fill, side)
        pos = Position(
            symbol=symbol, side=side, qty=qty, entry_price=fill,
            sl_price=levels["sl"], tp1_price=levels["tp1"], tp2_price=levels["tp2"],
            max_target_price=levels["max_tp"], entry_time=entry_time, best_price=fill,
        )

        # place SL order
        sl_order = Order(
            symbol=symbol, side="SELL", quantity=qty,
            order_type=self.cfg["broker"].get("sl_order_type", "SL-M"),
            trigger_price=levels["sl"],
            price=round(levels["sl"] - self.cfg["broker"].get("sl_limit_offset_points", 1.0), 2),
            tag="SL",
        )
        sl_res = self.broker.place_order(sl_order)
        if sl_res.ok:
            pos.sl_order_id = sl_res.order_id
        else:
            self.logger.error("SL placement failed: %s. Falling back to monitored exit only.", sl_res.message)
            pos.notes.append("sl_order_failed_monitoring_only")

        self.position = pos
        self.logger.info("OPEN %s %s qty=%s entry=%.2f sl=%.2f tp1=%.2f tp2=%.2f", side, symbol, qty, fill, pos.sl_price, pos.tp1_price, pos.tp2_price)
        return pos

    def _sell(self, pos: Position, qty: int, price: float, tag: str) -> float:
        qty = min(qty, pos.qty - pos.closed_qty)
        if qty <= 0:
            return 0.0
        res = self.broker.place_order(Order(symbol=pos.symbol, side="SELL", quantity=qty, order_type="MARKET", price=price, tag=tag))
        fill = res.fill_price or price
        pnl = (fill - pos.entry_price) * qty
        pos.closed_qty += qty
        pos.realized_pnl += pnl
        self.logger.info("EXIT %s qty=%s price=%.2f pnl=%.2f tag=%s", pos.symbol, qty, fill, pnl, tag)
        if pos.closed_qty >= pos.qty:
            pos.status = "CLOSED"
        return pnl

    def _move_sl_to_breakeven(self, pos: Position) -> None:
        if not self.cfg["exit"].get("move_sl_to_breakeven_at_tp1", True):
            return
        buffer = self.cfg["exit"].get("breakeven_buffer_points", 1.0)
        new_sl = round(pos.entry_price + buffer, 2)
        if new_sl > pos.sl_price:
            pos.sl_price = new_sl
            pos.trail_active = True
            pos.notes.append(f"sl_moved_to_be:{new_sl}")
            self.logger.info("SL moved to breakeven: %.2f", new_sl)

    def _trail_sl(self, pos: Position, ltp: float) -> None:
        if not self.cfg["exit"].get("trailing_enabled", True) or not pos.trail_active:
            return
        method = self.cfg["exit"].get("trailing_method", "fixed_points")
        new_sl = pos.sl_price
        if method == "fixed_points":
            step = self.cfg["exit"].get("trail_step_points", 10.0)
            lock = self.cfg["exit"].get("trail_lock_points", 10.0)
            # Trail based on best price seen since entry (best_price updated from candle high)
            # Move SL up when best price has advanced enough beyond current locked level.
            if pos.best_price - (pos.sl_price + lock) >= 0 and (pos.best_price - pos.entry_price) >= step:
                candidate = round(pos.best_price - lock, 2)
                if candidate > pos.sl_price:
                    new_sl = candidate
        elif method == "fixed_pct":
            pct = self.cfg["exit"].get("trail_pct", 10.0) / 100.0
            candidate = round(ltp * (1 - pct), 2)
            new_sl = max(new_sl, candidate)
        # atr/supertrend/swing can be plugged in with indicator context
        if new_sl > pos.sl_price:
            pos.sl_price = new_sl
            self.logger.info("Trailing SL moved to %.2f (ltp=%.2f)", new_sl, ltp)

    def on_price(self, ltp: float, candle_high: float = None, candle_low: float = None, now=None) -> dict | None:
        """Evaluate exits on latest price. Returns event dict when action taken."""
        pos = self.position
        if not pos or pos.status != "OPEN":
            return None
        high = candle_high if candle_high is not None else ltp
        low = candle_low if candle_low is not None else ltp
        pos.best_price = max(pos.best_price, high)

        conservative = self.cfg["exit"].get("conservative_same_candle", True)
        sl_hit = low <= pos.sl_price
        tp2_hit = high >= pos.tp2_price and not pos.tp2_hit
        tp1_hit = high >= pos.tp1_price and not pos.tp1_hit
        max_hit = high >= pos.max_target_price

        # conservative: if SL and TP same candle, treat as SL
        if conservative and sl_hit and (tp1_hit or tp2_hit or max_hit):
            pnl = self._sell(pos, pos.qty - pos.closed_qty, pos.sl_price, "SL_HIT_SAME_CANDLE")
            return {"event": "SL_HIT", "pnl": pnl, "price": pos.sl_price}

        if sl_hit:
            pnl = self._sell(pos, pos.qty - pos.closed_qty, pos.sl_price, "SL_HIT")
            return {"event": "SL_HIT", "pnl": pnl, "price": pos.sl_price}

        if max_hit:
            pnl = self._sell(pos, pos.qty - pos.closed_qty, pos.max_target_price, "MAX_TARGET")
            return {"event": "MAX_TARGET", "pnl": pnl, "price": pos.max_target_price}

        if tp1_hit:
            book_qty = max(1, int(pos.qty * self.cfg["exit"].get("tp1_book_pct", 50) / 100.0))
            # keep at least 1 for runner if possible
            if book_qty >= pos.qty:
                book_qty = max(1, pos.qty - 1) if pos.qty > 1 else pos.qty
            pnl = self._sell(pos, book_qty, pos.tp1_price, "TP1")
            pos.tp1_hit = True
            self._move_sl_to_breakeven(pos)
            return {"event": "TP1", "pnl": pnl, "price": pos.tp1_price}

        if tp2_hit:
            remaining = pos.qty - pos.closed_qty
            book_qty = max(1, int(remaining * self.cfg["exit"].get("tp2_book_pct", 50) / 100.0))
            if remaining > 1 and book_qty >= remaining:
                book_qty = remaining - 1
            pnl = self._sell(pos, book_qty, pos.tp2_price, "TP2")
            pos.tp2_hit = True
            pos.trail_active = True
            return {"event": "TP2", "pnl": pnl, "price": pos.tp2_price}

        # trail after TP1
        self._trail_sl(pos, ltp)
        return None

    def force_exit(self, price: float, reason: str = "FORCE_EXIT") -> dict | None:
        pos = self.position
        if not pos or pos.status != "OPEN":
            return None
        pnl = self._sell(pos, pos.qty - pos.closed_qty, price, reason)
        return {"event": reason, "pnl": pnl, "price": price}

    def close_summary(self) -> dict:
        pos = self.position
        if not pos:
            return {}
        return {
            "symbol": pos.symbol, "side": pos.side, "qty": pos.qty,
            "entry": pos.entry_price, "realized_pnl": round(pos.realized_pnl, 2),
            "status": pos.status, "tp1_hit": pos.tp1_hit, "tp2_hit": pos.tp2_hit,
            "notes": ";".join(pos.notes),
        }
