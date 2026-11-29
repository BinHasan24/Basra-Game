"""The interface every computer opponent implements, in the style of the course's DurakBot.

A bot sees only a ``PlayerView``, never the game, and returns a card from its own hand. The
match checks that card: a bot that breaks this rule, or raises an error, cannot stop the
game (see ``play.match``).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from basra.core.capture import Capture
from basra.core.cards import Card
from basra.core.view import PlayerView


class BasraBot(ABC):
    """A computer player."""

    @abstractmethod
    def get_name(self) -> str:
        """Return the name shown for this bot, e.g. ``"Medium computer"``."""

    @abstractmethod
    def choose_card(self, view: PlayerView) -> Card:
        """Choose a card to play.

        Args:
            view: What the bot may see: its hand, the table, the scores, card counts.

        Returns:
            One of the cards in ``view.hand``.
        """

    def observe_turn(self, seat: int, capture: Capture) -> None:  # noqa: B027
        """Hear about a card played by either player; both players see it on the table.

        Bots that remember played cards override this. The default ignores it.

        Args:
            seat: Who played.
            capture: The played card and what it took.
        """

    def observe_new_hand(self) -> None:  # noqa: B027
        """Hear that a new hand starts: the whole deck is shuffled again.

        Bots that remember played cards forget them here. The default does nothing.
        """
