"""The AI player: a language model chooses the card, and the hard computer stands by.

``AiBot`` writes the position as text (``ai_prompt``), asks a model through any
``LlmClient`` (``ai_client``), and checks the answer. Whatever goes wrong, a missing
connection, a timeout, or an answer without a card from the hand, the hard computer
chooses that card instead and a warning is logged. After two failures in a row the model
is not asked again in this game, so a missing connection costs at most two waits.
"""

from __future__ import annotations

import logging
import time

from basra.bots.ai_client import AiConfig, LlmClient, LlmError, make_client
from basra.bots.ai_prompt import SYSTEM_PROMPT, AiChoice, ReplyError, describe_position, parse_reply
from basra.bots.base import BasraBot
from basra.bots.hard import HardBot
from basra.core.capture import Capture
from basra.core.cards import Card
from basra.core.view import PlayerView

logger: logging.Logger = logging.getLogger(__name__)

AI_NAME: str = "AI player"
MAX_FAILURES: int = 2
"""Failures in a row after which the model is not asked again in this game."""


class AiBot(BasraBot):
    """Plays the card a language model chooses, or the hard computer's card if that fails.

    Args:
        client: Asks the model.
        winning_score: The points to win, which the model is told.
        fallback: Chooses when the model cannot; the hard computer unless a test gives
            another bot.
    """

    def __init__(
        self, client: LlmClient, winning_score: int, fallback: BasraBot | None = None
    ) -> None:
        self._client: LlmClient = client
        self._winning_score: int = winning_score
        self._fallback: BasraBot = fallback if fallback is not None else HardBot()
        self._seen: set[Card] = set()
        self._failures: int = 0

    def get_name(self) -> str:
        """Return ``"AI player"``."""
        return AI_NAME

    @property
    def is_asking(self) -> bool:
        """False once the model has failed too often and the fallback plays every card."""
        return self._failures < MAX_FAILURES

    def observe_turn(self, seat: int, capture: Capture) -> None:
        """Remember the played card and what it took, and tell the fallback.

        Args:
            seat: Who played.
            capture: The played card and what it took.
        """
        self._seen.update((capture.card, *capture.captured))
        self._fallback.observe_turn(seat, capture)

    def observe_new_hand(self) -> None:
        """Forget the last hand, and tell the fallback."""
        self._seen.clear()
        self._fallback.observe_new_hand()

    def choose_card(self, view: PlayerView) -> Card:
        """Ask the model for a card; use the fallback's card if there is no valid answer.

        This waits for the network, so the GUI calls it on another thread.

        Args:
            view: What the AI player may see.

        Returns:
            A card from ``view.hand``.
        """
        if not self.is_asking:
            return self._fallback.choose_card(view)
        prompt: str = describe_position(view, self._seen, self._winning_score)
        started: float = time.monotonic()
        try:
            choice: AiChoice = parse_reply(self._client.complete(SYSTEM_PROMPT, prompt), view.hand)
        except (LlmError, ReplyError) as error:
            self._failures += 1
            logger.warning("The AI gave no card (%s); the hard computer chooses", error)
            if not self.is_asking:
                logger.warning("The AI failed %d times; the hard computer plays on", MAX_FAILURES)
            return self._fallback.choose_card(view)
        self._failures = 0
        seconds: float = time.monotonic() - started
        logger.debug("The AI plays %s in %.2f s: %s", choice.card, seconds, choice.reason)
        return choice.card


def make_ai_bot(config: AiConfig | None, winning_score: int) -> BasraBot:
    """Make the bot for an AI seat.

    Args:
        config: The AI settings, or ``None`` if no AI is set up on this computer.
        winning_score: The points to win, which the model is told.

    Returns:
        An ``AiBot``, or the hard computer when there is no AI to ask.
    """
    if config is None:
        logger.warning("No AI is set up; the hard computer plays the AI seat")
        return HardBot()
    logger.info("The AI player asks %s", config.description)
    return AiBot(make_client(config), winning_score)
