"""Playing cards and the deck.

This module knows nothing about the rules of Basra beyond what a card *is*:
its rank, its suit and, for number cards, the value used when adding up.
"""

from __future__ import annotations

import random
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum


class Suit(Enum):
    """The four French suits. The value is the symbol used for display."""

    SPADES = "♠"
    HEARTS = "♥"
    DIAMONDS = "♦"
    CLUBS = "♣"

    def __str__(self) -> str:
        """Return the suit symbol, e.g. ``"♦"``."""
        return self.value


class Rank(Enum):
    """The thirteen ranks of a standard deck.

    The value is the short label used for display (``"A"``, ``"7"``, ``"Q"``...).
    """

    ACE = "A"
    TWO = "2"
    THREE = "3"
    FOUR = "4"
    FIVE = "5"
    SIX = "6"
    SEVEN = "7"
    EIGHT = "8"
    NINE = "9"
    TEN = "10"
    JACK = "J"
    QUEEN = "Q"
    KING = "K"

    @property
    def number_value(self) -> int | None:
        """The value used when adding up: 1 for an ace, 2-10 for the number cards.

        Jacks, queens and kings have no number value and return ``None``.
        """
        return _NUMBER_VALUES.get(self)

    @property
    def is_number(self) -> bool:
        """True for the ace and the cards 2 to 10."""
        return self in _NUMBER_VALUES

    def __str__(self) -> str:
        """Return the rank label, e.g. ``"10"`` or ``"Q"``."""
        return self.value


_NUMBER_VALUES: dict[Rank, int] = {
    Rank.ACE: 1,
    Rank.TWO: 2,
    Rank.THREE: 3,
    Rank.FOUR: 4,
    Rank.FIVE: 5,
    Rank.SIX: 6,
    Rank.SEVEN: 7,
    Rank.EIGHT: 8,
    Rank.NINE: 9,
    Rank.TEN: 10,
}


@dataclass(frozen=True, slots=True)
class Card:
    """An immutable playing card.

    Attributes:
        rank: The rank of the card.
        suit: The suit of the card.
    """

    rank: Rank
    suit: Suit

    @property
    def number_value(self) -> int | None:
        """The value used when adding up, or ``None`` for jacks, queens and kings."""
        return self.rank.number_value

    @property
    def is_number(self) -> bool:
        """True for the ace and the cards 2 to 10."""
        return self.rank.is_number

    @property
    def is_jack(self) -> bool:
        """True for any jack."""
        return self.rank is Rank.JACK

    @property
    def is_seven_of_diamonds(self) -> bool:
        """True only for the seven of diamonds, which has special capture powers."""
        return self.rank is Rank.SEVEN and self.suit is Suit.DIAMONDS

    @classmethod
    def parse(cls, text: str) -> Card:
        """Build a card from short text such as ``"7♦"``, ``"10c"`` or ``"QS"``.

        The suit may be given as its symbol or as one letter: ``s``, ``h``, ``d``, ``c``.
        Upper and lower case are both accepted.

        Args:
            text: The rank followed by the suit.

        Returns:
            The card.

        Raises:
            ValueError: If the text is not a valid card.
        """
        cleaned: str = text.strip().upper()
        rank_text: str = cleaned[:-1]  # everything before the last character
        suit_text: str = cleaned[-1:]  # the last character
        if not rank_text:
            raise ValueError(f"Not a card: {text!r}")
        suit: Suit | None = _SUIT_LETTERS.get(suit_text) or _SUIT_SYMBOLS.get(suit_text)
        if suit is None:
            raise ValueError(f"Unknown suit in {text!r}")
        try:
            rank: Rank = Rank(rank_text)
        except ValueError:
            raise ValueError(f"Unknown rank in {text!r}") from None
        return cls(rank, suit)

    def __str__(self) -> str:
        """Return the card as short text, e.g. ``"10♦"``."""
        return f"{self.rank}{self.suit}"


_SUIT_LETTERS: dict[str, Suit] = {
    "S": Suit.SPADES,
    "H": Suit.HEARTS,
    "D": Suit.DIAMONDS,
    "C": Suit.CLUBS,
}
_SUIT_SYMBOLS: dict[str, Suit] = {suit.value: suit for suit in Suit}

SEVEN_OF_DIAMONDS: Card = Card(Rank.SEVEN, Suit.DIAMONDS)
TWO_OF_CLUBS: Card = Card(Rank.TWO, Suit.CLUBS)
TEN_OF_DIAMONDS: Card = Card(Rank.TEN, Suit.DIAMONDS)


def cards_text(cards: Iterable[Card]) -> str:
    """Write cards as short text separated by spaces, e.g. ``"10♦ 4♣ Q♠"``.

    Args:
        cards: The cards to write.

    Returns:
        The text, or an empty string if there are no cards.
    """
    return " ".join(str(card) for card in cards)


def full_deck() -> list[Card]:
    """Build a standard deck.

    Returns:
        The 52 cards, in a fixed order (suit by suit, ace to king).
    """
    return [Card(rank, suit) for suit in Suit for rank in Rank]


class Deck:
    """The draw pile. The top of the deck is the end of the internal list.

    Args:
        cards: The cards to start with, top card last. Defaults to a full 52-card deck.
        rng: Random generator used for shuffling. Pass a seeded ``random.Random``
            to get the same game every time (useful for tests and replays).
    """

    def __init__(self, cards: list[Card] | None = None, rng: random.Random | None = None) -> None:
        self._cards: list[Card] = list(cards) if cards is not None else full_deck()
        self._rng: random.Random = rng if rng is not None else random.Random()

    def shuffle(self) -> None:
        """Shuffle the deck in place."""
        self._rng.shuffle(self._cards)

    def draw(self) -> Card:
        """Remove and return the top card.

        Returns:
            The card that was on top.

        Raises:
            IndexError: If the deck is empty.
        """
        if not self._cards:
            raise IndexError("Cannot draw from an empty deck")
        return self._cards.pop()

    def draw_many(self, count: int) -> list[Card]:
        """Remove cards from the top of the deck.

        Args:
            count: How many cards to draw.

        Returns:
            The cards, in the order drawn.

        Raises:
            IndexError: If the deck has fewer than ``count`` cards.
        """
        return [self.draw() for _ in range(count)]

    def insert_middle(self, card: Card) -> None:
        """Put a card back into the middle of the deck.

        Args:
            card: The card to put back.
        """
        self._cards.insert(len(self._cards) // 2, card)

    def __len__(self) -> int:
        """Return how many cards are left."""
        return len(self._cards)

    def __bool__(self) -> bool:
        """Return True while cards are left."""
        return bool(self._cards)
