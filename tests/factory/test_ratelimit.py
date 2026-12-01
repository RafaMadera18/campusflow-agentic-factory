"""Tests for pacing model requests under the free-tier limit (15 requests per minute)."""

import asyncio

import pytest

from factory_app import agents, ratelimit


class FakeClock:
    """A clock and a sleep that only moves when the pacer asks it to wait."""

    def __init__(self):
        self.now = 1000.0
        self.sleeps = []

    def time(self):
        return self.now

    async def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def pacer(clock, per_minute=3):
    return ratelimit.RequestPacer(per_minute, clock=clock.time, sleep=clock.sleep)


def wait_n(instance, times):
    async def run():
        for _ in range(times):
            await instance.wait()

    asyncio.run(run())


def test_requests_under_the_limit_do_not_wait():
    clock = FakeClock()

    wait_n(pacer(clock, 3), 3)

    assert clock.sleeps == []


def test_the_request_over_the_limit_waits_for_the_oldest_to_leave_the_window():
    clock = FakeClock()

    wait_n(pacer(clock, 3), 4)

    assert len(clock.sleeps) == 1
    assert 59 < clock.sleeps[0] < 61  # the whole minute, because all three were instant


def test_spread_out_requests_never_wait():
    clock = FakeClock()
    instance = pacer(clock, 3)

    async def run():
        for _ in range(9):
            await instance.wait()
            clock.now += 25  # slower than 3 per minute

    asyncio.run(run())

    assert clock.sleeps == []


def test_a_long_run_stays_under_the_limit_in_every_minute():
    clock = FakeClock()
    instance = pacer(clock, 4)
    stamps = []

    async def run():
        for _ in range(40):
            await instance.wait()
            stamps.append(clock.now)

    asyncio.run(run())

    for index, stamp in enumerate(stamps):
        in_window = [s for s in stamps[: index + 1] if stamp - s < 60]
        assert len(in_window) <= 4


def test_zero_disables_the_pacing():
    clock = FakeClock()

    wait_n(pacer(clock, 0), 50)

    assert clock.sleeps == []


def test_the_limit_comes_from_the_environment_with_a_safe_default():
    assert ratelimit.RequestPacer.from_environment({}).max_per_minute == 12
    assert ratelimit.RequestPacer.from_environment({"FACTORY_MAX_RPM": "6"}).max_per_minute == 6
    assert ratelimit.RequestPacer.from_environment({"FACTORY_MAX_RPM": "0"}).max_per_minute == 0


@pytest.mark.parametrize("bad", ["many", "-3", "1.5"])
def test_a_value_that_is_not_a_limit_is_refused_clearly(bad):
    with pytest.raises(ValueError, match="FACTORY_MAX_RPM"):
        ratelimit.RequestPacer.from_environment({"FACTORY_MAX_RPM": bad})


def test_the_default_stays_under_the_free_tier_limit_of_fifteen():
    assert ratelimit.DEFAULT_MAX_PER_MINUTE < 15


# --- every agent is paced -------------------------------------


def test_every_agent_waits_its_turn_before_each_model_request():
    every_agent = [
        agents.intake_agent,
        agents.planner_agent,
        agents.coder_agent,
        agents.test_analyst_agent,
        agents.reviewer_agent,
        agents.security_agent,
        agents.evidence_agent,
    ]

    for agent in every_agent:
        assert agent.before_model_callback is ratelimit.pace_model_requests, agent.name


def test_the_callback_waits_on_the_shared_pacer_and_lets_the_request_through(monkeypatch):
    clock = FakeClock()
    shared = pacer(clock, 1)
    monkeypatch.setattr(ratelimit, "DEFAULT_PACER", shared)

    async def run():
        first = await ratelimit.pace_model_requests(None, None)
        second = await ratelimit.pace_model_requests(None, None)
        return first, second

    first, second = asyncio.run(run())

    assert first is None and second is None  # None means: go ahead with the real request
    assert len(clock.sleeps) == 1
