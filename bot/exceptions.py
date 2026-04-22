"""Custom exception hierarchy — keeps error handling explicit and testable."""


class TradingBotError(Exception):
    """Base for all application-level errors."""


class ValidationError(TradingBotError):
    """Raised when user-supplied input is invalid."""


class APIError(TradingBotError):
    """Raised when Binance returns a non-OK response."""

    def __init__(self, message: str, status_code: int | None = None, error_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code


class NetworkError(TradingBotError):
    """Raised on connectivity / timeout issues."""


class ConfigError(TradingBotError):
    """Raised when required environment variables are missing."""
