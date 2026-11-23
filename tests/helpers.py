"""Helpers shared by the tests: card parsing, a deck in a chosen order, screen sizes."""

from __future__ import annotations

import random
from collections.abc import MutableSequence, Sequence
from typing import Any

from basra.core.cards import Card, full_deck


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
