"""The words shown to the players, built from the engine's results.

The GUI draws these strings; it never builds sentences about the game itself. Card names
are written in words ("Eight of Diamonds") because they are read aloud in the tutorial and
shown under the cards when the player turns that setting on.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from basra.core.capture import Capture
from basra.core.cards import Card, Rank
from basra.core.constants import BASRA_POINTS, WINNING_SCORE
from basra.core.scoring import HandScore
from basra.play.settings import Settings

if TYPE_CHECKING:  # play.history imports play.match, which imports this module
    from basra.play.history import MatchRecord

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


type PreviewPart = tuple[str, int | None]
"""A piece of the preview sentence and the capture group it names, or ``None``."""


def preview_parts(capture: Capture) -> list[PreviewPart]:
    """Say what a card would do if it were played now, in pieces the GUI can colour.

    Args:
        capture: What ``find_capture`` returned for the card.

    Returns:
        The sentence in pieces. Each piece that names a group of the capture carries that
        group's position in ``capture.groups``, so the GUI can give it the group's colour;
        the other pieces carry ``None``. Joined, they read for example
        ``"Eight of Diamonds takes 8 and 3 + 5"``. A sweep takes "the whole table" (group 0);
        a card that takes nothing stays on the table. A basra adds ``". Basra!"``.
    """
    played: str = card_name(capture.card)
    if not capture.captures_anything:
        return [(f"{played} stays on the table", None)]
    parts: list[PreviewPart] = [(f"{played} takes ", None)]
    if capture.card.is_jack or capture.card.is_seven_of_diamonds:
        parts.append(("the whole table", 0))
    else:
        for position, group in enumerate(capture.groups):
            if position:
                parts.append((" and ", None))
            parts.append((" + ".join(str(card.rank) for card in group), position))
    if capture.is_basra:
        parts.append((". Basra!", None))
    return parts


def preview_line(capture: Capture) -> str:
    """Say what a card would do if it were played now, as one string.

    Args:
        capture: What ``find_capture`` returned for the card.

    Returns:
        The pieces of ``preview_parts`` joined, e.g. ``"Eight of Diamonds takes 8 and 3 + 5"``.
    """
    return "".join(text for text, _ in preview_parts(capture))


def _join_names(cards: Sequence[Card]) -> str:
    """Name cards in a sentence: "A", "A and B", "A, B and C"."""
    names: list[str] = [card_name(card) for card in cards]
    if len(names) == 1:
        return names[0]
    return f"{', '.join(names[:-1])} and {names[-1]}"


def move_line(player_name: str, capture: Capture) -> str:
    """Say what a player just did, for the last-move line.

    Args:
        player_name: Who played.
        capture: What the played card did.

    Returns:
        For example ``"Sara played Eight of Spades and took Two of Hearts."``. A jack or
        the 7 of diamonds takes "the whole table"; a basra adds ``" Basra!"``.
    """
    played: str = f"{player_name} played {card_name(capture.card)}"
    if not capture.captures_anything:
        return f"{played} to the table."
    if capture.card.is_jack or capture.card.is_seven_of_diamonds:
        text: str = f"{played} and took the whole table."
    else:
        text = f"{played} and took {_join_names(capture.captured)}."
    return f"{text} Basra!" if capture.is_basra else text


def turn_title(player_name: str) -> str:
    """Return the heading of a player's turn, e.g. ``"Sara's turn"``."""
    return f"{player_name}'s turn"


def reveal_line(player_name: str) -> str:
    """Ask the next player to turn their cards over, once the computer is theirs.

    Args:
        player_name: Who plays next.

    Returns:
        The message on the plate above their face-down cards.
    """
    return f"{player_name}, click your cards or press Space to turn them over"


def thinking_line(player_name: str) -> str:
    """Say that a computer player is about to play, e.g. ``"Hard computer is choosing..."``."""
    return f"{player_name} is choosing a card..."


def leftover_line(player_name: str, card_count: int) -> str:
    """Say who received the cards left on the table at the end of a hand.

    Args:
        player_name: The last player who captured.
        card_count: How many cards were left.

    Returns:
        For example ``"Hussein takes the 3 cards left on the table."``.
    """
    cards: str = "card" if card_count == 1 else "cards"
    return f"{player_name} takes the {card_count} {cards} left on the table."


SCORE_HEADINGS: tuple[str, ...] = ("Cards", "Card points", "Basras", "Most cards", "This hand")
"""Column headings of the hand summary, in the order of ``score_cells``."""


def score_cells(score: HandScore) -> tuple[str, ...]:
    """Return one player's hand score as the cells of the summary table.

    Args:
        score: The player's score for the hand.

    Returns:
        The values under ``SCORE_HEADINGS``; basras show their count and their points.
    """
    return (
        str(score.card_count),
        str(score.card_points),
        f"{score.basra_count} ({score.basra_points})",
        str(score.most_cards_points),
        str(score.total),
    )


def carried_bonus_line(points: int) -> str:
    """Explain the most-cards points carried to the next hand after a tie on cards."""
    return f"Tied on cards: {points} points carry over to the next hand."


def winner_line(player_name: str) -> str:
    """Return the heading of the last screen, e.g. ``"Hussein wins!"``."""
    return f"{player_name} wins!"


QUICK_RULES: tuple[str, ...] = (
    "Choose one card. Point at it to preview the capture, then click to play.",
    "Number cards take matching ranks and groups adding up to their value.",
    "Queens and kings take their own rank. Jacks and the seven of diamonds sweep.",
    f"Clear the table for a {BASRA_POINTS}-point basra. A jack never earns this bonus.",
    "The seven of diamonds earns it only on number cards totalling at most ten.",
    f"After six deals the piles are scored. The target is {WINNING_SCORE} unless you change it.",
    "F11 switches full screen. P pauses a match. N toggles English card names.",
)
"""The "How to play" panel, one line each; README.md has the full rules. The tests check that
the numbers written here agree with ``core.constants``."""
DISCARD_NOTE: str = "Current match progress will be discarded."
"""Under the questions before restarting or leaving a match."""


def options_lines(settings: Settings) -> tuple[str, ...]:
    """The Options panel's text: what each of its buttons changes is set to now.

    Args:
        settings: The current settings.

    Returns:
        One line per option, for example ``("Tray: Copper", "Sound: off")``.
    """
    return f"Tray: {settings.tray.value}", f"Sound: {'on' if settings.sound else 'off'}"


EMPTY_HISTORY: str = "Completed matches will appear here."
"""The History panel before the first match is finished."""


def history_line(record: MatchRecord) -> str:
    """One finished match on the History panel.

    Args:
        record: The match.

    Returns:
        For example ``"2026-11-30 14:05   Ali (Person)  101 - 64  Sara (Hard)   Winner: Ali"``.
    """
    first, second = record.names
    left_kind, right_kind = record.kinds
    left, right = record.scores
    played: str = record.played.strftime("%Y-%m-%d %H:%M")
    return (
        f"{played}   {first} ({left_kind})  {left} - {right}  {second} ({right_kind})   "
        f"Winner: {record.winner}"
    )


def history_error_line(error: Exception) -> str:
    """Say on the History panel that the scorebook cannot be read, and why."""
    return f"Cannot open scorebook: {error}"
