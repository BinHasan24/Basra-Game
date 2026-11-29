"""Tests for animation timing and easing."""

from __future__ import annotations

import pytest

from basra.gui.motion import Animation, clamp, curve, ease_in_out, ease_out, lerp


@pytest.mark.parametrize("ease", [ease_in_out, ease_out])
def test_easing_starts_at_zero_ends_at_one_and_stays_inside(ease: object) -> None:
    assert callable(ease)
    assert ease(0) == 0
    assert ease(1) == 1
    assert ease(-3) == 0
    assert ease(7) == 1
    values: list[float] = [ease(step / 20) for step in range(21)]
    assert values == sorted(values)


def test_ease_out_is_ahead_of_steady_speed_and_ease_in_out_is_symmetric() -> None:
    assert ease_out(0.3) > 0.3
    assert ease_in_out(0.5) == 0.5
    assert ease_in_out(0.25) == pytest.approx(1 - ease_in_out(0.75))


def test_clamp_and_lerp() -> None:
    assert clamp(-1) == 0
    assert clamp(2) == 1
    assert lerp(10, 20, 0.25) == 12.5


def test_a_curve_starts_and_ends_at_its_ends_and_leans_towards_its_bend() -> None:
    start, bend, end = (0.0, 0.0), (50.0, 100.0), (100.0, 0.0)
    assert curve(start, bend, end, 0) == start
    assert curve(start, bend, end, 1) == end
    middle: tuple[float, float] = curve(start, bend, end, 0.5)
    assert middle == (50.0, 50.0)


def test_an_animation_runs_from_zero_to_one_over_its_duration() -> None:
    animation: Animation = Animation(start=10.0, duration=2.0)
    assert animation.progress(9.0) == 0
    assert animation.progress(11.0) == 0.5
    assert animation.progress(13.0) == 1
    assert not animation.is_done(11.9)
    assert animation.is_done(12.0)


def test_an_animation_of_no_length_is_done_at_once() -> None:
    assert Animation(start=5.0, duration=0).progress(0) == 1
