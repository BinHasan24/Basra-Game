"""Tests for the AI player's prompt and the check of the model's answer."""

from __future__ import annotations

import pytest

from basra.bots.ai_prompt import (
    REASON_LENGTH,
    SYSTEM_PROMPT,
    ReplyError,
    card_code,
    describe_card,
    describe_position,
    parse_reply,
)
from basra.core.cards import Card, full_deck
from basra.core.constants import BASRA_POINTS, MOST_CARDS_BONUS
from basra.core.view import PlayerView
from helpers import cards


def position(hand: str, table: str, seat: int = 0) -> PlayerView:
    return PlayerView(
        seat=seat,
        hand=tuple(cards(hand)),
        table_cards=tuple(cards(table)),
        scores=(34, 51),
        deck_size=24,
        opponent_card_count=3,
        round_number=2,
        hand_number=3,
    )


def test_every_card_code_reads_back_as_the_same_card() -> None:
    for card in full_deck():
        assert Card.parse(card_code(card)) == card
    assert card_code(Card.parse("10d")) == "10D"
    assert card_code(Card.parse("qs")) == "QS"


def test_the_rules_carry_the_numbers_of_the_game() -> None:
    assert f"worth {BASRA_POINTS} points" in SYSTEM_PROMPT
    assert f"most cards {MOST_CARDS_BONUS}" in SYSTEM_PROMPT
    assert '{"card": "<a card from your hand>"' in SYSTEM_PROMPT


def test_a_capture_is_described_as_the_game_works_it_out() -> None:
    # 10 takes 4 + 6 (README's sums rule) and leaves the queen.
    line: str = describe_card(Card.parse("10H"), cards("4S 6H QD"))
    assert line == ("10H: captures 4S 6H. Your pile gains 3 cards worth 0 points. Table after: QD.")


def test_a_basra_and_its_points_are_named() -> None:
    line: str = describe_card(Card.parse("5C"), cards("5D"))
    assert f"This is a basra ({BASRA_POINTS} points)" in line
    assert f"worth {BASRA_POINTS} points" in line


def test_a_card_that_takes_nothing_stays_on_the_table() -> None:
    line: str = describe_card(Card.parse("KS"), cards("4S"))
    assert line == "KS: captures nothing and stays on the table. Table after: 4S KS."


def test_the_jack_takes_the_table_and_counts_its_point() -> None:
    line: str = describe_card(Card.parse("JC"), cards("4S QD"))
    assert "captures 4S QD." in line
    assert "worth 1 point." in line
    assert "basra" not in line


def test_the_position_tells_the_scores_from_the_players_side() -> None:
    text: str = describe_position(position("10H KS", "4S 6H QD", seat=1), cards("2C 9D"), 101)
    assert "Scores: you 51, opponent 34." in text
    assert "played to 101 points" in text
    assert "Hand 3, round 2 of 6." in text
    assert "Cards already played this hand: 2C 9D." in text
    assert "Table, oldest first: 4S 6H QD." in text
    assert "- 10H: captures 4S 6H." in text
    assert "- KS: captures nothing" in text


def test_an_empty_table_and_no_cards_seen_are_written_as_none() -> None:
    text: str = describe_position(position("AS", ""), (), 51)
    assert "Table, oldest first: none." in text
    assert "Cards already played this hand: none." in text


@pytest.mark.parametrize(
    "reply",
    [
        '{"card": "10H", "reason": "Take the six and the four."}',
        '```json\n{"card": "10h", "reason": "Take the six and the four."}\n```',
        'I would play this.\n{"card": "10♥", "reason": "Take the six and the four."}',
    ],
)
def test_a_valid_answer_is_read_even_inside_other_text(reply: str) -> None:
    choice = parse_reply(reply, cards("10H KS"))
    assert choice.card == Card.parse("10H")
    assert choice.reason == "Take the six and the four."


def test_a_long_reason_is_cut_and_a_missing_one_is_empty() -> None:
    long_reply: str = '{"card": "KS", "reason": "' + "x" * 500 + '"}'
    assert len(parse_reply(long_reply, cards("KS")).reason) == REASON_LENGTH
    assert parse_reply('{"card": "KS"}', cards("KS")).reason == ""


@pytest.mark.parametrize(
    ("reply", "problem"),
    [
        ("I play the king.", "no JSON object"),
        ('{"card": "KS",}', "not valid JSON"),
        ('{"play": "KS"}', 'no "card" text'),
        ('{"card": 12}', 'no "card" text'),
        ('{"card": "the king"}', "not a card"),
        ('{"card": "QH"}', "QH is not in the hand"),
    ],
)
def test_an_answer_without_a_card_from_the_hand_is_refused(reply: str, problem: str) -> None:
    with pytest.raises(ReplyError, match=problem):
        parse_reply(reply, cards("10H KS"))
