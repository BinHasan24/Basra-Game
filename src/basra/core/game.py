"""The Basra game engine: dealing, turns, rounds, hands and the end of the game.

The engine has no user interface. A console, a GUI or a bot drives it by reading
its state and calling ``play_card``, then ``start_next_hand`` when a hand is over.

One **hand** is a full pass through the deck: 6 **rounds** of 4 cards per player.
The game is a series of hands until a player reaches the points to win (101 by default).
"""

from __future__ import annotations

import logging
import random
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum, auto

from basra.core.capture import Capture, find_capture
from basra.core.cards import Card, Deck, cards_text
from basra.core.constants import (
    CARDS_PER_DEAL,
    MAX_WINNING_SCORE,
    PLAYER_COUNT,
    TABLE_CARDS_AT_DEAL,
    WINNING_SCORE,
)
from basra.core.player import Player
from basra.core.scoring import HandResult, score_hand
from basra.core.view import PlayerView

logger: logging.Logger = logging.getLogger(__name__)


def other_seat(seat: int) -> int:
    """Return the seat of the other player.

    Args:
        seat: A seat, 0 or 1.

    Returns:
        The other seat.
    """
    return (seat + 1) % PLAYER_COUNT


def find_winner(scores: Sequence[int], winning_score: int = WINNING_SCORE) -> int | None:
    """Decide whether the game is over, from the scores after a hand.

    The first player to reach the winning score wins. If both reach it in the same
    hand, the higher score wins. If the scores are equal, another hand is played.

    Args:
        scores: Both players' game totals, in seat order.
        winning_score: The points to win.

    Returns:
        The winning seat, or ``None`` if the game goes on.
    """
    first, second = scores
    if max(first, second) < winning_score or first == second:
        return None
    return 0 if first > second else 1


class Phase(Enum):
    """What the game is waiting for."""

    PLAYING = auto()
    """A player must play a card."""
    HAND_OVER = auto()
    """The hand is scored. Call ``start_next_hand`` to go on."""
    GAME_OVER = auto()
    """A player has won. Nothing more can happen."""


class IllegalMoveError(Exception):
    """Raised when a move is not allowed in the current state of the game."""


@dataclass(frozen=True, slots=True)
class TurnResult:
    """What happened when a card was played.

    Attributes:
        seat: The seat (0 or 1) of the player who played.
        capture: The capture made. If it captured nothing, the card went to the table.
        new_round_dealt: True if this turn emptied both hands and new cards were dealt.
        leftover: Cards left on the table at the end of the hand, given to the
            last player who captured. Empty unless this turn ended the hand.
        leftover_seat: The seat that received ``leftover``, or ``None``.
        hand_result: The scores of the hand, if this turn ended it.
    """

    seat: int
    capture: Capture
    new_round_dealt: bool = False
    leftover: tuple[Card, ...] = ()
    leftover_seat: int | None = None
    hand_result: HandResult | None = None

    @property
    def ended_hand(self) -> bool:
        """True if this turn was the last of the hand."""
        return self.hand_result is not None


