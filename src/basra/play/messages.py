"""The words shown to the players, built from the engine's results.

The GUI draws these strings; it never builds sentences about the game itself. Card names
are written in words ("Eight of Diamonds") because they are read aloud in the tutorial and
shown under the cards when the player turns that setting on.
"""

from __future__ import annotations

from basra.core.capture import Capture
from basra.core.cards import Card, Rank

_RANK_NAMES: dict[Rank, str] = {
    Rank.ACE: "Ace",
    Rank.TWO: "Two",
    Rank.THREE: "Three",
    Rank.FOUR: "Four",
    Rank.FIVE: "Five",
    Rank.SIX: "Six",
    Rank.SEVEN: "Seven",
    Rank.EIGHT: "Eight",
    Rank.NINE: "Nine",
    Rank.TEN: "Ten",
    Rank.JACK: "Jack",
    Rank.QUEEN: "Queen",
    Rank.KING: "King",
}


def card_name_lines(card: Card) -> tuple[str, str]:
    """Return a card's English name on two short lines, to fit under a card.

    Args:
        card: The card to name.

    Returns:
        The rank and the suit, for example ``("Eight", "of Diamonds")``.
    """
    return _RANK_NAMES[card.rank], f"of {card.suit.name.title()}"


def card_name(card: Card) -> str:
    """Return a card's English name on one line.

    Args:
        card: The card to name.

    Returns:
        For example ``"Eight of Diamonds"``.
    """
    return " ".join(card_name_lines(card))


def preview_line(capture: Capture) -> str:
    """Say what a card would do if it were played now.

    Args:
        capture: What ``find_capture`` returned for the card.

    Returns:
        For example ``"Eight of Diamonds takes 8 and 3 + 5"``. A sweep says it takes the
        whole table; a card that takes nothing says it stays on the table. A basra adds
        ``" Basra!"``.
    """
    played: str = card_name(capture.card)
    if not capture.captures_anything:
        return f"{played} stays on the table"
    if capture.card.is_jack or capture.card.is_seven_of_diamonds:
        text: str = f"{played} takes the whole table"
    else:
        parts: list[str] = [
            " + ".join(str(card.rank) for card in group) for group in capture.groups
        ]
        text = f"{played} takes {' and '.join(parts)}"
    return f"{text}. Basra!" if capture.is_basra else text
