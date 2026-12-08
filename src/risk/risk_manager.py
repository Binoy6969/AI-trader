from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RiskState:
    day_pnl: float = 0.0
    trades_today: int = 0
    consecutive_losses: int = 0
    halted: bool = False
    halt_reason: str = ""


class RiskManager:
    def __init__(self, cfg: dict):
        self.cfg = cfg["capital"]
        self.state = RiskState()

    def reset_day(self) -> None:
        self.state = RiskState()

    def can_trade(self) -> tuple[bool, str]:
        c = self.cfg
        if self.state.halted:
            return False, self.state.halt_reason
        if self.state.trades_today >= c["max_trades_per_day"]:
            return False, "max_trades_per_day_reached"
        max_loss = c["allocated"] * c["daily_max_loss_pct"] / 100
        if self.state.day_pnl <= -max_loss:
            self.state.halted = True
            self.state.halt_reason = "daily_max_loss_hit"
            return False, self.state.halt_reason
        profit_lock = c["allocated"] * c["daily_profit_lock_pct"] / 100
        if self.state.day_pnl >= profit_lock:
            self.state.halted = True
            self.state.halt_reason = "daily_profit_lock_hit"
            return False, self.state.halt_reason
        return True, "ok"

    def position_size(self, entry_price: float, sl_price: float, lot_size: int = 1) -> int:
        """Return quantity (units) rounded down to lot size."""
        risk_per_trade = self.cfg["allocated"] * self.cfg["risk_per_trade_pct"] / 100
        max_loss_per_trade = self.cfg["allocated"] * self.cfg["max_loss_per_trade_pct"] / 100
        risk_budget = min(risk_per_trade, max_loss_per_trade)
        per_unit_risk = abs(entry_price - sl_price)
        if per_unit_risk <= 0:
            return 0
        qty = int(risk_budget / per_unit_risk)
        if lot_size > 1:
            qty = (qty // lot_size) * lot_size
        return max(qty, 0)

    def record_trade_close(self, pnl: float) -> None:
        self.state.day_pnl += pnl
        self.state.trades_today += 1
        if pnl < 0:
            self.state.consecutive_losses += 1
        else:
            self.state.consecutive_losses = 0
        # re-evaluate halt
        self.can_trade()
