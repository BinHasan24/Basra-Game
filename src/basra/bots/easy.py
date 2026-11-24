"""The easy computer: a random card, but it does not hand the opponent an easy basra."""

from __future__ import annotations

import logging
import random

from basra.bots.base import BasraBot
from basra.bots.judgement import gives_basra, table_after, unseen_cards
from basra.core.capture import find_capture
from basra.core.cards import Card
from basra.core.view import PlayerView

logger: logging.Logger = logging.getLogger(__name__)


class EasyBot(BasraBot):
    """Plays a random card, avoiding any card after which a basra becomes possible.

    Args:
        rng: Random generator, so games against it can be repeated.
    """

    def __init__(self, rng: random.Random) -> None:
        self._rng: random.Random = rng

    def get_name(self) -> str:
        """Return ``"Easy computer"``."""
        return "Easy computer"

    def choose_card(self, view: PlayerView) -> Card:
        """Choose a random safe card, or any random card if none is safe.

        Args:
            view: What the bot may see.

        Returns:
            A card from ``view.hand``.
        """
        unseen: list[Card] = unseen_cards(view)
        safe: list[Card] = [
            card
            for card in view.hand
            if not gives_basra(
                table_after(find_capture(card, view.table_cards), view.table_cards), unseen
            )
        ]
        choice: Card = self._rng.choice(safe or list(view.hand))
        logger.debug("Easy: %d safe of %d, plays %s", len(safe), len(view.hand), choice)
        return choice
