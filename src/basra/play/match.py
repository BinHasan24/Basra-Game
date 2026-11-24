"""The flow of a two-player match on one computer, without any drawing.

The engine knows whose turn it is; it does not know who sits at the screen. This module adds
that. A seat is a person or a bot. When two people share the screen, a cover hides every
hand between their turns until the next player is ready. When a bot plays, the match asks
it for a card and checks the answer. After each hand the scores wait until the players go
on. The GUI draws whatever stage the match is in and turns clicks and keys into calls here,
so the flow is tested without a window.

Stages, two people::

    COVER -> TURN -> COVER -> TURN ... -> HAND_OVER -> COVER ... -> HAND_OVER -> GAME_OVER

A person against a bot::

    TURN -> BOT_TURN -> TURN ... -> HAND_OVER -> ... -> GAME_OVER

This is the controller named in docs/CODING_STANDARDS.md.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from enum import Enum, auto

from basra.bots.base import BasraBot
from basra.core.cards import Card
from basra.core.constants import PLAYER_COUNT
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
    """The current player, a person, sees their hand, chooses a card and plays it."""
    BOT_TURN = auto()
    """A bot is to play; the GUI calls ``play_bot_turn`` when it is ready to show it."""
    HAND_OVER = auto()
    """The hand's scores are shown; confirming deals the next hand."""
    GAME_OVER = auto()
    """A player has won. Nothing more can happen in this match."""


class Match:
    """Drives one game on one screen, between people, bots, or both.

    Args:
        game: A new game; the match takes it over.
        bots: For each seat, its bot, or ``None`` for a person. Two people by default.

    Raises:
        ValueError: If there is not one entry per seat.
    """

    def __init__(
        self, game: BasraGame, bots: Sequence[BasraBot | None] = (None,) * PLAYER_COUNT
    ) -> None:
        if len(bots) != PLAYER_COUNT:
            raise ValueError("give a bot or None for each of the two seats")
        self._game: BasraGame = game
        self._bots: tuple[BasraBot | None, ...] = tuple(bots)
        self._selected: int | None = None
        self._last_move: str | None = None
        self._last_turn: TurnResult | None = None
        self._stage: Stage = self._stage_for_next_turn()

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
    def screen_seat(self) -> int:
        """The seat whose cards are at the bottom of the screen.

        The person at the screen when only one person plays; the current player when two
        people share it; seat 0 when two bots play.
        """
        people: list[int] = [seat for seat, bot in enumerate(self._bots) if bot is None]
        if len(people) == 1:
            return people[0]
        return self._game.current_seat if people else 0

    @property
    def screen_view(self) -> PlayerView:
        """What the player at the bottom of the screen may see."""
        return self._game.view_for(self.screen_seat)

    @property
    def current_seat(self) -> int:
        """The seat whose turn it is or comes next."""
        return self._game.current_seat

    def is_bot(self, seat: int) -> bool:
        """True if a bot plays in this seat.

        Args:
            seat: 0 or 1.

        Returns:
            Whether the seat is a bot.
        """
        return self._bots[seat] is not None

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
    def winning_score(self) -> int:
        """The points to win this game."""
        return self._game.winning_score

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
            for bot in self._bots:
                if bot is not None:
                    bot.observe_new_hand()
            self._last_move = None
            self._stage = self._stage_for_next_turn()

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
        self._selected = None
        return self._play(card)

    def play_bot_turn(self) -> TurnResult | None:
        """Let the bot whose turn it is choose a card and play it at once.

        Returns:
            The engine's result, or ``None`` if it is not a bot's turn.
        """
        card: Card | None = self.bot_choice()
        return None if card is None else self.play_bot_card(card)

    def bot_choice(self) -> Card | None:
        """Ask the bot whose turn it is for a card, and check it. The match does not change.

        A card that is not in the bot's hand, or an error inside the bot, cannot stop the
        game: it is logged and the bot's first card is chosen instead. An AI bot may take
        seconds to answer, so the GUI calls this on another thread while the match waits
        at ``BOT_TURN``, and then plays the answer with ``play_bot_card``.

        Returns:
            A card from the bot's hand, or ``None`` if it is not a bot's turn.
        """
        bot: BasraBot | None = self._bots[self._game.current_seat]
        if self._stage is not Stage.BOT_TURN or bot is None:
            return None
        return self._ask(bot, self.view)

    def play_bot_card(self, card: Card) -> TurnResult | None:
        """Play the card a bot chose with ``bot_choice``.

        Args:
            card: The chosen card. If it is no longer in the hand, the first card is
                played and a warning is logged.

        Returns:
            The engine's result, or ``None`` if it is not a bot's turn.
        """
        if self._stage is not Stage.BOT_TURN or not self.is_bot(self.current_seat):
            return None
        hand: tuple[Card, ...] = self.view.hand
        if card not in hand:
            logger.warning("%s is not in the bot's hand; it plays its first card", card)
            card = hand[0]
        return self._play(card)

    # --- Internals ---------------------------------------------------------

    def _ask(self, bot: BasraBot, view: PlayerView) -> Card:
        """Ask a bot for a card and check it, falling back to its first card."""
        try:
            card: Card = bot.choose_card(view)
        except Exception:
            logger.warning("%s failed; it plays its first card", bot.get_name(), exc_info=True)
            return view.hand[0]
        if card not in view.hand:
            logger.warning(
                "%s chose %s, not in its hand; it plays its first card", bot.get_name(), card
            )
            return view.hand[0]
        return card

    def _play(self, card: Card) -> TurnResult:
        """Play a card for the current player, tell the bots, and move to the next stage."""
        seat: int = self._game.current_seat
        name: str = self.current_name
        result: TurnResult = self._game.play_card(card)
        for bot in self._bots:
            if bot is not None:
                bot.observe_turn(seat, result.capture)
        self._last_turn = result
        self._last_move = move_line(name, result.capture)
        self._stage = Stage.HAND_OVER if result.ended_hand else self._stage_for_next_turn()
        logger.debug("%s; next stage %s", self._last_move, self._stage.name)
        return result

    def _stage_for_next_turn(self) -> Stage:
        """The stage for the player whose turn it is: a bot plays, a person may need a cover."""
        if self._bots[self._game.current_seat] is not None:
            return Stage.BOT_TURN
        both_people: bool = all(bot is None for bot in self._bots)
        return Stage.COVER if both_people else Stage.TURN
