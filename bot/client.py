"""
Binance Futures Testnet REST client.

Design decisions:
  - Pure requests (no third-party SDK) so the HTTP layer is fully transparent.
  - Exponential back-off retry for transient network errors.
  - Every outgoing request and incoming response is logged at DEBUG level
    (body is truncated for readability).
  - Credentials come from environment variables, never from source code.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import time
import urllib.parse
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from bot.exceptions import APIError, ConfigError, NetworkError

logger = logging.getLogger(__name__)

BASE_URL   = "https://testnet.binancefuture.com"
API_PREFIX = "/fapi/v1"

_REQUEST_TIMEOUT = 10   # seconds
_MAX_RETRIES      = 3
_BACKOFF_FACTOR   = 0.5


def _build_session() -> requests.Session:
    """Return a session with automatic retry on connection errors."""
    session = requests.Session()
    retry = Retry(
        total=_MAX_RETRIES,
        backoff_factor=_BACKOFF_FACTOR,
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=["GET", "POST", "DELETE"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    return session


def _load_credentials() -> tuple[str, str]:
    key    = os.environ.get("BINANCE_API_KEY", "").strip()
    secret = os.environ.get("BINANCE_API_SECRET", "").strip()
    if not key or not secret:
        raise ConfigError(
            "BINANCE_API_KEY and BINANCE_API_SECRET must be set as environment variables. "
            "See README.md → Setup for instructions."
        )
    return key, secret


def _sign(params: dict, secret: str) -> dict:
    """Append HMAC-SHA256 signature required by signed endpoints."""
    params["timestamp"] = int(time.time() * 1000)
    query_string = urllib.parse.urlencode(params)
    signature = hmac.new(
        secret.encode("utf-8"),
        query_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    params["signature"] = signature
    return params


class BinanceClient:
    """Thin wrapper around the Binance Futures REST API."""

    def __init__(self) -> None:
        self._key, self._secret = _load_credentials()
        self._session = _build_session()
        self._base    = BASE_URL

    # ── Low-level HTTP helpers ────────────────────────────────────────────────

    def _headers(self) -> dict:
        return {"X-MBX-APIKEY": self._key}

    def _request(
        self,
        method: str,
        endpoint: str,
        *,
        params: dict | None = None,
        signed: bool = False,
    ) -> Any:
        params = dict(params or {})
        if signed:
            params = _sign(params, self._secret)

        url = f"{self._base}{API_PREFIX}{endpoint}"
        logger.debug(
            "→ %s %s params=%s",
            method.upper(), endpoint,
            {k: v for k, v in params.items() if k != "signature"},
        )

        try:
            resp = self._session.request(
                method,
                url,
                params=params if method.upper() == "GET" else None,
                data=params  if method.upper() == "POST" else None,
                headers=self._headers(),
                timeout=_REQUEST_TIMEOUT,
            )
        except requests.exceptions.ConnectionError as exc:
            raise NetworkError(f"Connection failed: {exc}") from exc
        except requests.exceptions.Timeout as exc:
            raise NetworkError(f"Request timed out after {_REQUEST_TIMEOUT}s") from exc

        logger.debug("← %d %s", resp.status_code, resp.text[:400])

        data = resp.json()
        if not resp.ok:
            raise APIError(
                data.get("msg", resp.text),
                status_code=resp.status_code,
                error_code=data.get("code"),
            )
        return data

    # ── Public API surface ────────────────────────────────────────────────────

    def get_exchange_info(self) -> dict:
        """Fetch symbol metadata (tick size, lot size, etc.)."""
        return self._request("GET", "/exchangeInfo")

    def get_account(self) -> dict:
        """Return account balances."""
        return self._request("GET", "/account", signed=True)

    def new_order(self, **params) -> dict:
        """Place a new futures order."""
        return self._request("POST", "/order", params=params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> dict:
        """Query a single order by ID."""
        return self._request(
            "GET", "/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """Cancel an open order."""
        return self._request(
            "DELETE", "/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def ping(self) -> bool:
        """Return True if the testnet is reachable."""
        try:
            self._request("GET", "/ping")
            return True
        except (APIError, NetworkError):
            return False
