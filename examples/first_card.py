"""A complete external bot: the smallest file ``python -m basra --bot-file`` accepts.

Start the game with ``python -m basra --bot-file examples/first_card.py`` and choose
External for a seat. A bot file defines one concrete subclass of ``BasraBot`` that can be
created without arguments, with ``get_name`` and ``choose_card``. It may also define
``observe_turn`` and ``observe_new_hand`` to follow the game, as the built-in levels do.
"""

from basra.bots.base import BasraBot
from basra.core.cards import Card
from basra.core.view import PlayerView


class FirstCardBot(BasraBot):
    """Plays the first card in its hand, whatever is on the table."""

    def get_name(self) -> str:
        """Return the name shown in the logs.

        Returns:
            The bot's name.
        """
        return "First card"

    def choose_card(self, view: PlayerView) -> Card:
        """Choose the first card in the hand; every card in the hand can be played.

        Args:
            view: What this bot may see: its own hand, the table and the scores.

        Returns:
            The first card of ``view.hand``.
        """
        return view.hand[0]
