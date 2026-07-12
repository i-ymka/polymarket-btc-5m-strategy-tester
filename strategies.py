"""Pluggable betting strategies.

A strategy inspects the market on every tick and decides whether to place one
simulated bet. The engine handles everything else (discovery, timing, the
one-bet-per-round lock, resolution, P&L), so a strategy is just a small,
self-contained rule. Add your own by subclassing `Strategy` and registering it
in `STRATEGIES`.
"""

from abc import ABC, abstractmethod
from typing import Optional

from simulator import Decision, MarketTick, profit_if_win


def _ask_for(tick: MarketTick, side: str) -> Optional[float]:
    ask = tick.up_ask if side == "up" else tick.down_ask
    if ask is None or not (0.0 < ask <= 1.0):
        return None
    return ask


class Strategy(ABC):
    """Base class. `decide` returns a Decision to bet, or None to skip."""
    name = "base"

    @abstractmethod
    def decide(self, tick: MarketTick) -> Optional[Decision]:
        ...

    def describe(self) -> str:
        return self.name


class Favorite(Strategy):
    """Bet a side while it is a strong favorite: enter when the potential
    profit on the stake is <= `threshold` (i.e. the side is priced high)."""
    name = "favorite"

    def __init__(self, side: str = "up", threshold: float = 0.10,
                 bet_size: float = 1.0):
        self.side = side
        self.threshold = threshold
        self.bet_size = bet_size

    def decide(self, tick: MarketTick) -> Optional[Decision]:
        ask = _ask_for(tick, self.side)
        if ask is None:
            return None
        if profit_if_win(ask, self.bet_size) <= self.threshold:
            return Decision(self.side, self.bet_size)
        return None

    def describe(self) -> str:
        return (f"favorite(side={self.side}, profit<=${self.threshold:.2f}, "
                f"stake=${self.bet_size:.2f})")


class Longshot(Strategy):
    """Bet a side while it is a cheap underdog: enter when its price is
    <= `threshold` (small stake, large payoff if it hits)."""
    name = "longshot"

    def __init__(self, side: str = "up", threshold: float = 0.10,
                 bet_size: float = 1.0):
        self.side = side
        self.threshold = threshold
        self.bet_size = bet_size

    def decide(self, tick: MarketTick) -> Optional[Decision]:
        ask = _ask_for(tick, self.side)
        if ask is None:
            return None
        if ask <= self.threshold:
            return Decision(self.side, self.bet_size)
        return None

    def describe(self) -> str:
        return (f"longshot(side={self.side}, price<=${self.threshold:.2f}, "
                f"stake=${self.bet_size:.2f})")


class Threshold(Strategy):
    """Generic price rule: bet a side when its price is `op` the value, where
    `op` is 'le' (<=) or 'ge' (>=). Subsumes the others when you want raw
    control over the trigger price."""
    name = "threshold"

    def __init__(self, side: str = "up", op: str = "ge", value: float = 0.90,
                 bet_size: float = 1.0):
        if op not in ("le", "ge"):
            raise ValueError("op must be 'le' or 'ge'")
        self.side = side
        self.op = op
        self.value = value
        self.bet_size = bet_size

    def decide(self, tick: MarketTick) -> Optional[Decision]:
        ask = _ask_for(tick, self.side)
        if ask is None:
            return None
        hit = ask <= self.value if self.op == "le" else ask >= self.value
        return Decision(self.side, self.bet_size) if hit else None

    def describe(self) -> str:
        sym = "<=" if self.op == "le" else ">="
        return (f"threshold(side={self.side}, price{sym}${self.value:.2f}, "
                f"stake=${self.bet_size:.2f})")


STRATEGIES = {
    Favorite.name: Favorite,
    Longshot.name: Longshot,
    Threshold.name: Threshold,
}
