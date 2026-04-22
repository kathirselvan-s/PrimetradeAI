#!/usr/bin/env python3
"""
cli.py — Trading Bot CLI entry point.

Usage examples:
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
  python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 30000
  python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 28000
  python cli.py ping
  python cli.py account
"""

from __future__ import annotations

import argparse
import logging
import sys

from bot import display
from bot.client import BinanceClient
from bot.exceptions import APIError, ConfigError, NetworkError, TradingBotError, ValidationError
from bot.logging_config import setup_logger
from bot.orders import OrderService
from bot.validators import validate_order_params

logger = logging.getLogger(__name__)


# ── Sub-command handlers ──────────────────────────────────────────────────────

def cmd_place(args: argparse.Namespace) -> int:
    """Handle the 'place' sub-command."""
    try:
        params = validate_order_params(
            symbol     = args.symbol,
            side       = args.side,
            order_type = args.type,
            quantity   = args.quantity,
            price      = args.price,
            stop_price = args.stop_price,
        )
    except ValidationError as exc:
        display.failure(f"Validation error: {exc}")
        return 1

    display.order_request_summary(params)

    try:
        service = OrderService()
        result  = service.place(params)
    except ConfigError as exc:
        display.failure(str(exc))
        return 1
    except ValidationError as exc:
        display.failure(f"Validation error: {exc}")
        return 1
    except NetworkError as exc:
        logger.exception("Network failure")
        display.failure(f"Network error: {exc}")
        return 1
    except APIError as exc:
        logger.exception("Binance API error")
        display.failure(f"API error [{exc.error_code}]: {exc}")
        return 1

    display.order_response(result)
    display.success()
    return 0


def cmd_ping(_args: argparse.Namespace) -> int:
    """Check connectivity to the testnet."""
    try:
        client = BinanceClient()
    except ConfigError as exc:
        display.failure(str(exc))
        return 1

    display.section("Connectivity Check")
    if client.ping():
        display.success("Testnet is reachable ✓")
        return 0
    else:
        display.failure("Testnet is NOT reachable")
        return 1


def cmd_account(_args: argparse.Namespace) -> int:
    """Print account balances (non-zero assets only)."""
    try:
        client  = BinanceClient()
        account = client.get_account()
    except ConfigError as exc:
        display.failure(str(exc))
        return 1
    except (APIError, NetworkError) as exc:
        display.failure(str(exc))
        return 1

    display.section("Account Balances")
    assets = [a for a in account.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
    if not assets:
        display.info("No non-zero balances found.")
    for asset in assets:
        print(f"  {asset['asset']:<8}  wallet={asset['walletBalance']:>16}  "
              f"unrealisedPnl={asset.get('unrealizedProfit','0'):>16}")
    print()
    return 0


# ── Argument parser ───────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet trading bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Market buy:
    python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

  Limit sell:
    python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000

  Stop-market (bonus):
    python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 58000

  Check connectivity:
    python cli.py ping

  View balances:
    python cli.py account
        """,
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Console log verbosity (default: INFO)",
    )

    subs = parser.add_subparsers(dest="command", metavar="COMMAND")
    subs.required = True

    # ── place ──────────────────────────────────────────────────────────────────
    place = subs.add_parser("place", help="Place a new futures order")
    place.add_argument("--symbol",     required=True,  metavar="SYMBOL",
                       help="Trading pair, e.g. BTCUSDT")
    place.add_argument("--side",       required=True,  metavar="SIDE",
                       choices=["BUY", "SELL"],
                       help="BUY or SELL")
    place.add_argument("--type",       required=True,  metavar="TYPE",
                       choices=["MARKET", "LIMIT", "STOP_MARKET"],
                       help="Order type")
    place.add_argument("--quantity",   required=True,  metavar="QTY",
                       help="Order quantity")
    place.add_argument("--price",      required=False, metavar="PRICE",
                       help="Limit price (required for LIMIT orders)")
    place.add_argument("--stop-price", required=False, dest="stop_price", metavar="STOP_PRICE",
                       help="Stop price (required for STOP_MARKET orders)")
    place.set_defaults(func=cmd_place)

    # ── ping ───────────────────────────────────────────────────────────────────
    ping = subs.add_parser("ping", help="Check testnet connectivity")
    ping.set_defaults(func=cmd_ping)

    # ── account ────────────────────────────────────────────────────────────────
    acct = subs.add_parser("account", help="Show account balances")
    acct.set_defaults(func=cmd_account)

    return parser


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args   = parser.parse_args()

    setup_logger(args.log_level)
    display.header()

    logger.debug("Command: %s  args: %s", args.command, vars(args))

    try:
        exit_code = args.func(args)
    except TradingBotError as exc:
        # Catch-all for any unhandled domain error
        display.failure(str(exc))
        exit_code = 1
    except KeyboardInterrupt:
        print("\n  Interrupted.\n")
        exit_code = 130

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
