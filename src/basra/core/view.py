"""What one player is allowed to see of the game.

The GUI and the bots only ever receive a ``PlayerView``, never the game itself.
That way they cannot see the opponent's hand or change the game by accident:
the only way to act is ``BasraGame.play_card``.
"""

from __future__ import annotations

from dataclasses import dataclass

from basra.core.cards import Card


@dataclass(frozen=True, slots=True)
class PlayerView:
    """A frozen snapshot of the game as seen by one player.

    It holds the player's own hand but never the opponent's: only how many cards
    the opponent holds.

    Attributes:
        seat: This player's seat, 0 or 1.
        hand: This player's cards.
        table_cards: The cards on the table, oldest first.
        scores: Both players' game totals, in seat order.
        deck_size: How many cards are left in the draw pile.
        opponent_card_count: How many cards the opponent holds.
        round_number: The round within the current hand, from 1 to 6.
        hand_number: The current hand, starting from 1.
    """

    seat: int
    hand: tuple[Card, ...]
    table_cards: tuple[Card, ...]
    scores: tuple[int, ...]
    deck_size: int
    opponent_card_count: int
    round_number: int
    hand_number: int
