"""Tests for hand scoring."""

from __future__ import annotations

import pytest

from basra.core.cards import Card, full_deck
from basra.core.scoring import HandResult, card_points, cards_points, score_hand
from helpers import cards


def test_card_points_match_the_scoring_table() -> None:
    assert card_points(Card.parse("10d")) == 3
    assert card_points(Card.parse("2c")) == 2
    assert card_points(Card.parse("JS")) == 1
    assert card_points(Card.parse("AH")) == 1
    assert card_points(Card.parse("10c")) == 0
    assert card_points(Card.parse("2d")) == 0


def test_whole_deck_is_worth_13_card_points() -> None:
    # 4 jacks + 4 aces + 2♣ (2) + 10♦ (3)
    assert cards_points(full_deck()) == 13


def test_most_cards_wins_thirty_and_each_basra_ten() -> None:
    deck: list[Card] = full_deck()
    result: HandResult = score_hand([deck[:30], deck[30:]], [1, 2])
    first, second = result.scores
    assert first.most_cards_points == 30
    assert second.most_cards_points == 0
    assert first.basra_points == 10
    assert second.basra_points == 20
    assert first.total == first.card_points + 10 + 30
    assert result.carried_bonus == 0


def test_tied_cards_carry_the_bonus_and_it_grows_with_each_tie() -> None:
    deck: list[Card] = full_deck()
    tied: HandResult = score_hand([deck[:26], deck[26:]], [0, 0])
    assert all(score.most_cards_points == 0 for score in tied.scores)
    assert tied.carried_bonus == 30

    tied_again: HandResult = score_hand([deck[:26], deck[26:]], [0, 0], carried_bonus=30)
    assert tied_again.carried_bonus == 60

    won: HandResult = score_hand([deck[:27], deck[27:]], [0, 0], carried_bonus=30)
    assert won.scores[0].most_cards_points == 60
    assert won.carried_bonus == 0


def test_hand_card_points_add_up_the_captured_pile() -> None:
    result: HandResult = score_hand([cards("10d 2c JS"), cards("5h")], [0, 0])
    assert result.scores[0].card_points == 6


def test_scoring_needs_exactly_two_players() -> None:
    with pytest.raises(ValueError, match="two players"):
        score_hand([cards("5h")], [0])
