"""Static configuration for the Polymarket BTC 5m strategy simulator.

Runtime options (strategy, thresholds, output, ...) are passed on the command
line - see `python main.py --help`. This module only holds the fixed endpoints,
market constants, and the CLI defaults.

No secrets or API keys live here - the bot only reads public Polymarket
endpoints and never places real orders.
"""

# --- Polymarket public endpoints (read-only, no auth) ---
GAMMA_BASE = "https://gamma-api.polymarket.com"   # market discovery & metadata
CLOB_BASE = "https://clob.polymarket.com"         # order book / price reads

# --- 5-minute Bitcoin Up/Down market ---
# 5m markets use the slug "btc-updown-5m-<unix>" where <unix> is the window
# start, aligned to 5-minute boundaries (unix % 300 == 0). Window length = 300s.
MARKET_5M_SLUG_PREFIX = "btc-updown-5m-"
WINDOW_SECONDS = 300

# --- Networking ---
HTTP_TIMEOUT = 15          # seconds per HTTP request

# --- CLI defaults ---
DEFAULT_BET_SIZE = 1.0     # hypothetical stake per trade (USD)
DEFAULT_THRESHOLD = 0.10   # strategy threshold (profit or price, per strategy)
DEFAULT_POLL_INTERVAL = 2.0
DEFAULT_OUTPUT_PATH = "results.csv"
DEFAULT_LOG_LEVEL = "INFO"
