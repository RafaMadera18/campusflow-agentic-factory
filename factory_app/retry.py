"""Retry with exponential backoff for LLM calls.

The Gemini free tier answers ``429 RESOURCE_EXHAUSTED`` when a quota is used up and
``503 UNAVAILABLE`` when the model is busy. Both usually go away after a short wait,
so the factory waits and tries again instead of failing the whole run.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from typing import TypeVar

import httpx

T = TypeVar("T")

# HTTP status codes worth retrying. Anything else (400, 401, 403, 404...) is our mistake
# and retrying would only waste quota.
RETRYABLE_STATUS_CODES = {429, 500, 503}
# The connection itself failed (the server hung up, a timeout, a reset). There is no HTTP status to
# read, but waiting and trying again is just as right as for a 503. A run was killed by one of these
# ("Server disconnected without sending a response") because only status codes were retried.
TRANSPORT_ERRORS = (
    httpx.RemoteProtocolError,
    httpx.ConnectError,
    httpx.ReadError,
    httpx.WriteError,
    httpx.ConnectTimeout,
    httpx.ReadTimeout,
    httpx.WriteTimeout,
    httpx.PoolTimeout,
    ConnectionError,
    TimeoutError,
)
MAX_DELAY = 120.0  # never wait longer than this for one retry, whatever the server suggests
HINT_MARGIN = 1.0  # seconds added to a delay the server asked for, so we do not land early
_DURATION = re.compile(r"^\s*([\d.]+)\s*(ms|s)\s*$")
_MESSAGE_HINT = re.compile(r"retry in ([\d.]+)\s*(ms|s)\b", re.IGNORECASE)

logger = logging.getLogger(__name__)


def is_retryable(error: BaseException) -> bool:
    """A busy or rate-limited model (by status code) or a failed connection, also when wrapped."""
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if getattr(current, "code", None) in RETRYABLE_STATUS_CODES:
            return True
        if isinstance(current, TRANSPORT_ERRORS):
            return True
        current = current.__cause__ or current.__context__
    return False


def suggested_delay(error: BaseException) -> float | None:
    """How long the server asked us to wait, in seconds, if the error says so.

    A Gemini 429 carries the answer twice: a ``RetryInfo`` entry (``retryDelay: "24s"``) in the
    response JSON that google-genai keeps in ``error.details``, and a sentence in the message
    ("Please retry in 24.1s"). Wrapped errors are followed through ``__cause__``.
    """
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        delay = _hint_in(current)
        if delay is not None:
            return delay
        current = current.__cause__ or current.__context__
    return None


def _hint_in(error: BaseException) -> float | None:
    details = getattr(error, "details", None)
    body = details.get("error", details) if isinstance(details, dict) else {}
    for item in body.get("details", []) if isinstance(body, dict) else []:
        if isinstance(item, dict) and str(item.get("@type", "")).endswith("RetryInfo"):
            seconds = _seconds(item.get("retryDelay"))
            if seconds is not None:
                return seconds
    message = body.get("message", "") if isinstance(body, dict) else ""
    found = _MESSAGE_HINT.search(f"{message} {error}")
    return _seconds("".join(found.groups())) if found else None


def _seconds(duration) -> float | None:
    match = _DURATION.match(str(duration)) if duration else None
    if not match:
        return None
    value = float(match.group(1))
    return value / 1000 if match.group(2) == "ms" else value


def call_with_retries(
    call: Callable[[], T],
    *,
    max_attempts: int = 5,
    base_delay: float = 2.0,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Run ``call()``; on a retryable error wait 2s, 4s, 8s... and try again.

    When the error says how long to wait (a 429 does), wait at least that long: backing off for
    2 seconds from a "retry in 24s" only burns another attempt. No single wait exceeds
    ``MAX_DELAY``. After ``max_attempts`` the last error is raised. ``sleep`` can be replaced
    in tests.
    """
    for attempt in range(1, max_attempts + 1):
        try:
            return call()
        except Exception as error:
            if not is_retryable(error) or attempt == max_attempts:
                raise
            delay = base_delay * 2 ** (attempt - 1)
            hint = suggested_delay(error)
            if hint is not None:
                delay = max(delay, hint + HINT_MARGIN)
            delay = min(delay, MAX_DELAY)
            logger.warning(
                "Model call failed (%s). Retrying in %ss (attempt %s of %s)",
                getattr(error, "code", type(error).__name__),
                delay,
                attempt,
                max_attempts,
            )
            sleep(delay)
    raise AssertionError("unreachable: the loop above always returns or raises")
