"""Tests for how the bots value a card."""

from __future__ import annotations

import pytest

from basra.bots.judgement import (
    CARD_WEIGHT,
    expected_reply,
    gain,
    gives_basra,
    table_after,
    unseen_cards,
)
from basra.core.capture import find_capture
from basra.core.cards import Card
from basra.core.view import PlayerView
from helpers import cards


def test_a_card_that_takes_nothing_joins_the_table_and_gains_nothing() -> None:
    capture = find_capture(Card.parse("5s"), cards("8h 9d"))
    assert table_after(capture, cards("8h 9d")) == tuple(cards("8h 9d 5s"))
    assert gain(capture) == 0


def test_a_capture_removes_what_it_takes_and_counts_points_and_cards() -> None:
    capture = find_capture(Card.parse("10s"), cards("10d 4h 5c"))
    assert table_after(capture, cards("10d 4h 5c")) == tuple(cards("4h 5c"))
    assert gain(capture) == pytest.approx(3 + 2 * CARD_WEIGHT)


def test_a_basra_adds_ten() -> None:
    capture = find_capture(Card.parse("9s"), cards("4h 5d"))
    assert gain(capture) == pytest.approx(10 + 3 * CARD_WEIGHT)


def test_unseen_cards_leave_out_the_hand_the_table_and_the_remembered() -> None:
    seen_view = PlayerView(0, tuple(cards("As")), tuple(cards("2h")), (0, 0), 0, 4, 1, 1)
    unseen: list[Card] = unseen_cards(seen_view, cards("3c"))
    assert len(unseen) == 49
    assert not {*cards("As 2h 3c")} & set(unseen)


def test_gives_basra_needs_a_card_that_clears_the_table() -> None:
    assert gives_basra(cards("2d 5c"), cards("7h"))
    assert not gives_basra(cards("2d 5c"), cards("8h Qs"))
    assert not gives_basra((), cards("7h"))


def test_the_expected_reply_grows_with_the_opponents_hand() -> None:
    table = cards("2d 5c")
    unseen = cards("7h 3s Kd Qc")
    small: float = expected_reply(table, unseen, 1)
    large: float = expected_reply(table, unseen, 4)
    assert 0 < small < large
    assert large == pytest.approx(max(gain(find_capture(card, table)) for card in unseen))
    assert expected_reply(table, [], 4) == 0
