"""Tests for the words shown to the players."""

from __future__ import annotations

import pytest

from basra.core.capture import find_capture
from basra.core.cards import Card, full_deck
from basra.core.scoring import HandScore
from basra.play.messages import (
    SCORE_HEADINGS,
    card_name,
    card_name_lines,
    carried_bonus_line,
    leftover_line,
    move_line,
    preview_line,
    preview_parts,
    reveal_line,
    score_cells,
    thinking_line,
    turn_title,
    winner_line,
)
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


def move(name: str, card: str, table: str) -> str:
    """Return the last-move line for ``card`` played onto ``table`` by ``name``."""
    return move_line(name, find_capture(Card.parse(card), cards(table)))


def test_a_card_that_takes_nothing_goes_to_the_table() -> None:
    assert move("Sara", "8s", "2h 3d") == "Sara played Eight of Spades to the table."


def test_a_capture_names_every_card_taken() -> None:
    assert move("Sara", "10d", "2h Qd 10s 8s") == (
        "Sara played Ten of Diamonds and took Two of Hearts, Ten of Spades and Eight of Spades."
    )


def test_a_jack_takes_the_whole_table() -> None:
    assert (
        move("Hussein", "Jc", "5h Kd") == "Hussein played Jack of Clubs and took the whole table."
    )


def test_a_basra_is_announced() -> None:
    assert move("Hussein", "9s", "4h 5d").endswith(" Basra!")


def test_a_capture_of_one_card_names_it_alone() -> None:
    assert move("Sara", "5s", "5h 8c") == "Sara played Five of Spades and took Five of Hearts."


def test_the_turn_reveal_and_winner_lines_name_the_player() -> None:
    assert turn_title("Sara") == "Sara's turn"
    assert reveal_line("Sara").startswith("Sara, click your cards")
    assert winner_line("Hussein") == "Hussein wins!"


@pytest.mark.parametrize(("count", "expected"), [(1, "the 1 card left"), (3, "the 3 cards left")])
def test_the_leftover_line_counts_the_cards(count: int, expected: str) -> None:
    assert expected in leftover_line("Hussein", count)


def test_score_cells_follow_the_headings() -> None:
    score: HandScore = HandScore(card_count=27, card_points=6, basra_count=2, most_cards_points=3)
    cells: tuple[str, ...] = score_cells(score)
    assert len(cells) == len(SCORE_HEADINGS)
    assert cells == ("27", "6", "2 (20)", "3", "29")


def test_the_carried_bonus_line_gives_the_points() -> None:
    assert "3 points carry over" in carried_bonus_line(3)


def parts(card: str, table: str) -> list[tuple[str, int | None]]:
    """Return the preview pieces for ``card`` played onto ``table``."""
    return preview_parts(find_capture(Card.parse(card), cards(table)))


def test_preview_parts_name_each_group_by_its_position() -> None:
    assert parts("8d", "3h 8c 5d 7s KH") == [
        ("Eight of Diamonds takes ", None),
        ("3 + 5", 0),
        (" and ", None),
        ("8", 1),
    ]


def test_a_sweep_is_one_group_in_the_preview_parts() -> None:
    assert parts("JS", "5h KC") == [("Jack of Spades takes ", None), ("the whole table", 0)]


def test_a_basra_ends_the_preview_parts() -> None:
    assert parts("9s", "4h 5d")[-1] == (". Basra!", None)


def test_a_card_that_takes_nothing_has_no_group_in_the_preview() -> None:
    assert parts("5s", "8h 9d") == [("Five of Spades stays on the table", None)]


def test_the_thinking_line_names_the_computer() -> None:
    assert thinking_line("Hard computer") == "Hard computer is choosing a card..."
