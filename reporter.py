"""Logging setup, CSV persistence, and the end-of-session summary."""

import csv
import logging
import os
import time

from simulator import SessionStats

log = logging.getLogger(__name__)

CSV_FIELDS = [
    "timestamp_utc",     # when the result was recorded
    "round_slug",        # which 5-minute market
    "strategy",          # strategy that placed the bet
    "side",              # "up" or "down"
    "entry_price",       # price paid per share at entry
    "stake",             # hypothetical stake (USD)
    "win_profit",        # profit if the bet wins
    "outcome",           # official resolution ("Up" / "Down")
    "result",            # "win" or "loss"
    "trade_pnl",         # profit/loss of this trade (USD)
    "cumulative_pnl",    # running session P&L after this trade
]


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def append_result(output_path, round_state, strategy_name, outcome, won,
                  trade_pnl, cumulative_pnl):
    """Append one settled trade to the CSV (writes the header once)."""
    new_file = not os.path.exists(output_path)
    with open(output_path, "a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow({
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "round_slug": round_state.slug,
            "strategy": strategy_name,
            "side": round_state.side,
            "entry_price": f"{round_state.entry_price:.3f}",
            "stake": f"{round_state.size:.2f}",
            "win_profit": f"{round_state.win_profit:.3f}",
            "outcome": outcome,
            "result": "win" if won else "loss",
            "trade_pnl": f"{trade_pnl:+.3f}",
            "cumulative_pnl": f"{cumulative_pnl:+.3f}",
        })


def print_summary(stats: SessionStats, strategy_desc: str,
                  pending_unresolved: int = 0) -> None:
    """Log a compact end-of-session performance summary."""
    log.info("======== session summary ========")
    log.info("strategy:   %s", strategy_desc)
    log.info("trades:     %d  (%d win / %d loss)", stats.total,
             stats.wins, stats.losses)
    log.info("win rate:   %.1f%%", stats.win_rate * 100)
    log.info("staked:     $%.2f", stats.staked)
    log.info("net P&L:    $%+.2f", stats.pnl)
    log.info("ROI:        %+.1f%%", stats.roi * 100)
    if pending_unresolved:
        log.info("pending:    %d trade(s) not yet resolved", pending_unresolved)
    log.info("=================================")
