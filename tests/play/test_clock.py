"""Tests for the game clock that stands still while the game is paused."""

from __future__ import annotations

import pytest

from basra.play.clock import PausableClock


class HandClock:
    """Real time that moves only when a test says so."""

    def __init__(self) -> None:
        self.time: float = 100.0

    def __call__(self) -> float:
        """Return the current time."""
        return self.time


def test_a_running_clock_follows_real_time() -> None:
    real: HandClock = HandClock()
    clock: PausableClock = PausableClock(real)
    start: float = clock.now()
    real.time += 2.5
    assert clock.now() - start == pytest.approx(2.5)
    assert not clock.is_paused


def test_a_paused_clock_stands_still_and_goes_on_from_there() -> None:
    real: HandClock = HandClock()
    clock: PausableClock = PausableClock(real)
    real.time += 1
    clock.pause()
    stopped: float = clock.now()
    real.time += 60
    assert clock.is_paused
    assert clock.now() == stopped
    clock.resume()
    real.time += 1
    assert clock.now() == pytest.approx(stopped + 1)


def test_pausing_twice_and_resuming_twice_count_once() -> None:
    real: HandClock = HandClock()
    clock: PausableClock = PausableClock(real)
    clock.pause()
    real.time += 5
    clock.pause()  # must not restart the pause
    real.time += 5
    clock.resume()
    clock.resume()  # must not count the pause again
    assert clock.now() == pytest.approx(100.0)


def test_several_pauses_add_up() -> None:
    real: HandClock = HandClock()
    clock: PausableClock = PausableClock(real)
    for _ in range(3):
        real.time += 1
        clock.pause()
        real.time += 10
        clock.resume()
    assert clock.now() == pytest.approx(103.0)
