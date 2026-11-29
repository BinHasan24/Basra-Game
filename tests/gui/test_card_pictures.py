"""Tests that every card picture and its licence are installed with the game."""

from __future__ import annotations

from importlib.resources import files
from importlib.resources.abc import Traversable

import pytest

from basra.core.cards import Card, full_deck
from basra.gui.cards import BACK_FILE, card_file_name

CARDS: Traversable = files("basra.assets") / "cards"


def test_card_file_names_are_the_rank_and_the_suit_letter() -> None:
    assert card_file_name(Card.parse("10h")) == "10H.png"
    assert card_file_name(Card.parse("As")) == "AS.png"


def test_every_card_has_its_own_file_name() -> None:
    names: set[str] = {card_file_name(card) for card in full_deck()}
    assert len(names) == 52
    assert BACK_FILE not in names


@pytest.mark.parametrize("card", full_deck(), ids=str)
def test_every_card_has_a_picture(card: Card) -> None:
    assert (CARDS / card_file_name(card)).is_file()


@pytest.mark.parametrize("name", [BACK_FILE, "CREDITS.txt", "LGPL-3.0.txt", "GPL-3.0.txt"])
def test_the_back_and_the_licence_texts_are_installed(name: str) -> None:
    assert (CARDS / name).is_file()
