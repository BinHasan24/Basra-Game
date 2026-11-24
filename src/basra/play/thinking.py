"""A bot's choice made on another thread, so the window keeps drawing while it waits.

The AI player waits for the network, up to several seconds. If the window waited with it,
it would freeze, and Windows would call it "Not Responding". So the GUI starts a
``BotThinking`` with ``Match.bot_choice`` and looks each frame whether the card is ready.

Only the worker thread calls the bot, and only while the match waits at ``BOT_TURN``:
nothing else changes the match or the bot in that time, so they need no locks. The card is
played on the main thread, by the GUI, with ``Match.play_bot_card``.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from basra.core.cards import Card

logger: logging.Logger = logging.getLogger(__name__)


class BotThinking:
    """Runs one bot choice on a worker thread.

    Args:
        ask: Returns the bot's card, e.g. ``match.bot_choice``.
        fallback: The card to play if ``ask`` fails or returns nothing.
    """

    def __init__(self, ask: Callable[[], Card | None], fallback: Card) -> None:
        self._fallback: Card = fallback
        self._card: Card | None = None
        # A daemon thread: closing the window never waits for a slow answer.
        self._thread: threading.Thread = threading.Thread(
            target=self._run, args=(ask,), name="bot-thinking", daemon=True
        )
        self._thread.start()

    def _run(self, ask: Callable[[], Card | None]) -> None:
        """Ask on the worker thread and keep the card."""
        try:
            card: Card | None = ask()
        except Exception:
            logger.warning("The bot's choice failed; it plays its first card", exc_info=True)
            card = None
        self._card = card if card is not None else self._fallback

    def result(self, wait: float = 0.0) -> Card | None:
        """The chosen card, or ``None`` while the bot is still choosing.

        Args:
            wait: Seconds to wait for a choice that is nearly done. Keep it far below one
                frame for the window.

        Returns:
            The card, once the worker is done.
        """
        self._thread.join(wait)
        return None if self._thread.is_alive() else self._card
