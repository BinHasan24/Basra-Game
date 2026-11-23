"""Tests for the words shown to the players."""

from __future__ import annotations

import pytest

from basra.core.capture import find_capture
from basra.core.cards import Card, full_deck
from basra.play.messages import card_name, card_name_lines, preview_line
from helpers import cards


def preview(card: str, table: str) -> str:
    """Return the preview line for ``card`` played onto ``table``."""
    return preview_line(find_capture(Card.parse(card), cards(table)))


@pytest.mark.parametrize(
    ("text", "expected"),
    [("8d", "Eight of Diamonds"), ("Qh", "Queen of Hearts"), ("Ac", "Ace of Clubs")],
)
def test_card_name_is_the_rank_and_suit_in_words(text: str, expected: str) -> None:
    assert card_name(Card.parse(text)) == expected


def test_card_name_lines_split_rank_and_suit() -> None:
    assert card_name_lines(Card.parse("10s")) == ("Ten", "of Spades")


def test_every_card_has_its_own_name() -> None:
    assert len({card_name(card) for card in full_deck()}) == 52


def test_preview_spells_the_match_and_the_sum() -> None:
    assert preview("8d", "3h 8c 5d 7s KH") == "Eight of Diamonds takes 3 + 5 and 8"


def test_preview_of_a_card_that_takes_nothing() -> None:
    assert preview("5s", "8h 9d") == "Five of Spades stays on the table"


@pytest.mark.parametrize("card", ["JS", "7d"])
def test_preview_of_a_sweep_says_the_whole_table(card: str) -> None:
    assert preview(card, "5h KC 9d").startswith(f"{card_name(Card.parse(card))} takes the whole")


def test_preview_announces_a_basra() -> None:
    assert preview("9c", "9s 5d 3s Ac") == "Nine of Clubs takes 9 and 5 + 3 + A. Basra!"


def test_preview_of_a_jack_sweep_is_never_a_basra() -> None:
    assert not preview("JS", "5h").endswith("Basra!")
