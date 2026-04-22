# Binance Futures Testnet · Trading Bot

A clean, production-grade Python CLI for placing orders on [Binance Futures Testnet (USDT-M)](https://testnet.binancefuture.com).

---

## Architecture

```
trading_bot/
├── bot/
│   ├── client.py          # HTTP layer — all Binance REST calls live here
│   ├── orders.py          # Order logic — validates, dispatches, returns OrderResult
│   ├── validators.py      # Pure input validation (no side effects)
│   ├── display.py         # All console output (ANSI colours, sections)
│   ├── exceptions.py      # Domain exception hierarchy
│   └── logging_config.py  # Dual-channel logger (JSON file + coloured console)
├── cli.py                 # Argument parsing & sub-command dispatch
├── logs/                  # Auto-created; one NDJSON file per day
├── requirements.txt
└── README.md
```

**Key design decisions**

| Decision | Reason |
|---|---|
| Pure `requests` (no SDK) | Full visibility into HTTP; easier to debug and extend |
| No credentials in source | `os.environ` only — safe to commit code to public repos |
| `Decimal` for quantities/prices | Avoids float rounding issues common in finance |
| JSON log format | Machine-readable; ready for any log aggregation stack |
| Domain exception hierarchy | Every error type is catchable independently |
| Sub-command CLI (`place`, `ping`, `account`) | Extensible without breaking existing commands |

---

## Setup

### 1 · Get testnet credentials

1. Go to [https://testnet.binancefuture.com](https://testnet.binancefuture.com) and log in with GitHub.
2. Navigate to **API Management → Create API Key**.
3. Copy the **API Key** and **Secret**.

### 2 · Clone & install

```bash
git clone https://github.com/<your-handle>/trading-bot.git
cd trading-bot
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3 · Set environment variables

**Linux / macOS**
```bash
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_api_secret_here"
```

**Windows (PowerShell)**
```powershell
$env:BINANCE_API_KEY="your_api_key_here"
$env:BINANCE_API_SECRET="your_api_secret_here"
```

> **Tip:** Add these to a `.env` file and `source` it, or use [direnv](https://direnv.net/).
> Never commit credentials to version control.

---

## Usage

### Check connectivity

```bash
python cli.py ping
```

### View balances

```bash
python cli.py account
```

### Place a Market order

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

**Output**

```
╔══════════════════════════════════════════════════╗
║       Binance Futures Testnet · Trading Bot      ║
╚══════════════════════════════════════════════════╝

────────────────────────────────────────────────────
  Order Request Summary
────────────────────────────────────────────────────
  Symbol      : BTCUSDT
  Side        : BUY
  Type        : MARKET
  Quantity    : 0.001

────────────────────────────────────────────────────
  Order Response
────────────────────────────────────────────────────
  Order ID   : 3271849201
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Status     : FILLED
  Quantity   : 0.001
  Executed   : 0.001
  Avg Price  : 65412.30000

  ✓ Order placed successfully
```

### Place a Limit order

```bash
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000
```

### Place a Stop-Market order (Bonus)

```bash
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 58000
```

### Verbose debug output

```bash
python cli.py --log-level DEBUG place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

---

## Logging

Logs are written to `logs/trading_bot_<YYYYMMDD>.log` as **newline-delimited JSON (NDJSON)**.

Each line is a complete JSON object:

```json
{"ts": "2024-07-15T08:23:11+00:00", "level": "INFO", "logger": "bot.orders", "msg": "Placing MARKET order", "symbol": "BTCUSDT", "side": "BUY", "quantity": "0.001"}
{"ts": "2024-07-15T08:23:12+00:00", "level": "INFO", "logger": "bot.orders", "msg": "Order accepted — id=3271849201 status=FILLED executedQty=0.001 avgPrice=65412.30000"}
```

The JSON format means log files can be queried directly:

```bash
# Count orders placed today
grep '"Placing' logs/trading_bot_$(date +%Y%m%d).log | wc -l

# Show all errors
python -c "
import json, sys
for line in open('logs/trading_bot_$(date +%Y%m%d).log'):
    r = json.loads(line)
    if r['level'] == 'ERROR':
        print(r['ts'], r['msg'])
"
```

---

## Error handling

| Error class | Triggered by | Exit code |
|---|---|---|
| `ValidationError` | Bad CLI input (invalid symbol, missing price, etc.) | 1 |
| `ConfigError` | Missing `BINANCE_API_KEY` / `BINANCE_API_SECRET` | 1 |
| `APIError` | Non-200 response from Binance | 1 |
| `NetworkError` | Connection failure / timeout | 1 |

All errors are logged with full context before printing a user-friendly message.

---

## Running tests

```bash
pip install pytest
pytest tests/ -v
```

---

## Assumptions

- USDT-M Futures only (base URL: `https://testnet.binancefuture.com`).
- Testnet is public and free — no real funds involved.
- Minimum quantity and price precision depend on the symbol's exchange info filters; the bot submits what the user provides and surfaces any precision errors from the API directly.
- Credentials are provided via environment variables (not a config file) to follow the [12-Factor App](https://12factor.net/config) methodology.

---

## What makes this different

- **No third-party Binance SDK** — the HTTP layer is hand-rolled with `requests`, giving complete control over retries, timeouts, and request logging.
- **NDJSON log files** — trivial to parse with `jq`, `grep`, or any log management platform.
- **`Decimal` arithmetic** — financial calculations never use floats.
- **Domain exceptions** — callers can catch `APIError`, `NetworkError`, or `ValidationError` independently, making the library reusable outside the CLI.
- **Sub-command architecture** — `ping` and `account` are first-class commands, not afterthoughts.
