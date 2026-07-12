"""Polymarket BTC 5m strategy simulator - entry point.

Streams Polymarket's live "Bitcoin 5m" Up/Down market and forward-tests a
betting strategy against it, in simulation only. On every tick a pluggable
strategy decides whether to place one hypothetical bet; each round is then
settled against Polymarket's official outcome and scored as real P&L.

No wallet, no API keys, no real orders. See `python main.py --help`.

Resolution note: Polymarket marks a 5m market officially resolved a few minutes
AFTER its window closes, so entered rounds are queued and settled on later
passes - the loop never blocks or skips a window waiting for a result.
"""

import argparse
import logging
import time

import requests

import backtest
import config
import reporter
from polymarket import find_active_btc_5m_market, get_best_ask, get_resolution
from simulator import MarketTick, RoundState, SessionStats
from strategies import STRATEGIES

log = logging.getLogger("main")


def parse_args():
    p = argparse.ArgumentParser(
        description="Backtest or forward-test a betting strategy on "
                    "Polymarket's Bitcoin 5-minute Up/Down market "
                    "(simulation only).")
    p.add_argument("--strategy", choices=list(STRATEGIES), default="favorite",
                   help="which strategy to run (default: favorite)")
    p.add_argument("--side", choices=["up", "down"], default="up",
                   help="side to bet (default: up)")
    p.add_argument("--threshold", type=float, default=config.DEFAULT_THRESHOLD,
                   help="favorite: max win-profit to enter; "
                        "longshot: max price to enter (default: 0.10)")
    p.add_argument("--op", choices=["le", "ge"], default="ge",
                   help="threshold strategy: price comparison (default: ge)")
    p.add_argument("--value", type=float, default=0.90,
                   help="threshold strategy: trigger price (default: 0.90)")
    p.add_argument("--bet-size", type=float, default=config.DEFAULT_BET_SIZE,
                   dest="bet_size", help="stake per trade in USD (default: 1.0)")
    p.add_argument("--rounds", type=int, default=0,
                   help="live mode: stop after N windows and print the summary "
                        "(0 = run until Ctrl+C, the default)")
    p.add_argument("--backtest", type=int, default=0, metavar="N",
                   help="backtest the strategy over the last N closed windows "
                        "instead of running live, then print the summary")
    p.add_argument("--poll-interval", type=float, dest="poll_interval",
                   default=config.DEFAULT_POLL_INTERVAL,
                   help="seconds between price checks (default: 2.0)")
    p.add_argument("--output", default=config.DEFAULT_OUTPUT_PATH,
                   help="results CSV path (default: results.csv)")
    p.add_argument("--log-level", dest="log_level",
                   default=config.DEFAULT_LOG_LEVEL,
                   help="logging level (default: INFO)")
    return p.parse_args()


def build_strategy(args):
    cls = STRATEGIES[args.strategy]
    if args.strategy == "threshold":
        return cls(side=args.side, op=args.op, value=args.value,
                   bet_size=args.bet_size)
    return cls(side=args.side, threshold=args.threshold, bet_size=args.bet_size)


def try_resolve_pending(session, pending, stats, strategy_name, output_path):
    """Non-blocking pass: settle & record any pending rounds now resolved."""
    still_pending = []
    for rnd in pending:
        outcome = get_resolution(session, rnd.slug)
        if outcome is None:
            still_pending.append(rnd)
            continue
        won = outcome.strip().lower() == rnd.side
        trade_pnl = stats.record(won, rnd.size, rnd.win_profit)
        log.info("RESULT %s: bet %s @ $%.3f, outcome=%s -> %s | "
                 "trade $%+.3f | net $%+.2f (ROI %+.1f%%)",
                 rnd.slug, rnd.side, rnd.entry_price, outcome,
                 "WIN" if won else "LOSS", trade_pnl, stats.pnl, stats.roi * 100)
        reporter.append_result(output_path, rnd, strategy_name, outcome, won,
                               trade_pnl, stats.pnl)
    pending[:] = still_pending


def monitor_window(session, market, strategy, round_state, poll_interval):
    """Poll both sides' best ask until the window closes; place at most one bet
    the first time the strategy decides to."""
    while time.time() < market.window_end:
        up_ask = get_best_ask(session, market.up_token_id)
        down_ask = get_best_ask(session, market.down_token_id)
        tick = MarketTick(market.slug, up_ask, down_ask,
                          max(0.0, market.window_end - time.time()))

        decision = strategy.decide(tick)
        if decision is not None:
            price = up_ask if decision.side == "up" else down_ask
            round_state.apply(decision, price)
            log.info("ENTRY %s: $%.2f on %s at $%.3f (win profit $%.3f)",
                     market.slug, decision.size, decision.side, price,
                     round_state.win_profit)
            return  # one bet per round

        remaining = market.window_end - time.time()
        if remaining <= 0:
            break
        time.sleep(min(poll_interval, remaining))


def drain_pending(session, pending, stats, strategy_name, output_path,
                  cap_seconds=600):
    """After a finite run, keep settling pending rounds until they clear or the
    cap is reached (resolution lags a few minutes behind each window)."""
    deadline = time.time() + cap_seconds
    while pending and time.time() < deadline:
        try_resolve_pending(session, pending, stats, strategy_name, output_path)
        if pending:
            time.sleep(5)


def run_live(args):
    session = requests.Session()
    strategy = build_strategy(args)
    stats = SessionStats()
    pending = []
    last_slug = None
    processed = 0

    log.info("BTC 5m simulator started (sim-only) - strategy: %s",
             strategy.describe())

    try:
        while args.rounds == 0 or processed < args.rounds:
            try_resolve_pending(session, pending, stats, strategy.name,
                                args.output)

            market = find_active_btc_5m_market(session)
            if market is None or market.slug == last_slug:
                time.sleep(args.poll_interval)
                continue

            log.info("Tracking %s (ends %s UTC)", market.slug,
                     time.strftime("%H:%M:%S", time.gmtime(market.window_end)))
            round_state = RoundState(slug=market.slug)
            monitor_window(session, market, strategy, round_state,
                           args.poll_interval)
            last_slug = market.slug
            processed += 1

            if round_state.entered:
                pending.append(round_state)
                log.info("Round %s: bet placed, awaiting resolution.",
                         market.slug)
            else:
                log.info("Round %s: no bet this round.", market.slug)

        drain_pending(session, pending, stats, strategy.name, args.output)
    except KeyboardInterrupt:
        log.info("Stopped by user.")

    reporter.print_summary(stats, strategy.describe(), len(pending))


def run_backtest(args):
    session = requests.Session()
    strategy = build_strategy(args)
    stats = SessionStats()
    backtest.run(session, strategy, args.backtest, stats, args.output)
    reporter.print_summary(stats, strategy.describe())


def main():
    args = parse_args()
    reporter.setup_logging(args.log_level)
    if args.backtest > 0:
        run_backtest(args)
    else:
        run_live(args)


if __name__ == "__main__":
    main()
