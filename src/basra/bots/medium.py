"""The medium computer: it takes the most it can now and avoids leaving a basra."""

from __future__ import annotations

import logging

from basra.bots.base import BasraBot
from basra.bots.judgement import gain, gives_basra, table_after, unseen_cards
from basra.core.capture import Capture, find_capture
from basra.core.cards import Card
from basra.core.constants import BASRA_POINTS
from basra.core.scoring import card_points
from basra.core.view import PlayerView

logger: logging.Logger = logging.getLogger(__name__)


class MediumBot(BasraBot):
    """Greedy: the card worth most now, minus a basra's points if it leaves one possible.

    When no card takes anything, it lays down the card worth least, keeping jacks, aces,
    the 2♣ and the 10♦ for later.
    """

    def get_name(self) -> str:
        """Return ``"Medium computer"``."""
        return "Medium computer"

    def choose_card(self, view: PlayerView) -> Card:
        """Choose the card with the best value now.

        Args:
            view: What the bot may see.

        Returns:
            A card from ``view.hand``.
        """
        unseen: list[Card] = unseen_cards(view)
        choice: Card = max(view.hand, key=lambda card: self._value(card, view, unseen))
        logger.debug("Medium plays %s", choice)
        return choice

    @staticmethod
    def _value(card: Card, view: PlayerView, unseen: list[Card]) -> tuple[float, int]:
        """The card's worth now, then a tie-break that keeps valuable cards in hand."""
        capture: Capture = find_capture(card, view.table_cards)
        risk: int = (
            BASRA_POINTS if gives_basra(table_after(capture, view.table_cards), unseen) else 0
        )
        return gain(capture) - risk, -card_points(card)
