"""Retry utilities with exponential backoff for API calls."""

import time
import logging
from typing import TypeVar, Callable, Any, Optional
from functools import wraps
import threading

logger = logging.getLogger(__name__)

T = TypeVar('T')


class RateLimiter:
    """Simple rate limiter using token bucket algorithm."""

    def __init__(self, calls_per_minute: int = 15):
        """
        Initialize rate limiter.

        Args:
            calls_per_minute: Maximum API calls allowed per minute
        """
        self.calls_per_minute = calls_per_minute
        self.min_interval = 60.0 / calls_per_minute  # Seconds between calls
        self.last_call_time = 0.0
        self.lock = threading.Lock()

    def wait_if_needed(self):
        """Wait if necessary to respect rate limits."""
        with self.lock:
            current_time = time.time()
            time_since_last_call = current_time - self.last_call_time

            if time_since_last_call < self.min_interval:
                sleep_time = self.min_interval - time_since_last_call
                logger.debug(f"Rate limiting: waiting {sleep_time:.2f}s")
                time.sleep(sleep_time)

            self.last_call_time = time.time()


# Global rate limiter for OpenAI API (initialized lazily)
_openai_rate_limiter: Optional[RateLimiter] = None


def get_openai_rate_limiter() -> RateLimiter:
    """Get the global OpenAI rate limiter (creates it if needed)."""
    global _openai_rate_limiter
    if _openai_rate_limiter is None:
        # Import here to avoid circular dependency
        try:
            from src.config import OPENAI_RATE_LIMIT
            rate_limit = OPENAI_RATE_LIMIT
        except Exception:
            rate_limit = 60  # Default fallback (tier 1)
        _openai_rate_limiter = RateLimiter(calls_per_minute=rate_limit)
        logger.info(f"Initialized OpenAI rate limiter: {rate_limit} calls/minute")
    return _openai_rate_limiter


def retry_with_backoff(
    max_retries: int = 3,
    initial_delay: float = 1.0,
    backoff_factor: float = 2.0,
    exceptions: tuple = (Exception,)
):
    """
    Decorator to retry a function with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds
        backoff_factor: Multiplier for delay after each retry
        exceptions: Tuple of exceptions to catch and retry

    Example:
        @retry_with_backoff(max_retries=3, initial_delay=1.0)
        def call_api():
            return client.models.generate_content(...)
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            delay = initial_delay
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    error_msg = str(e)

                    # Check if it's a retryable error
                    is_retryable = (
                        "429" in error_msg or  # Rate limit
                        "rate_limit_exceeded" in error_msg.lower() or
                        "500" in error_msg or  # Server errors
                        "501" in error_msg or
                        "502" in error_msg or
                        "503" in error_msg or
                        "504" in error_msg or
                        "overloaded" in error_msg.lower() or
                        "unavailable" in error_msg.lower()
                    )

                    if not is_retryable or attempt == max_retries:
                        logger.error(f"Non-retryable error or max retries reached: {error_msg}")
                        raise

                    logger.warning(
                        f"Attempt {attempt + 1}/{max_retries + 1} failed with error: {error_msg}. "
                        f"Retrying in {delay:.1f}s..."
                    )
                    time.sleep(delay)
                    delay *= backoff_factor

            # Should not reach here, but just in case
            if last_exception is not None:
                raise last_exception
            raise RuntimeError("Unexpected retry loop exit")

        return wrapper
    return decorator


def retry_openai_call(func: Callable[..., T]) -> Callable[..., T]:
    """
    Convenience decorator specifically for OpenAI API calls.
    Pre-configured with retry strategy for rate limits and server errors.

    Features:
    - Rate limiting (60 calls/minute for tier 1)
    - Exponential backoff
    - Handles 429 rate_limit_exceeded, 500-599 server errors

    Usage:
        @retry_openai_call
        def my_openai_function():
            return client.chat.completions.create(...)
    """
    base_retry = retry_with_backoff(
        max_retries=5,  # Fewer retries than Gemini (less overload issues)
        initial_delay=2.0,  # Start with 2s wait
        backoff_factor=2.0,  # Standard exponential backoff: 2s, 4s, 8s, 16s, 32s
        exceptions=(Exception,)
    )

    @wraps(func)
    def wrapper(*args, **kwargs) -> T:
        # Apply rate limiting before calling
        rate_limiter = get_openai_rate_limiter()
        rate_limiter.wait_if_needed()
        # Then apply retry logic
        return base_retry(func)(*args, **kwargs)

    return wrapper
