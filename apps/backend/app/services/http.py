"""Shared synchronous HTTP transport for upstream API calls."""

import random
import time
from typing import Any

import httpx

from app.config import (
    HTTP_MAX_CONNECTIONS,
    HTTP_MAX_RETRY_DELAY_SECONDS,
    HTTP_RATE_LIMIT_BACKOFF_SECONDS,
    HTTP_RETRY_ATTEMPTS,
    HTTP_RETRY_BACKOFF_SECONDS,
)

_client: httpx.Client | None = None


class UpstreamServiceError(RuntimeError):
    """An upstream dependency did not return a usable response."""


class UpstreamResponseError(UpstreamServiceError):
    """An upstream dependency responded with a client error status."""

    def __init__(self, message: str, status_code: int):
        super().__init__(message)
        self.status_code = status_code


def _get_client() -> httpx.Client:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.Client(
            limits=httpx.Limits(
                max_connections=HTTP_MAX_CONNECTIONS,
                max_keepalive_connections=10,
            ),
        )
    return _client


def _retry_delay(response: httpx.Response | None, attempt: int) -> float:
    """Pick a pause long enough for the provider's rate-limit window."""
    if response is not None and response.status_code == 429:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(float(retry_after), HTTP_MAX_RETRY_DELAY_SECONDS)
            except ValueError:
                pass
        return min(
            HTTP_RATE_LIMIT_BACKOFF_SECONDS * (attempt + 1),
            HTTP_MAX_RETRY_DELAY_SECONDS,
        )
    delay = HTTP_RETRY_BACKOFF_SECONDS * (2**attempt)
    return delay + random.uniform(0, delay / 4)


def request_with_retries(
    method: str,
    url: str,
    *,
    timeout: float,
    attempts: int = HTTP_RETRY_ATTEMPTS,
    **kwargs: Any,
) -> httpx.Response:
    """Send a request with bounded exponential backoff and jitter.

    A 429 is retried with a much longer pause (or the provider's Retry-After)
    because free-tier quotas are counted over minute/hour/day windows.
    """
    last_error: httpx.HTTPError | None = None
    for attempt in range(attempts):
        response: httpx.Response | None = None
        try:
            response = _get_client().request(method, url, timeout=timeout, **kwargs)
            response.raise_for_status()
            return response
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            # Retrying a deterministic 4xx (other than timeouts/rate limits)
            # cannot help and only delays the response.
            if 400 <= status < 500 and status not in (408, 429):
                raise UpstreamResponseError(
                    f"Upstream request failed with status {status}: {method} {url}", status
                ) from exc
            last_error = exc
        except httpx.HTTPError as exc:
            last_error = exc

        if attempt + 1 < attempts:
            time.sleep(_retry_delay(response, attempt))

    raise UpstreamServiceError(f"Upstream request failed: {method} {url}") from last_error


def close_http_client() -> None:
    if _client is not None:
        _client.close()
