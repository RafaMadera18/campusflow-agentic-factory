"""Pace the model requests so the free tier's per-minute limit is never exceeded.

The free tier of Gemini allows about 15 requests per minute per model. An agent that reads and
writes files makes one request per tool call, so a single session can burst past that and get
a 429 half way through its work. Backing off after the fact (``retry.py``) works, but it wastes
attempts and the session's progress; keeping under the limit in the first place is cheaper.

Every agent gets ``pace_model_requests`` as its ``before_model_callback``: ADK awaits it before
each request to the model. The pacer is a sliding one-minute window shared by the whole process
(it is not tied to an event loop, so it survives the one-per-call loops of ``adk_runtime``).

``FACTORY_MAX_RPM`` sets the limit (default 12, safely under 15). ``0`` turns pacing off, for a
paid key. It never affects replays: those make no requests.
"""

from __future__ import annotations

import asyncio
import os
import time
from collections import deque
from collections.abc import Awaitable, Callable, Mapping

MAX_RPM_ENV = "FACTORY_MAX_RPM"
DEFAULT_MAX_PER_MINUTE = 12
WINDOW_SECONDS = 60.0
SAFETY_SECONDS = 0.05  # added to every wait so the oldest request has really left the window


class RequestPacer:
    """A sliding window: at most ``max_per_minute`` requests in any 60 seconds."""

    def __init__(
        self,
        max_per_minute: int = DEFAULT_MAX_PER_MINUTE,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.max_per_minute = max_per_minute
        self._clock = clock
        self._sleep = sleep
        self._started: deque[float] = deque()

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] | None = None) -> RequestPacer:
        environ = os.environ if environ is None else environ
        raw = environ.get(MAX_RPM_ENV, "").strip()
        if not raw:
            return cls(DEFAULT_MAX_PER_MINUTE)
        if not raw.isdigit():
            raise ValueError(
                f"{MAX_RPM_ENV}={raw!r} is not a number of requests per minute; "
                "use a whole number, or 0 to turn pacing off"
            )
        return cls(int(raw))

    async def wait(self) -> None:
        """Return when one more request may start, sleeping first if the minute is full."""
        if self.max_per_minute <= 0:
            return
        while True:
            now = self._clock()
            while self._started and now - self._started[0] >= WINDOW_SECONDS:
                self._started.popleft()
            if len(self._started) < self.max_per_minute:
                self._started.append(now)
                return
            await self._sleep(WINDOW_SECONDS - (now - self._started[0]) + SAFETY_SECONDS)


DEFAULT_PACER = RequestPacer.from_environment()


async def pace_model_requests(callback_context, llm_request):
    """ADK ``before_model_callback``: wait for a free slot, then let the request go.

    Returning ``None`` tells ADK to proceed with the real request.
    """
    await DEFAULT_PACER.wait()
    return None
