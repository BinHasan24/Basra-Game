"""The hard computer: it remembers the cards played this hand and thinks one move ahead."""

from __future__ import annotations

import logging

from basra.bots.base import BasraBot
from basra.bots.judgement import expected_reply, gain, table_after, unseen_cards
from basra.core.capture import Capture, find_capture
from basra.core.cards import Card
from basra.core.scoring import card_points
from basra.core.view import PlayerView

logger: logging.Logger = logging.getLogger(__name__)


class HardBot(BasraBot):
    """Chooses the card whose gain, minus the opponent's expected best reply, is largest.

    It remembers every card played and taken in this hand, so it knows which cards can
    still be in the opponent's hand. ``judgement.expected_reply`` weighs each of them by
    the chance that the opponent holds it and that nothing better is held.
    """

    def __init__(self) -> None:
        self._seen: set[Card] = set()

    def get_name(self) -> str:
        """Return ``"Hard computer"``."""
        return "Hard computer"

    @property
    def remembered(self) -> frozenset[Card]:
        """The cards seen played or taken in this hand."""
        return frozenset(self._seen)

    def observe_turn(self, seat: int, capture: Capture) -> None:
        """Remember the played card and what it took.

        Args:
            seat: Who played (both players' cards are remembered).
            capture: The played card and what it took.
        """
        self._seen.update((capture.card, *capture.captured))

    def observe_new_hand(self) -> None:
        """Forget the last hand: the deck is shuffled again."""
        self._seen.clear()

    def choose_card(self, view: PlayerView) -> Card:
        """Choose the card with the best value after the opponent's likely reply.

        Args:
            view: What the bot may see.

        Returns:
            A card from ``view.hand``.
        """
        unseen: list[Card] = unseen_cards(view, self._seen)
        choice: Card = max(view.hand, key=lambda card: self._value(card, view, unseen))
        logger.debug("Hard plays %s (%d cards unseen)", choice, len(unseen))
        return choice

    @staticmethod
    def _value(card: Card, view: PlayerView, unseen: list[Card]) -> tuple[float, int]:
        """Gain now minus the expected reply, then a tie-break that keeps valuable cards."""
        capture: Capture = find_capture(card, view.table_cards)
        after: tuple[Card, ...] = table_after(capture, view.table_cards)
        reply: float = expected_reply(after, unseen, view.opponent_card_count)
        return gain(capture) - reply, -card_points(card)
