<div align="center">

# Polymarket BTC 5m Strategy Tester

**Backtest and forward-test any betting strategy on Polymarket's Bitcoin 5-minute Up/Down market — with real P&L, no real money**

[![status](https://img.shields.io/badge/status-active-2ECC71?style=flat-square)](#)&nbsp;&nbsp;[![mode](https://img.shields.io/badge/mode-simulation%20only-6C3AE0?style=flat-square)](#)&nbsp;&nbsp;[![built with](https://img.shields.io/badge/built%20with-Python-3776AB?style=flat-square)](#)

</div>

---

## What it does

Every five minutes Polymarket opens a "Bitcoin Up or Down" market. This tool streams that live market, runs a **pluggable strategy** that decides whether to place a hypothetical bet each tick, settles every round against Polymarket's **official outcome**, and reports the result as **real P&L and ROI** — so you can see whether a strategy actually makes money before risking a cent.

Run it two ways: **backtest** a strategy over the last N closed windows in seconds using Polymarket's price history, or **forward-test** it live as new rounds unfold. Either way it only **reads** Polymarket's public endpoints — no wallet, no API keys, no real orders.

> Started as a client build for a single "bet the favorite" rule, now generalised into a strategy sandbox.

```
compute current 5-min window slug (deterministic)
        ↓
Gamma API → active market + Up/Down token ids
        ↓
CLOB order books → up_ask, down_ask, seconds_left  ── every tick ──▶  strategy.decide()
        ↓                                                                    │
   window closes                                             bet (side, size) or skip
        ↓
official resolution (Up/Down) → win/loss → P&L, ROI → CSV + summary
```

---

## Quick start

```bash
pip install -r requirements.txt

# backtest "bet the favorite" over the last 50 closed windows (instant)
python main.py --strategy favorite --backtest 50

# forward-test it live for 5 rounds, then print a summary
python main.py --strategy favorite --rounds 5

# run live until Ctrl+C, betting the underdog when it's cheap
python main.py --strategy longshot --side down --threshold 0.08
```

Requires Python 3.10+. Run `python main.py --help` for every option.

A backtest makes the point in one glance — a strategy can win **94%** of its
bets and still lose money, because the rare loss is far larger than each win:

```
======== session summary ========
strategy:   favorite(side=up, profit<=$0.10, stake=$1.00)
trades:     17  (16 win / 1 loss)
win rate:   94.1%
staked:     $17.00
net P&L:    $-0.24
ROI:        -1.4%
=================================
```

---

## Strategies

Pick one with `--strategy`; tune it with the flags below.

| Strategy | Enters when… | Key flags |
|----------|--------------|-----------|
| `favorite` | the chosen side is a strong favorite — potential **profit** on the stake ≤ `--threshold` | `--side`, `--threshold` |
| `longshot` | the chosen side is a cheap underdog — **price** ≤ `--threshold` | `--side`, `--threshold` |
| `threshold` | the chosen side's **price** is `--op` (`le`/`ge`) `--value` | `--side`, `--op`, `--value` |

Every strategy places **one bet per round** at most. Adding your own is a small subclass of `Strategy` in [`strategies.py`](strategies.py) — the engine handles discovery, timing, resolution and P&L for you.

```python
class MyStrategy(Strategy):
    name = "mine"
    def decide(self, tick):          # tick: up_ask, down_ask, seconds_left
        if tick.up_ask and tick.up_ask <= 0.5:
            return Decision("up", 1.0)
        return None
```

---

## Backtesting vs. live

`--backtest N` replays the strategy over the last N closed windows using
Polymarket's price history and scores it in seconds — ideal for comparing
strategies. Without it, the tool runs **live**, watching new rounds in real time
(`--rounds N` to stop after N, or Ctrl+C).

One honest caveat: history is a per-minute **price** series, not the live order
book, so the backtest uses that price as the entry price and takes the opposite
side as `1 - price`. Live mode reads the real best ask. The two agree closely
but not to the cent — treat the backtest as a fast directional estimate and
confirm anything promising live.

---

## Options

| Flag | Default | Meaning |
|------|---------|---------|
| `--strategy` | `favorite` | `favorite` · `longshot` · `threshold` |
| `--side` | `up` | side to bet: `up` / `down` |
| `--threshold` | `0.10` | favorite: max win-profit to enter · longshot: max price to enter |
| `--op` / `--value` | `ge` / `0.90` | `threshold` strategy: price comparison and trigger |
| `--bet-size` | `1.0` | stake per trade (USD) |
| `--backtest` | `0` | backtest the last N closed windows instead of running live |
| `--rounds` | `0` | live: stop after N windows and summarise (`0` = run until Ctrl+C) |
| `--poll-interval` | `2.0` | seconds between price checks |
| `--output` | `results.csv` | results CSV path |
| `--log-level` | `INFO` | `DEBUG` / `INFO` / `WARNING` / … |

---

## Output

Each settled bet is one row in the results CSV:

| Column | Meaning |
|--------|---------|
| `timestamp_utc` · `round_slug` | when it was recorded · which market |
| `strategy` · `side` | strategy used · `up` / `down` |
| `entry_price` · `stake` · `win_profit` | price paid · stake · profit if it wins |
| `outcome` · `result` | official `Up`/`Down` · `win`/`loss` |
| `trade_pnl` · `cumulative_pnl` | this trade's P&L · running session P&L |

At the end of a run (finite `--rounds`, or Ctrl+C) it prints a summary — trades, win rate, staked, net P&L and ROI. A sample run is in [`sample_results.csv`](sample_results.csv).

---

## How resolution works

A 5-minute market resolves off the BTC price at the window's open vs. close, but Polymarket only flips it to *officially settled* a few minutes **after** the window ends. Rather than block and miss the next round, the simulator keeps entered rounds in a small pending list and settles each as soon as its official result appears. A side effect: a bet placed right before the process is paused still settles correctly once it resumes.

---

## Layout

| File | Role |
|------|------|
| `main.py` | CLI, live engine loop, round settlement |
| `backtest.py` | historical replay of a strategy over past windows |
| `polymarket.py` | read-only Polymarket client (discovery, order books, resolution, price history) |
| `strategies.py` | pluggable strategy interface + built-in strategies |
| `simulator.py` | market-tick / decision types, per-round state, P&L accounting |
| `reporter.py` | logging, CSV persistence, end-of-session summary |
| `config.py` | endpoints, market constants, CLI defaults |

---

Made by [ymka](https://iymka.com/). If you want a tool like this for an idea of your own, tell me in two lines.
