<div align="center">

# Polymarket BTC 5m Simulator

**Real-time strategy simulator for Polymarket's Bitcoin 5-minute Up/Down market**

[![status](https://img.shields.io/badge/status-complete-2ECC71?style=flat-square)](#)&nbsp;&nbsp;[![mode](https://img.shields.io/badge/mode-simulation%20only-6C3AE0?style=flat-square)](#)&nbsp;&nbsp;[![built with](https://img.shields.io/badge/built%20with-Python-3776AB?style=flat-square)](#)

</div>

---

## What it does

Streams the live "Bitcoin 5m" Up/Down market from Polymarket and, **in simulation only**, places a hypothetical **$1 bet on UP** whenever the market makes UP a near-certain favorite — specifically when the potential profit on the bet drops to **$0.10 or less**. It then settles each round against Polymarket's official outcome and tracks how the strategy would have performed over a session.

No wallet, no API keys, no real money — it only **reads** Polymarket's public endpoints.

Built for a client who wanted to backtest a "bet the favorite for a small, frequent edge" rule against live data before risking a cent.

```
compute current 5-min window slug (deterministic)
        ↓
Gamma API → active market + UP token id
        ↓
CLOB order book → UP best ask → potential profit = (1 − price) / price
        ↓
profit ≤ $0.10 ?  → simulate $1 UP bet (one per round)
        ↓
window closes → official resolution (Up/Down) → win / loss → CSV
```

---

## Features

- **Deterministic discovery** — computes the current 5-minute market directly from its slug, so it never gets stuck on a stale contract as rounds roll over every five minutes
- **Profit-based entry** — enters only when the potential profit on a $1 bet is ≤ $0.10 (configurable); that maps to UP priced ~$0.909 or higher
- **One trade per round** — locks after entering, so a round is never double-counted
- **Official resolution** — records Polymarket's settled outcome, not a self-computed guess
- **Non-blocking** — Polymarket publishes a result a few minutes after a window closes, so entered rounds are queued and resolved on later passes; the bot never blocks or skips a window waiting
- **Full logging** — timestamped price checks, entries, results and errors at INFO level
- **CSV reporting** — one row per simulated trade with running win/loss totals
- **Resilient** — empty order books, 404s and network blips are logged and skipped, not fatal; designed to run unattended for hours

---

## Stack

Python 3.10+ · requests · Polymarket Gamma & CLOB public APIs · CSV & logging (stdlib)

---

## Setup

```bash
pip install -r requirements.txt
python main.py          # Ctrl+C to stop
```

Requires Python 3.10+. Results are written to `results.csv`.

---

## Configuration

Every option has a sensible default and can be overridden with an environment variable — no code changes needed:

| Variable | Default | Meaning |
|----------|---------|---------|
| `BOT_PROFIT_THRESHOLD` | `0.10` | Enter when the potential profit on the $1 bet is ≤ this (USD) |
| `BOT_BET_SIZE` | `1.0` | Hypothetical stake per trade (USD) |
| `BOT_POLL_INTERVAL` | `2.0` | Seconds between price checks inside a window |
| `BOT_OUTPUT_PATH` | `results.csv` | Where the results CSV is written |
| `BOT_LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, …) |
| `BOT_HTTP_TIMEOUT` | `15` | Seconds per HTTP request |

```bash
BOT_PROFIT_THRESHOLD=0.05 BOT_LOG_LEVEL=DEBUG python main.py
```

---

## Output

`results.csv` holds one row per simulated trade:

| Column | Description |
|--------|-------------|
| `timestamp_utc` | When the result was recorded |
| `round_slug` | Which 5-minute market |
| `entry_price` | UP best ask at simulated entry |
| `potential_profit` | Profit on the $1 bet if UP wins (what triggered the entry) |
| `bet_size` | Hypothetical stake (USD) |
| `outcome` | Official resolution (`Up` / `Down`) |
| `result` | `win` / `loss` for the UP bet |
| `wins_total` / `losses_total` | Running session totals |

A sample run is included as [`sample_results.csv`](sample_results.csv).

---

## How resolution works

A 5-minute market resolves off the BTC price at the window's open vs. close, but Polymarket only flips the market to *officially settled* (`closed`, with a final `Up`/`Down`) a few minutes **after** the window ends. Rather than block and miss the next round, the bot keeps entered rounds in a small pending list and records each one as soon as its official result appears — usually within a window or two. A side effect: a round entered right before the process is paused still resolves correctly once it resumes.

---

## Layout

| File | Role |
|------|------|
| `main.py` | Entry point and main loop |
| `polymarket.py` | Read-only Polymarket client (market discovery, order book, resolution) |
| `simulator.py` | Entry trigger, per-round lock, session win/loss totals |
| `reporter.py` | Logging setup and CSV persistence |
| `config.py` | Defaults and environment-variable overrides |
