from __future__ import annotations

from .paper import PaperBroker
from .zerodha import ZerodhaBroker
from .dhan import DhanBroker
from .angelone import AngelOneBroker
from .groww import GrowwBroker
from .indmoney import IndMoneyBroker


def create_broker(name: str):
    name = (name or "paper").lower()
    if name == "paper":
        return PaperBroker()
    if name == "zerodha":
        return ZerodhaBroker()
    if name == "dhan":
        return DhanBroker()
    if name in {"angelone", "angel_one", "angel"}:
        return AngelOneBroker()
    if name == "groww":
        return GrowwBroker()
    if name in {"indmoney", "ind_money", "indm"}:
        return IndMoneyBroker()
    raise ValueError(f"Unknown broker: {name}. Supported: paper, zerodha, dhan, angelone, groww, indmoney")
