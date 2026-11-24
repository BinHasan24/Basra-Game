"""Time for animations: easing curves and an animation's progress from 0 to 1.

An animation only knows when it started and how long it lasts. Each frame asks it how far
along it is, so the speed does not depend on the frame rate, and a slow frame never makes
an animation lag behind: it simply jumps ahead.
"""

from __future__ import annotations

from dataclasses import dataclass

type Point = tuple[float, float]


def ease_in_out(share: float) -> float:
    """Start slowly, speed up, and slow down again (smoothstep).

    Args:
        share: How far along, from 0 to 1.

    Returns:
        The eased share, also from 0 to 1.
    """
    share = clamp(share)
    return share * share * (3 - 2 * share)


def ease_out(share: float) -> float:
    """Start fast and settle gently, as a card thrown onto a table.

    Args:
        share: How far along, from 0 to 1.

    Returns:
        The eased share, also from 0 to 1.
    """
    return 1 - (1 - clamp(share)) ** 3


def clamp(share: float) -> float:
    """Keep a share between 0 and 1."""
    return max(0.0, min(1.0, share))


def lerp(start: float, end: float, share: float) -> float:
    """The value ``share`` of the way from ``start`` to ``end``."""
    return start + (end - start) * share


def curve(start: Point, bend: Point, end: Point, share: float) -> Point:
    """A point on a smooth path from ``start`` to ``end`` that leans towards ``bend``.

    This is a quadratic Bezier curve: the path starts towards ``bend``, then turns
    towards ``end``, and never passes through ``bend`` itself.

    Args:
        start: Where the path begins.
        bend: The point the path is pulled towards.
        end: Where the path ends.
        share: How far along, from 0 to 1.

    Returns:
        The point on the path.
    """
    first: Point = (lerp(start[0], bend[0], share), lerp(start[1], bend[1], share))
    second: Point = (lerp(bend[0], end[0], share), lerp(bend[1], end[1], share))
    return lerp(first[0], second[0], share), lerp(first[1], second[1], share)


@dataclass(frozen=True, slots=True)
class Animation:
    """A stretch of time during which something moves.

    Attributes:
        start: When it began, in seconds on the app's clock.
        duration: How long it lasts, in seconds.
    """

    start: float
    duration: float

    def progress(self, now: float) -> float:
        """How far along the animation is, from 0 to 1.

        Args:
            now: The time on the app's clock.

        Returns:
            0 before it starts, 1 once it has ended.
        """
        if self.duration <= 0:
            return 1.0
        return clamp((now - self.start) / self.duration)

    def is_done(self, now: float) -> bool:
        """True once the animation has ended.

        Args:
            now: The time on the app's clock.

        Returns:
            Whether ``now`` is at or after the end.
        """
        return self.progress(now) >= 1.0
