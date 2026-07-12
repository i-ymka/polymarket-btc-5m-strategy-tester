"""Historical backtest: replay a strategy over past 5-minute windows.

Instead of waiting for live rounds, this pulls each past window's price history
from Polymarket and runs the strategy against it, so a strategy can be scored
over dozens of rounds in seconds.

A note on fidelity: historical data is a per-minute PRICE series, not the live
order book. The backtest therefore uses that price as the entry price and takes
the opposite side as (1 - price). Results are close to, but not identical to,
the live simulator, which reads the real best ask.
"""

import logging
import time
from typing import Optional

import requests

import config
import reporter
from polymarket import get_price_history, get_settled_market
from simulator import MarketTick, RoundState, SessionStats

log = logging.getLogger(__name__)


def _past_window_starts(n: int, now: Optional[float] = None):
    """Start timestamps of the last `n` fully-closed 5m windows, oldest first."""
    if now is None:
        now = time.time()
    current = int(now // config.WINDOW_SECONDS * config.WINDOW_SECONDS)
    # The window that is currently open is `current`; the newest CLOSED one is
    # the previous boundary.
    starts = [current - (i + 1) * config.WINDOW_SECONDS for i in range(n)]
    return sorted(starts)


def _replay_window(session, strategy, start_ts) -> Optional[tuple]:
    """Replay one past window; return (RoundState, winner) if a bet was placed,
    else None (market unresolved, no history, or strategy never entered)."""
    slug = f"{config.MARKET_5M_SLUG_PREFIX}{start_ts}"
    settled = get_settled_market(session, slug, start_ts)
    if settled is None:
        return None

    points = get_price_history(session, settled.up_token_id,
                               settled.window_start, settled.window_end)
    round_state = RoundState(slug=slug)
    for ts, up_price in points:
        if not (0.0 < up_price < 1.0):
            continue
        tick = MarketTick(
            slug=slug,
            up_ask=up_price,
            down_ask=1.0 - up_price,
            seconds_left=max(0.0, settled.window_end - ts),
        )
        decision = strategy.decide(tick)
        if decision is not None:
            price = up_price if decision.side == "up" else 1.0 - up_price
            round_state.apply(decision, price)
            break

    if not round_state.entered:
        return None
    return round_state, settled.winner


def run(session: requests.Session, strategy, n_windows: int,
        stats: SessionStats, output_path: str) -> None:
    """Backtest `strategy` over the last `n_windows` closed windows, recording
    every simulated trade to `output_path` and updating `stats`."""
    starts = _past_window_starts(n_windows)
    log.info("Backtesting %d closed windows (%s onward) - strategy: %s",
             len(starts),
             time.strftime("%Y-%m-%d %H:%M", time.gmtime(starts[0])),
             strategy.describe())

    for start_ts in starts:
        result = _replay_window(session, strategy, start_ts)
        if result is None:
            continue
        round_state, winner = result
        won = winner.strip().lower() == round_state.side
        trade_pnl = stats.record(won, round_state.size, round_state.win_profit)
        log.info("%s: bet %s @ $%.3f, outcome=%s -> %s | trade $%+.3f | "
                 "net $%+.2f", round_state.slug, round_state.side,
                 round_state.entry_price, winner, "WIN" if won else "LOSS",
                 trade_pnl, stats.pnl)
        reporter.append_result(output_path, round_state, strategy.name, winner,
                               won, trade_pnl, stats.pnl)
