"""Helpers shared by the tests: cards, decks, screen sizes and matches played forward."""

from __future__ import annotations

import random
from collections.abc import MutableSequence, Sequence
from typing import Any

from basra.core.cards import Card, full_deck
from basra.core.game import BasraGame
from basra.play.match import Match, Stage


def cards(text: str) -> list[Card]:
    """Parse space-separated cards, e.g. ``cards("10h 4d QS")``."""
    return [Card.parse(part) for part in text.split()]


class StackedRandom(random.Random):
    """A random generator whose ``shuffle`` puts the deck in a chosen order.

    Args:
        draw_order: The cards in the order they will be drawn. Any cards of the full
            deck not listed are drawn afterwards, in a fixed order.
    """

    def __init__(self, draw_order: Sequence[Card]) -> None:
        super().__init__(0)
        rest: list[Card] = [card for card in full_deck() if card not in draw_order]
        self._order: list[Card] = list(draw_order) + rest

    def shuffle(self, x: MutableSequence[Any]) -> None:
        """Arrange ``x`` so that cards are drawn in the chosen order (top is last)."""
        x[:] = list(reversed(self._order))


SCREEN_SIZES: tuple[tuple[int, int], ...] = ((1366, 768), (1920, 1080), (2560, 1440))
"""The three window sizes every GUI screen is checked at."""


PLAY_UNTIL_STEPS: int = 20_000
"""Far more steps than any game takes; reaching it means the stage cannot come."""


def new_match(seed: int = 1) -> Match:
    """A match between Hussein and Sara with a reproducible deal."""
    return Match(BasraGame(("Hussein", "Sara"), rng=random.Random(seed)))


def play_until(match: Match, stage: Stage, rng: random.Random) -> None:
    """Play until ``stage`` is reached, going on from every waiting screen.

    People play random cards; bots play their own choice.

    Raises:
        AssertionError: If the stage is not reached in far more steps than a game takes.
    """
    for _ in range(PLAY_UNTIL_STEPS):
        if match.stage is stage:
            return
        if match.stage is Stage.TURN:
            match.select(rng.randrange(len(match.view.hand)))
            match.play_selected()
        elif match.stage is Stage.BOT_TURN:
            match.play_bot_turn()
        else:
            match.confirm()
    raise AssertionError(f"{stage.name} was never reached")