class BasraGame:
    """A two-player game of Basra, to 101 points unless the players choose otherwise.

    Args:
        player_names: The names of the two players, in seat order.
        rng: Random generator for shuffling. Pass ``random.Random(seed)`` to make a
            game reproducible.
        first_dealer: The seat that deals the first hand. The other seat plays first.
        winning_score: The points to win, from 1 to ``MAX_WINNING_SCORE``.

    Raises:
        ValueError: If there are not two names, or the dealer or points are out of range.
    """

    def __init__(
        self,
        player_names: Sequence[str] = ("Player 1", "Player 2"),
        rng: random.Random | None = None,
        first_dealer: int = 0,
        winning_score: int = WINNING_SCORE,
    ) -> None:
        if len(player_names) != PLAYER_COUNT:
            raise ValueError("Basra is played by exactly two players")
        if first_dealer not in range(PLAYER_COUNT):
            raise ValueError("first_dealer must be 0 or 1")
        if not 1 <= winning_score <= MAX_WINNING_SCORE:
            raise ValueError(f"winning_score must be from 1 to {MAX_WINNING_SCORE}")
        self._winning_score: int = winning_score
        self._players: tuple[Player, ...] = tuple(Player(name) for name in player_names)
        self._rng: random.Random = rng if rng is not None else random.Random()
        self._dealer: int = first_dealer
        self._deck: Deck = Deck(rng=self._rng)
        self._table: list[Card] = []
        self._current: int = other_seat(first_dealer)
        self._last_capturer: int | None = None
        self._round_number: int = 0
        self._hand_number: int = 0
        self._carried_bonus: int = 0
        self._phase: Phase = Phase.PLAYING
        self._winner: int | None = None
        self._hand_results: list[HandResult] = []
        self._start_hand()

    # --- Read-only state ---------------------------------------------------

    @property
    def player_names(self) -> tuple[str, ...]:
        """Both players' names, in seat order."""
        return tuple(player.name for player in self._players)

    @property
    def table_cards(self) -> tuple[Card, ...]:
        """The cards lying face up on the table, oldest first."""
        return tuple(self._table)

    @property
    def deck_size(self) -> int:
        """How many cards are left in the draw pile."""
        return len(self._deck)

    @property
    def current_seat(self) -> int:
        """The seat (0 or 1) of the player whose turn it is."""
        return self._current

    @property
    def dealer_seat(self) -> int:
        """The seat that dealt the current hand."""
        return self._dealer

    @property
    def round_number(self) -> int:
        """The round within the current hand, from 1 to 6."""
        return self._round_number

    @property
    def hand_number(self) -> int:
        """The current hand, starting from 1."""
        return self._hand_number

    @property
    def carried_bonus(self) -> int:
        """Most-cards points carried over from tied hands into the current hand."""
        return self._carried_bonus

    @property
    def last_capturer(self) -> int | None:
        """The seat that made the last capture in this hand, or ``None``."""
        return self._last_capturer

    @property
    def winning_score(self) -> int:
        """The points to win this game."""
        return self._winning_score

    @property
    def phase(self) -> Phase:
        """What the game is waiting for."""
        return self._phase

    @property
    def winner_seat(self) -> int | None:
        """The seat of the winner once the game is over, otherwise ``None``."""
        return self._winner

    @property
    def hand_results(self) -> tuple[HandResult, ...]:
        """The scores of every finished hand, oldest first."""
        return tuple(self._hand_results)

    @property
    def scores(self) -> tuple[int, ...]:
        """Both players' game totals, in seat order."""
        return tuple(player.score for player in self._players)

    def view_for(self, seat: int) -> PlayerView:
        """Return what the player in ``seat`` is allowed to see.

        Args:
            seat: The seat of the player, 0 or 1.

        Returns:
            A snapshot with that player's hand, but not the opponent's.
        """
        player: Player = self._players[seat]
        opponent: Player = self._players[other_seat(seat)]
        return PlayerView(
            seat=seat,
            hand=player.hand,
            table_cards=self.table_cards,
            scores=self.scores,
            deck_size=self.deck_size,
            opponent_card_count=len(opponent.hand),
            round_number=self._round_number,
            hand_number=self._hand_number,
        )

    def current_view(self) -> PlayerView:
        """Return what the player whose turn it is is allowed to see.

        Returns:
            The view for ``current_seat``.
        """
        return self.view_for(self._current)

    # --- Moves -------------------------------------------------------------

    def play_card(self, card: Card) -> TurnResult:
        """Play a card from the hand of the player whose turn it is.

        The engine works out the capture, moves the cards, passes the turn, and deals
        new cards or ends the hand when both hands are empty.

        Args:
            card: The card to play.

        Returns:
            What happened: the capture, and whether new cards were dealt or the hand ended.

        Raises:
            IllegalMoveError: If no card can be played now or the player does not hold it.
        """
        if self._phase is not Phase.PLAYING:
            raise IllegalMoveError(f"Cannot play a card now: {self._phase.name}")
        player: Player = self._players[self._current]
        if not player.has_card(card):
            raise IllegalMoveError(f"{player.name} does not hold {card}")

        seat: int = self._current
        player.remove_from_hand(card)
        capture: Capture = find_capture(card, self._table)
        self._apply_capture(seat, capture)
        self._log_capture(player.name, capture)

        self._current = other_seat(seat)
        if any(player.hand for player in self._players):
            return TurnResult(seat=seat, capture=capture)
        if self._deck:
            self._deal_round()
            return TurnResult(seat=seat, capture=capture, new_round_dealt=True)
        return self._end_hand(seat, capture)

    def start_next_hand(self) -> None:
        """Start the next hand after the previous one was scored.

        Raises:
            IllegalMoveError: If the current hand is not over.
        """
        if self._phase is not Phase.HAND_OVER:
            raise IllegalMoveError(f"Cannot start a new hand now: {self._phase.name}")
        self._dealer = other_seat(self._dealer)
        self._start_hand()

    # --- Internals ---------------------------------------------------------

    def _apply_capture(self, seat: int, capture: Capture) -> None:
        """Move cards between the table and the player's pile."""
        if not capture.captures_anything:
            self._table.append(capture.card)
            return
        for taken in capture.captured:
            self._table.remove(taken)
        player: Player = self._players[seat]
        player.collect((*capture.captured, capture.card))
        if capture.is_basra:
            player.add_basra()
        self._last_capturer = seat

    @staticmethod
    def _log_capture(player_name: str, capture: Capture) -> None:
        """Log a played card as a game event."""
        if not capture.captures_anything:
            logger.info("%s plays %s to the table", player_name, capture.card)
            return
        logger.info(
            "%s plays %s and captures %s", player_name, capture.card, cards_text(capture.captured)
        )
        if capture.is_basra:
            logger.info("%s makes a basra", player_name)

    def _start_hand(self) -> None:
        """Shuffle a full deck and deal the first round and the table."""
        self._hand_number += 1
        self._deck = Deck(rng=self._rng)
        self._deck.shuffle()
        self._table = []
        self._last_capturer = None
        self._round_number = 0
        for player in self._players:
            player.reset_for_new_hand()
        self._current = other_seat(self._dealer)
        logger.info("Hand %d: %s deals", self._hand_number, self._players[self._dealer].name)
        self._deal_round()
        self._deal_table()
        logger.info("Table: %s", cards_text(self._table))
        self._phase = Phase.PLAYING

    def _deal_round(self) -> None:
        """Deal 4 cards to each player, starting with the player after the dealer."""
        self._round_number += 1
        for seat in (other_seat(self._dealer), self._dealer):
            self._players[seat].receive(self._deck.draw_many(CARDS_PER_DEAL))
        logger.info("Round %d of hand %d dealt", self._round_number, self._hand_number)

    def _deal_table(self) -> None:
        """Deal 4 cards face up. A jack or the 7♦ goes back into the middle of the deck."""
        while len(self._table) < TABLE_CARDS_AT_DEAL:
            card: Card = self._deck.draw()
            if card.is_jack or card.is_seven_of_diamonds:
                self._deck.insert_middle(card)
            else:
                self._table.append(card)

    def _end_hand(self, seat: int, capture: Capture) -> TurnResult:
        """Finish the hand after its last card: hand out the table, score, check for a winner."""
        leftover: tuple[Card, ...] = tuple(self._table)
        leftover_seat: int | None = self._give_table_to_last_capturer()
        result: HandResult = self._score_hand()
        self._phase = Phase.HAND_OVER
        self._check_winner()
        return TurnResult(
            seat=seat,
            capture=capture,
            leftover=leftover,
            leftover_seat=leftover_seat,
            hand_result=result,
        )

    def _give_table_to_last_capturer(self) -> int | None:
        """Give the cards left on the table to the last player who captured.

        Returns:
            The seat that received the cards, or ``None`` if the table was empty.
        """
        leftover: list[Card] = self._table
        self._table = []
        # The last capturer always exists: jacks never stay on the first table, so all
        # four are dealt to the players, and the table cannot empty before a capture.
        # The first jack played therefore lands on cards and captures them.
        if not leftover or self._last_capturer is None:
            return None
        self._players[self._last_capturer].collect(leftover)
        logger.info(
            "%s gets the last table cards: %s",
            self._players[self._last_capturer].name,
            cards_text(leftover),
        )
        return self._last_capturer

    def _score_hand(self) -> HandResult:
        """Score the finished hand and add the points to the game totals."""
        result: HandResult = score_hand(
            piles=[player.pile for player in self._players],
            basra_counts=[player.basra_count for player in self._players],
            carried_bonus=self._carried_bonus,
        )
        self._hand_results.append(result)
        self._carried_bonus = result.carried_bonus
        for player, hand_score in zip(self._players, result.scores, strict=True):
            player.add_score(hand_score.total)
        logger.info(
            "Hand %d scored: %s this hand, game scores %s",
            self._hand_number,
            tuple(hand_score.total for hand_score in result.scores),
            self.scores,
        )
        if result.carried_bonus:
            logger.info("Cards tied: %d points carry over", result.carried_bonus)
        return result

    def _check_winner(self) -> None:
        """End the game if a player has won."""
        self._winner = find_winner(self.scores, self._winning_score)
        if self._winner is None:
            return
        self._phase = Phase.GAME_OVER
        logger.info("%s wins, scores %s", self._players[self._winner].name, self.scores)
