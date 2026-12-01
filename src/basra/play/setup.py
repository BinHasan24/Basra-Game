"""What the players choose on the start screen, and the match it makes. No drawing here.

The start screen edits a ``GameSetup``; "Start game" turns it into a ``Match`` with the
right names, bots and points to win. The AI settings come from environment variables
(``bots.ai_client``) and are read once, by the entry point, into ``GameSetup.ai``; a bot
file named with ``--bot-file`` is loaded once into ``GameSetup.external`` the same way.
Keeping the choices in plain frozen values means they are tested without a window and the
screen holds no game logic.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from enum import Enum

from basra.bots.ai import AI_NAME, make_ai_bot
from basra.bots.ai_client import AiConfig
from basra.bots.base import BasraBot
from basra.bots.factory import Level, make_bot
from basra.core.constants import MAX_WINNING_SCORE, WINNING_SCORE
from basra.core.game import BasraGame
from basra.play.match import Match
from basra.play.settings import Settings

NAME_LENGTH: int = 16
"""Longest name a player may type; longer names would not fit on the score plates."""
WINNING_CHOICES: tuple[int, ...] = (51, WINNING_SCORE, 151, 201)
"""Points to win offered with one click; any other number from 1 to 1,000 can be typed."""
EXTERNAL_NAME: str = "Guest bot"
"""The default name of a seat played by an external bot."""


class SeatKind(Enum):
    """Who plays in a seat. The value is the word shown to the players."""

    PERSON = "Person"
    COMPUTER = "Computer"
    EXTERNAL = "External"
    """A bot from a Python file the player named with ``--bot-file`` (``bots.external``)."""
    AI = "AI"
    """A language model chooses the cards (``bots.ai``)."""


@dataclass(frozen=True, slots=True)
class SeatChoice:
    """One seat as chosen on the start screen.

    Attributes:
        name: The name typed, possibly empty.
        kind: A person, the computer, an external bot, or the AI.
        level: How strong the computer plays, if it is the computer.
    """

    name: str = ""
    kind: SeatKind = SeatKind.PERSON
    level: Level = Level.MEDIUM

    def shown_name(self, seat: int) -> str:
        """The name to play under: the one typed, or a default when it is empty.

        Args:
            seat: 0 or 1, for the default "Player 1" or "Player 2".

        Returns:
            The trimmed name, "Player N" for a person, "<Level> computer", "Guest bot" for
            an external bot, or "AI player".
        """
        typed: str = self.name.strip()[:NAME_LENGTH]
        if typed:
            return typed
        if self.kind is SeatKind.COMPUTER:
            return f"{self.level.value} computer"
        if self.kind is SeatKind.EXTERNAL:
            return EXTERNAL_NAME
        if self.kind is SeatKind.AI:
            return AI_NAME
        return f"Player {seat + 1}"


def _default_seats() -> tuple[SeatChoice, SeatChoice]:
    return SeatChoice(), SeatChoice(kind=SeatKind.COMPUTER)


@dataclass(frozen=True, slots=True)
class GameSetup:
    """Everything chosen before a game.

    Attributes:
        seats: The two seats, in seat order.
        winning_score: The points to win.
        settings: How the game is shown.
        ai: Where the AI player asks, or ``None`` if no AI is set up on this computer;
            an AI seat is then played by the hard computer.
        external: The bot class loaded with ``--bot-file``, or ``None``. Without one the
            start screen offers no External seat, and an External seat set up in code is
            played by the hard computer.
    """

    seats: tuple[SeatChoice, SeatChoice] = field(default_factory=_default_seats)
    winning_score: int = WINNING_SCORE
    settings: Settings = field(default_factory=Settings)
    ai: AiConfig | None = None
    external: type[BasraBot] | None = None

    def with_seat(self, seat: int, choice: SeatChoice) -> GameSetup:
        """Return a copy with one seat changed.

        Args:
            seat: 0 or 1.
            choice: The new choice for that seat.

        Returns:
            The new setup.
        """
        seats: list[SeatChoice] = list(self.seats)
        seats[seat] = choice
        return replace(self, seats=(seats[0], seats[1]))

    def with_winning_score(self, points: int) -> GameSetup:
        """Return a copy with other points to win, kept from 1 to 1,000.

        Args:
            points: The points asked for.

        Returns:
            The new setup.
        """
        return replace(self, winning_score=max(1, min(MAX_WINNING_SCORE, points)))

    def make_match(self, rng: random.Random) -> Match:
        """Start a match with these choices.

        Args:
            rng: Random generator for the deal and the easy bot.

        Returns:
            A new match, before the first card.
        """
        names: tuple[str, ...] = tuple(
            choice.shown_name(seat) for seat, choice in enumerate(self.seats)
        )
        bots: list[BasraBot | None] = [self._bot_for(choice, rng) for choice in self.seats]
        game: BasraGame = BasraGame(names, rng=rng, winning_score=self.winning_score)
        return Match(game, bots)

    def _bot_for(self, choice: SeatChoice, rng: random.Random) -> BasraBot | None:
        """The bot that plays a seat, or ``None`` for a person."""
        if choice.kind is SeatKind.COMPUTER:
            return make_bot(choice.level, rng)
        if choice.kind is SeatKind.EXTERNAL:
            return self.external() if self.external is not None else make_bot(Level.HARD, rng)
        if choice.kind is SeatKind.AI:
            return make_ai_bot(self.ai, self.winning_score)
        return None
