"""Tests for hand scoring."""

from __future__ import annotations

from basra.core.cards import Card, full_deck
from basra.core.scoring import HandResult, HandScorer, card_points, cards_points
from conftest import cards


def test_card_points() -> None:
    assert card_points(Card.parse("10d")) == 3
    assert card_points(Card.parse("2c")) == 2
    assert card_points(Card.parse("JS")) == 1
    assert card_points(Card.parse("AH")) == 1
    assert card_points(Card.parse("10c")) == 0
    assert card_points(Card.parse("2d")) == 0


def test_whole_deck_is_worth_13_card_points() -> None:
    # 4 jacks + 4 aces + 2♣ (2) + 10♦ (3)
    assert cards_points(full_deck()) == 13


def test_most_cards_and_basras() -> None:
    deck: list[Card] = full_deck()
    result: HandResult = HandScorer().score([deck[:30], deck[30:]], [1, 2])
    first, second = result.scores
    assert first.most_cards_points == 30
    assert second.most_cards_points == 0
    assert first.basra_points == 10
    assert second.basra_points == 20
    assert first.total == first.card_points + 10 + 30
    assert result.carried_bonus == 0


def test_tie_carries_the_bonus_and_it_grows() -> None:
    deck: list[Card] = full_deck()
    scorer: HandScorer = HandScorer()
    tied: HandResult = scorer.score([deck[:26], deck[26:]], [0, 0])
    assert all(score.most_cards_points == 0 for score in tied.scores)
    assert tied.carried_bonus == 30

    tied_again: HandResult = scorer.score([deck[:26], deck[26:]], [0, 0], carried_bonus=30)
    assert tied_again.carried_bonus == 60

    won: HandResult = scorer.score([deck[:27], deck[27:]], [0, 0], carried_bonus=30)
    assert won.scores[0].most_cards_points == 60
    assert won.carried_bonus == 0


def test_card_points_counted_from_pile() -> None:
    result: HandResult = HandScorer().score([cards("10d 2c JS"), cards("5h")], [0, 0])
    assert result.scores[0].card_points == 6
