"""Core simulation types: what a strategy sees, what it decides, and how the
session's money is accounted for.

Everything here is hypothetical - no real orders are ever placed.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class MarketTick:
    """Snapshot a strategy sees on each poll inside a 5-minute window.

    `up_ask` / `down_ask` are the cheapest prices to buy each side right now
    (None when that side of the book is empty). `seconds_left` is the time until
    the window closes, so time-based strategies are possible too.
    """
    slug: str
    up_ask: Optional[float]
    down_ask: Optional[float]
    seconds_left: float


@dataclass
class Decision:
    """A strategy's choice to place one simulated bet."""
    side: str      # "up" or "down"
    size: float    # stake in USD


def profit_if_win(price: float, size: float) -> float:
    """Profit on a `size` bet bought at `price` if it wins.

    Buying for `size` at price p gives size/p shares, each worth $1 on a win,
    so profit = size * (1 - p) / p.
    """
    return size * (1.0 - price) / price


@dataclass
class RoundState:
    """Tracks one round: whether a bet was placed and its terms."""
    slug: str
    entered: bool = False
    side: str = ""
    size: float = 0.0
    entry_price: float = 0.0
    win_profit: float = 0.0   # profit if this bet wins

    def apply(self, decision: Decision, price: float) -> None:
        self.entered = True
        self.side = decision.side
        self.size = decision.size
        self.entry_price = price
        self.win_profit = profit_if_win(price, decision.size)


@dataclass
class SessionStats:
    """Running win/loss counts and money for the whole session."""
    wins: int = 0
    losses: int = 0
    staked: float = 0.0    # total hypothetical money put at risk
    pnl: float = 0.0       # net profit/loss

    def record(self, won: bool, size: float, win_profit: float) -> float:
        """Record one settled bet; returns its P&L (for logging/CSV)."""
        trade_pnl = win_profit if won else -size
        self.pnl += trade_pnl
        self.staked += size
        if won:
            self.wins += 1
        else:
            self.losses += 1
        return trade_pnl

    @property
    def total(self) -> int:
        return self.wins + self.losses

    @property
    def win_rate(self) -> float:
        return self.wins / self.total if self.total else 0.0

    @property
    def roi(self) -> float:
        return self.pnl / self.staked if self.staked else 0.0
