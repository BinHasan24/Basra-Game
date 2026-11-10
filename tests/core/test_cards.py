"""Tests for cards and the deck."""

from __future__ import annotations

import pytest

from basra.core.cards import Card, Deck, Rank, Suit, full_deck


def test_full_deck_has_52_different_cards() -> None:
    deck: list[Card] = full_deck()
    assert len(deck) == 52
    assert len(set(deck)) == 52


@pytest.mark.parametrize(
    ("rank", "value"),
    [
        (Rank.ACE, 1),
        (Rank.SEVEN, 7),
        (Rank.TEN, 10),
        (Rank.JACK, None),
        (Rank.QUEEN, None),
        (Rank.KING, None),
    ],
)
def test_ace_to_ten_count_their_number_and_face_cards_count_nothing(
    rank: Rank, value: int | None
) -> None:
    assert rank.number_value == value
    assert rank.is_number == (value is not None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("7♦", Card(Rank.SEVEN, Suit.DIAMONDS)),
        ("10c", Card(Rank.TEN, Suit.CLUBS)),
        ("qs", Card(Rank.QUEEN, Suit.SPADES)),
        ("AH", Card(Rank.ACE, Suit.HEARTS)),
    ],
)
def test_parse_accepts_suit_symbols_and_letters_in_any_case(text: str, expected: Card) -> None:
    assert Card.parse(text) == expected


@pytest.mark.parametrize("text", ["", "7", "1h", "11s", "7x"])
def test_parse_rejects_text_that_is_not_a_card(text: str) -> None:
    with pytest.raises(ValueError, match=r"card|rank|suit"):
        Card.parse(text)


def test_card_is_written_as_rank_then_suit() -> None:
    assert str(Card(Rank.TEN, Suit.DIAMONDS)) == "10♦"


def test_seven_of_diamonds_and_jacks_are_recognised() -> None:
    assert Card.parse("7d").is_seven_of_diamonds
    assert not Card.parse("7h").is_seven_of_diamonds
    assert Card.parse("JS").is_jack


def test_deck_draws_from_the_top() -> None:
    deck: Deck = Deck(cards=[Card.parse("2c"), Card.parse("3c")])
    assert deck.draw() == Card.parse("3c")
    assert len(deck) == 1


def test_card_put_back_lands_in_the_middle_of_the_deck() -> None:
    deck: Deck = Deck(cards=[Card.parse("2c"), Card.parse("3c")])
    deck.insert_middle(Card.parse("JS"))
    assert deck.draw_many(3) == [Card.parse("3c"), Card.parse("JS"), Card.parse("2c")]


def test_drawing_from_an_empty_deck_fails() -> None:
    deck: Deck = Deck(cards=[])
    assert not deck
    with pytest.raises(IndexError):
        deck.draw()
