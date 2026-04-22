"""
Dual-channel logging: structured JSON to file + rich formatted output to console.
JSON logs make it trivially easy to ingest into any observability stack later.
"""

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path


LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)


class JSONFormatter(logging.Formatter):
    """Emit log records as newline-delimited JSON (NDJSON) for easy parsing."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        # Attach any extra fields passed via logging.info(..., extra={...})
        for key, val in record.__dict__.items():
            if key.startswith("ctx_"):
                payload[key[4:]] = val
        return json.dumps(payload, default=str)


class RichConsoleFormatter(logging.Formatter):
    """Human-friendly coloured output for the terminal."""

    LEVEL_STYLES = {
        "DEBUG":    "\033[90m",   # grey
        "INFO":     "\033[36m",   # cyan
        "WARNING":  "\033[33m",   # yellow
        "ERROR":    "\033[31m",   # red
        "CRITICAL": "\033[1;31m", # bold red
    }
    RESET = "\033[0m"
    DIM   = "\033[2m"

    def format(self, record: logging.LogRecord) -> str:
        colour = self.LEVEL_STYLES.get(record.levelname, "")
        ts = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
        return (
            f"{self.DIM}{ts}{self.RESET} "
            f"{colour}[{record.levelname:<8}]{self.RESET} "
            f"{record.getMessage()}"
        )


def setup_logger(log_level: str = "INFO") -> logging.Logger:
    """
    Configure root logger with:
      - JSON handler  → logs/trading_bot_<date>.log
      - Console handler → stderr (rich formatting)
    Returns the root logger so callers can get child loggers normally.
    """
    root = logging.getLogger()
    root.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Avoid duplicate handlers on repeated calls (e.g., in tests)
    if root.handlers:
        return root

    # ── JSON file handler ─────────────────────────────────────────────────────
    date_str = datetime.now().strftime("%Y%m%d")
    file_handler = logging.FileHandler(LOG_DIR / f"trading_bot_{date_str}.log", encoding="utf-8")
    file_handler.setFormatter(JSONFormatter())
    file_handler.setLevel(logging.DEBUG)

    # ── Console handler ───────────────────────────────────────────────────────
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setFormatter(RichConsoleFormatter())
    console_handler.setLevel(logging.INFO)

    root.addHandler(file_handler)
    root.addHandler(console_handler)
    return root
