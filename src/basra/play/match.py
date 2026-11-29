"""The flow of a two-player match on one computer, without any drawing.

The engine knows whose turn it is; it does not know that two people share one screen. This
module adds that: between turns a cover hides every hand until the next player is ready,
and after each hand the scores are shown until the players go on. The GUI draws whatever
stage the match is in and turns clicks and keys into calls here, so the flow is tested
without a window.

Stages, in the order they come::

    COVER -> TURN -> COVER -> TURN ... -> HAND_OVER -> COVER ... -> HAND_OVER -> GAME_OVER

This is the controller named in docs/CODING_STANDARDS.md. Bots join it in phase 3.
"""

from __future__ import annotations

import logging
from enum import Enum, auto

from basra.core.cards import Card
from basra.core.game import BasraGame, Phase, TurnResult
from basra.core.scoring import HandResult
from basra.core.view import PlayerView
from basra.play.messages import move_line

logger: logging.Logger = logging.getLogger(__name__)


class Stage(Enum):
    """What the screen shows and what the players are asked to do."""

    COVER = auto()
    """Every hand is hidden; the next player confirms they are at the screen."""
    TURN = auto()
    """The current player sees their hand, chooses a card and plays it."""
    HAND_OVER = auto()
    """The hand's scores are shown; confirming deals the next hand."""
    GAME_OVER = auto()
    """A player has won. Nothing more can happen in this match."""


class Match:
    """Drives one game between two people sharing a screen.

    Args:
        game: A new game; the match takes it over.
    """

    def __init__(self, game: BasraGame) -> None:
        self._game: BasraGame = game
        self._stage: Stage = Stage.COVER
        self._selected: int | None = None
        self._last_move: str | None = None
        self._last_turn: TurnResult | None = None

    # --- What the screen shows ---------------------------------------------

    @property
    def stage(self) -> Stage:
        """What the screen shows now."""
        return self._stage

    @property
    def names(self) -> tuple[str, ...]:
        """Both players' names, in seat order."""
        return self._game.player_names

    @property
    def scores(self) -> tuple[int, ...]:
        """Both players' game totals, in seat order."""
        return self._game.scores

    @property
    def current_name(self) -> str:
        """The name of the player whose turn it is or comes next."""
        return self._game.player_names[self._game.current_seat]

    @property
    def view(self) -> PlayerView:
        """What the current player may see. Only drawn during ``TURN``."""
        return self._game.current_view()

    @property
    def selected(self) -> int | None:
        """Position in the hand of the chosen card, or ``None``."""
        return self._selected

    @property
    def last_move(self) -> str | None:
        """What the previous player did, in words, or ``None`` before the first card."""
        return self._last_move

    @property
    def last_turn(self) -> TurnResult | None:
        """The engine's result for the last card played, or ``None``."""
        return self._last_turn

    @property
    def last_hand(self) -> HandResult | None:
        """The scores of the last finished hand, or ``None`` before the first one ends."""
        results: tuple[HandResult, ...] = self._game.hand_results
        return results[-1] if results else None

    @property
    def hand_number(self) -> int:
        """The current hand, starting from 1."""
        return self._game.hand_number

    @property
    def winner_name(self) -> str | None:
        """The winner's name once the game is over, otherwise ``None``."""
        seat: int | None = self._game.winner_seat
        return None if seat is None else self._game.player_names[seat]

    # --- What the players do -----------------------------------------------

    def confirm(self) -> None:
        """Go on from a screen that waits for the players.

        From the cover the current player's turn starts. From the hand summary the next
        hand is dealt (and covered), or the final screen follows if someone has won.
        Elsewhere nothing happens.
        """
        if self._stage is Stage.COVER:
            self._stage = Stage.TURN
        elif self._stage is Stage.HAND_OVER:
            if self._game.phase is Phase.GAME_OVER:
                self._stage = Stage.GAME_OVER
                return
            self._game.start_next_hand()
            self._last_move = None
            self._stage = Stage.COVER

    def select(self, position: int | None) -> None:
        """Choose a card of the current hand, or clear the choice with ``None``.

        Args:
            position: The card's position in the hand. Ignored if no card is there or if
                it is not a player's turn.
        """
        if self._stage is not Stage.TURN:
            return
        if position is not None and not 0 <= position < len(self.view.hand):
            return
        self._selected = position

    def play_selected(self) -> TurnResult | None:
        """Play the chosen card.

        Returns:
            The engine's result, or ``None`` if it is not a turn or no card is chosen.
        """
        if self._stage is not Stage.TURN or self._selected is None:
            return None
        card: Card = self.view.hand[self._selected]
        name: str = self.current_name
        result: TurnResult = self._game.play_card(card)
        self._selected = None
        self._last_turn = result
        self._last_move = move_line(name, result.capture)
        self._stage = Stage.HAND_OVER if result.ended_hand else Stage.COVER
        logger.debug("%s; next stage %s", self._last_move, self._stage.name)
        return result
