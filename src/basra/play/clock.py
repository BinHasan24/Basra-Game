"""The game's clock: real time, except that it stands still while the game is paused.

Every timed thing in a match reads this clock: a bot's thinking time, the hands changing
places, the cards flying to the table. Stopping one clock therefore stops all of them, and
after the pause each one goes on from where it was, instead of jumping to its end.
"""

from __future__ import annotations

from collections.abc import Callable


class PausableClock:
    """A clock that can be paused and resumed.

    Args:
        source: The real time in seconds, such as ``time.monotonic``; tests pass a clock
            they move by hand.
    """

    def __init__(self, source: Callable[[], float]) -> None:
        self._source: Callable[[], float] = source
        self._paused_at: float | None = None
        """The real time the pause began, or ``None`` while the clock runs."""
        self._paused_for: float = 0.0
        """All the time spent paused before the current pause."""

    @property
    def is_paused(self) -> bool:
        """True while the clock stands still."""
        return self._paused_at is not None

    def now(self) -> float:
        """Return the game time: real time minus the time spent paused.

        Returns:
            Seconds on the same scale as the source; only differences between two readings
            mean something.
        """
        real: float = self._source() if self._paused_at is None else self._paused_at
        return real - self._paused_for

    def pause(self) -> None:
        """Stop the clock. Pausing a paused clock changes nothing."""
        if self._paused_at is None:
            self._paused_at = self._source()

    def resume(self) -> None:
        """Start the clock again where it stopped. Resuming a running clock changes nothing."""
        if self._paused_at is not None:
            self._paused_for += self._source() - self._paused_at
            self._paused_at = None
