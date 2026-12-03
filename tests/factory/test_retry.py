"""Tests for the retry/backoff wrapper used around LLM calls (rate limits, busy models)."""

import httpx
import pytest

from factory_app.retry import call_with_retries


class FakeApiError(Exception):
    """Looks like google.genai errors: they expose the HTTP status in `.code`."""

    def __init__(self, code):
        super().__init__(f"{code} error")
        self.code = code


def flaky(failures, error):
    """Return a function that raises `error` `failures` times, then returns 'ok'."""
    state = {"calls": 0}

    def call():
        state["calls"] += 1
        if state["calls"] <= failures:
            raise error
        return "ok"

    call.state = state
    return call


def test_success_on_first_try_does_not_sleep():
    sleeps = []

    assert call_with_retries(lambda: "ok", sleep=sleeps.append) == "ok"
    assert sleeps == []


@pytest.mark.parametrize("code", [429, 500, 503])
def test_busy_or_rate_limited_calls_are_retried(code):
    call = flaky(2, FakeApiError(code))

    assert call_with_retries(call, sleep=lambda _seconds: None) == "ok"
    assert call.state["calls"] == 3


def test_waiting_time_grows_exponentially():
    sleeps = []
    call = flaky(3, FakeApiError(503))

    call_with_retries(call, base_delay=2, sleep=sleeps.append)

    assert sleeps == [2, 4, 8]


def test_it_gives_up_after_max_attempts_and_raises_the_last_error():
    call = flaky(10, FakeApiError(429))

    with pytest.raises(FakeApiError):
        call_with_retries(call, max_attempts=3, sleep=lambda _seconds: None)

    assert call.state["calls"] == 3


@pytest.mark.parametrize("code", [400, 401, 403, 404])
def test_errors_that_retrying_cannot_fix_are_raised_immediately(code):
    call = flaky(1, FakeApiError(code))

    with pytest.raises(FakeApiError):
        call_with_retries(call, sleep=lambda _seconds: None)

    assert call.state["calls"] == 1


def test_errors_without_a_status_code_are_raised_immediately():
    call = flaky(1, ValueError("bug in our code"))

    with pytest.raises(ValueError):
        call_with_retries(call, sleep=lambda _seconds: None)

    assert call.state["calls"] == 1


# --- obeying the wait that the server asks for -------------------------------------


class QuotaError(Exception):
    """Looks like a Gemini 429: the response JSON sits in `.details`, with a RetryInfo."""

    def __init__(self, retry_delay=None, message="quota exceeded", code=429):
        super().__init__(message)
        self.code = code
        info = [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": retry_delay}]
        self.details = {"error": {"message": message, "details": info if retry_delay else []}}


def test_the_delay_the_server_asks_for_is_read_from_the_error():
    from factory_app.retry import suggested_delay

    assert suggested_delay(QuotaError("24s")) == 24.0
    assert suggested_delay(QuotaError("0.6s")) == pytest.approx(0.6)
    assert suggested_delay(QuotaError("601ms")) == pytest.approx(0.601)


def test_the_delay_is_also_found_in_the_message_when_there_is_no_retry_info():
    from factory_app.retry import suggested_delay

    error = QuotaError(message="Quota exceeded.\nPlease retry in 8.9s.")

    assert suggested_delay(error) == pytest.approx(8.9)


def test_an_error_without_any_hint_has_no_suggested_delay():
    from factory_app.retry import suggested_delay

    assert suggested_delay(QuotaError()) is None
    assert suggested_delay(ValueError("nothing here")) is None


def test_the_hint_is_found_on_the_underlying_cause_too():
    from factory_app.retry import suggested_delay

    wrapper = RuntimeError("wrapped")
    wrapper.__cause__ = QuotaError("12s")

    assert suggested_delay(wrapper) == 12.0


def test_a_retry_waits_at_least_as_long_as_the_server_asks():
    sleeps = []
    call = flaky(1, QuotaError("24s"))

    call_with_retries(call, base_delay=2, sleep=sleeps.append)

    assert sleeps[0] >= 24  # the plain backoff would have waited 2 seconds and failed again


def test_a_short_hint_never_makes_the_wait_shorter_than_the_backoff():
    sleeps = []
    call = flaky(2, QuotaError("0s"))

    call_with_retries(call, base_delay=2, sleep=sleeps.append)

    assert sleeps == [2, 4]


def test_a_huge_hint_is_capped_so_a_run_never_hangs_for_hours():
    from factory_app.retry import MAX_DELAY

    sleeps = []
    call = flaky(1, QuotaError("86400s"))

    call_with_retries(call, base_delay=2, sleep=sleeps.append)

    assert sleeps == [MAX_DELAY]


# --- a failed connection is retried like a busy model -------------------------------------------


@pytest.mark.parametrize(
    "error",
    [
        httpx.RemoteProtocolError("Server disconnected without sending a response."),
        httpx.ConnectError("connection refused"),
        httpx.ReadTimeout("slow"),
        ConnectionResetError("reset"),
        TimeoutError("timed out"),
    ],
)
def test_a_failed_connection_is_retried(error):
    sleeps = []
    call = flaky(2, error)

    assert call_with_retries(call, sleep=sleeps.append) == "ok"
    assert call.state["calls"] == 3 and sleeps == [2.0, 4.0]


def test_a_connection_error_wrapped_by_another_error_is_still_retried():
    def wrapped():
        try:
            raise httpx.RemoteProtocolError("hung up")
        except httpx.RemoteProtocolError as error:
            raise RuntimeError("model call failed") from error

    sleeps = []
    state = {"calls": 0}

    def call():
        state["calls"] += 1
        if state["calls"] == 1:
            wrapped()
        return "ok"

    assert call_with_retries(call, sleep=sleeps.append) == "ok" and len(sleeps) == 1


def test_a_connection_that_never_comes_back_is_raised_after_the_attempts():
    error = httpx.RemoteProtocolError("hung up")
    call = flaky(10, error)

    with pytest.raises(httpx.RemoteProtocolError):
        call_with_retries(call, max_attempts=3, sleep=lambda seconds: None)

    assert call.state["calls"] == 3


@pytest.mark.parametrize("error", [ValueError("bad"), KeyError("x"), RuntimeError("bug")])
def test_a_bug_of_ours_is_still_not_retried(error):
    call = flaky(1, error)

    with pytest.raises(type(error)):
        call_with_retries(call, sleep=lambda seconds: None)

    assert call.state["calls"] == 1
