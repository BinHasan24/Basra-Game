"""Scoring at the end of a hand.

| What                              | Points |
|-----------------------------------|--------|
| Most cards (27 or more of the 52) | 30     |
| Each jack and each ace            | 1      |
| Two of clubs (2♣)                 | 2      |
| Ten of diamonds (10♦)             | 3      |
| Each basra                        | 10     |

If both players have 26 cards, nobody gets the most-cards bonus and it carries over to
the next hand (so the most cards in the next hand are worth 60).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from basra.core.cards import TEN_OF_DIAMONDS, TWO_OF_CLUBS, Card, Rank
from basra.core.constants import (
    ACE_POINTS,
    BASRA_POINTS,
    JACK_POINTS,
    MOST_CARDS_BONUS,
    PLAYER_COUNT,
    TEN_OF_DIAMONDS_POINTS,
    TWO_OF_CLUBS_POINTS,
)


def card_points(card: Card) -> int:
    """Return the points a single captured card is worth.

    Args:
        card: A captured card.

    Returns:
        The card's points: 3 for the 10♦, 2 for the 2♣, 1 for a jack or an ace,
        and 0 for every other card.
    """
    if card == TEN_OF_DIAMONDS:
        return TEN_OF_DIAMONDS_POINTS
    if card == TWO_OF_CLUBS:
        return TWO_OF_CLUBS_POINTS
    if card.rank is Rank.JACK:
        return JACK_POINTS
    if card.rank is Rank.ACE:
        return ACE_POINTS
    return 0


def cards_points(cards: Iterable[Card]) -> int:
    """Add up the points of several captured cards.

    Args:
        cards: The captured cards.

    Returns:
        Their total card points, not counting the most-cards bonus or basras.
    """
    return sum(card_points(card) for card in cards)


@dataclass(frozen=True, slots=True)
class HandScore:
    """One player's score for one hand, with the breakdown.

    Attributes:
        card_count: How many cards the player captured.
        card_points: Points from jacks, aces, 2♣ and 10♦.
        basra_count: How many basras the player made.
        most_cards_points: The most-cards bonus won this hand (0 if not won).
    """

    card_count: int
    card_points: int
    basra_count: int
    most_cards_points: int

    @property
    def basra_points(self) -> int:
        """Points from basras."""
        return self.basra_count * BASRA_POINTS

    @property
    def total(self) -> int:
        """All points won in this hand."""
        return self.card_points + self.basra_points + self.most_cards_points


@dataclass(frozen=True, slots=True)
class HandResult:
    """The scores of both players for one finished hand.

    Attributes:
        scores: One ``HandScore`` per player, in seat order.
        carried_bonus: Most-cards points carried into the next hand (0 unless the
            card count was tied).
    """

    scores: tuple[HandScore, ...]
    carried_bonus: int


def score_hand(
    piles: Sequence[Sequence[Card]],
    basra_counts: Sequence[int],
    carried_bonus: int = 0,
) -> HandResult:
    """Score one finished hand.

    Args:
        piles: The captured cards of each player, in seat order.
        basra_counts: How many basras each player made, in seat order.
        carried_bonus: Most-cards points carried over from earlier tied hands.

    Returns:
        The scores of both players and the bonus to carry into the next hand.

    Raises:
        ValueError: If there are not exactly two piles and two basra counts.
    """
    if len(piles) != PLAYER_COUNT or len(basra_counts) != PLAYER_COUNT:
        raise ValueError("Basra scoring is defined for exactly two players")

    bonus: int = MOST_CARDS_BONUS + carried_bonus
    bonus_seat: int | None = _seat_with_most_cards(piles)
    scores: tuple[HandScore, ...] = tuple(
        HandScore(
            card_count=len(piles[seat]),
            card_points=cards_points(piles[seat]),
            basra_count=basra_counts[seat],
            most_cards_points=bonus if seat == bonus_seat else 0,
        )
        for seat in range(PLAYER_COUNT)
    )
    # A tie gives the bonus to nobody; it is added to the next hand's bonus instead.
    next_carried_bonus: int = bonus if bonus_seat is None else 0
    return HandResult(scores=scores, carried_bonus=next_carried_bonus)


def _seat_with_most_cards(piles: Sequence[Sequence[Card]]) -> int | None:
    """Return the seat that captured more cards, or ``None`` if the counts are tied."""
    first_count: int = len(piles[0])
    second_count: int = len(piles[1])
    if first_count == second_count:
        return None
    return 0 if first_count > second_count else 1
