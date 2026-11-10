"""A player at the Basra table: their hand, their captured pile and their score."""

from __future__ import annotations

from collections.abc import Iterable

from basra.core.cards import Card


class Player:
    """One of the two players.

    The hand and the pile are kept private. Read them through ``hand`` and ``pile``,
    which return tuples, and change them only through the methods below.

    Args:
        name: The name shown in the interface.
    """

    def __init__(self, name: str) -> None:
        self._name: str = name
        self._hand: list[Card] = []
        self._pile: list[Card] = []
        self._basra_count: int = 0
        self._score: int = 0

    @property
    def name(self) -> str:
        """The name shown in the interface."""
        return self._name

    @property
    def hand(self) -> tuple[Card, ...]:
        """The cards the player holds."""
        return tuple(self._hand)

    @property
    def pile(self) -> tuple[Card, ...]:
        """The cards the player has captured in the current hand."""
        return tuple(self._pile)

    @property
    def basra_count(self) -> int:
        """How many basras the player has made in the current hand."""
        return self._basra_count

    @property
    def score(self) -> int:
        """The player's total score in the game so far."""
        return self._score

    def has_card(self, card: Card) -> bool:
        """True if the card is in the player's hand."""
        return card in self._hand

    def receive(self, cards: Iterable[Card]) -> None:
        """Add dealt cards to the hand."""
        self._hand.extend(cards)

    def remove_from_hand(self, card: Card) -> None:
        """Take a card out of the hand to play it.

        Raises:
            ValueError: If the player does not hold the card.
        """
        if card not in self._hand:
            raise ValueError(f"{self._name} does not hold {card}")
        self._hand.remove(card)

    def collect(self, cards: Iterable[Card]) -> None:
        """Add captured cards to the pile."""
        self._pile.extend(cards)

    def add_basra(self) -> None:
        """Record one basra."""
        self._basra_count += 1

    def add_score(self, points: int) -> None:
        """Add points to the game total."""
        self._score += points

    def reset_for_new_hand(self) -> None:
        """Empty the hand and the pile and clear the basras. The score is kept."""
        self._hand.clear()
        self._pile.clear()
        self._basra_count = 0

    def __repr__(self) -> str:
        return f"Player({self._name!r}, score={self._score})"
