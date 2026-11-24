"""How the bots judge a card: what it takes now, and what it may leave for the opponent.

Every rule comes from ``core``: the capture from ``find_capture``, card points from
``card_points``. This module only puts a number on the outcome, so the bots can compare
cards. The numbers are estimates for choosing, not scores.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from basra.core.capture import Capture, find_capture
from basra.core.cards import Card, full_deck
from basra.core.constants import BASRA_POINTS, MOST_CARDS_BONUS
from basra.core.scoring import card_points
from basra.core.view import PlayerView

CARD_WEIGHT: float = MOST_CARDS_BONUS / len(full_deck())
"""What one captured card is worth towards the most-cards bonus, spread over the deck."""


def table_after(capture: Capture, table: Sequence[Card]) -> tuple[Card, ...]:
    """The table once a card is played: without what it took, or with the card added.

    Args:
        capture: What the card does on this table.
        table: The table before the card is played.

    Returns:
        The table afterwards, oldest card first.
    """
    if not capture.captures_anything:
        return (*table, capture.card)
    return tuple(card for card in table if card not in capture.captured)


def gain(capture: Capture) -> float:
    """What a capture is worth to its player now.

    Args:
        capture: The capture.

    Returns:
        Card points and the basra bonus, plus a share of the most-cards bonus for every
        card won (the captured cards and the played card). Zero if nothing is taken.
    """
    if not capture.captures_anything:
        return 0.0
    won: tuple[Card, ...] = (*capture.captured, capture.card)
    points: float = sum(card_points(card) for card in won) + CARD_WEIGHT * len(won)
    return points + (BASRA_POINTS if capture.is_basra else 0)


def unseen_cards(view: PlayerView, also_seen: Iterable[Card] = ()) -> list[Card]:
    """The cards this player cannot see: the opponent's hand and the deck, mixed.

    Args:
        view: What the player sees now.
        also_seen: Cards the player remembers seeing played or taken earlier.

    Returns:
        Every card that is neither in the hand, nor on the table, nor remembered.
    """
    known: set[Card] = {*view.hand, *view.table_cards, *also_seen}
    return [card for card in full_deck() if card not in known]


def gives_basra(table: Sequence[Card], unseen: Iterable[Card]) -> bool:
    """True if some card the opponent might hold would make a basra on this table.

    Args:
        table: The table after our card.
        unseen: The cards the opponent might hold.

    Returns:
        Whether a basra is possible for the opponent.
    """
    return bool(table) and any(find_capture(card, table).is_basra for card in unseen)


def expected_reply(table: Sequence[Card], unseen: Sequence[Card], hand_size: int) -> float:
    """Estimate the best capture the opponent will find on this table.

    Each unseen card is in the opponent's hand with chance ``hand_size / len(unseen)``.
    The opponent plays their best card, so the estimate weighs each possible capture by
    the chance that it is the best one they hold: the values are sorted from best down,
    and the k-th counts only if the opponent holds it and none of the k-1 better ones.

    Args:
        table: The table after our card.
        unseen: The cards the opponent might hold.
        hand_size: How many cards the opponent holds.

    Returns:
        The expected value of the opponent's best reply.
    """
    if not unseen or hand_size == 0:
        return 0.0
    chance: float = min(1.0, hand_size / len(unseen))
    values: list[float] = sorted((gain(find_capture(card, table)) for card in unseen), reverse=True)
    expected: float = 0.0
    none_better: float = 1.0
    for value in values:
        expected += value * chance * none_better
        none_better *= 1 - chance
    return expected
