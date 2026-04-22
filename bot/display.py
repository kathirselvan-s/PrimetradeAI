"""
Terminal display helpers.

All console output (except logs) goes through here so the style is
consistent and easy to change in one place.
"""

from __future__ import annotations

import sys

# ANSI colour codes
BOLD    = "\033[1m"
DIM     = "\033[2m"
GREEN   = "\033[32m"
RED     = "\033[31m"
YELLOW  = "\033[33m"
CYAN    = "\033[36m"
BLUE    = "\033[34m"
RESET   = "\033[0m"
LINE    = DIM + "─" * 52 + RESET


def _print(*args, **kwargs):
    print(*args, **kwargs, file=sys.stdout)


def header():
    _print(f"""
{CYAN}{BOLD}╔══════════════════════════════════════════════════╗
║       Binance Futures Testnet · Trading Bot      ║
╚══════════════════════════════════════════════════╝{RESET}
""")


def section(title: str):
    _print(f"\n{LINE}")
    _print(f"  {BOLD}{title}{RESET}")
    _print(LINE)


def order_request_summary(params: dict):
    section("Order Request Summary")
    _print(f"  Symbol      : {CYAN}{params['symbol']}{RESET}")
    _print(f"  Side        : {GREEN if params['side']=='BUY' else RED}{params['side']}{RESET}")
    _print(f"  Type        : {BOLD}{params['order_type']}{RESET}")
    _print(f"  Quantity    : {params['quantity']}")
    if params.get("price"):
        _print(f"  Price       : {params['price']}")
    if params.get("stop_price"):
        _print(f"  Stop Price  : {params['stop_price']}")


def order_response(result) -> None:
    section("Order Response")
    for line in result.summary_lines():
        _print(line)


def success(message: str = "Order placed successfully"):
    _print(f"\n  {GREEN}{BOLD}✓ {message}{RESET}\n")


def failure(message: str):
    _print(f"\n  {RED}{BOLD}✗ {message}{RESET}\n", file=sys.stderr)


def warn(message: str):
    _print(f"  {YELLOW}⚠  {message}{RESET}")


def info(message: str):
    _print(f"  {DIM}{message}{RESET}")
