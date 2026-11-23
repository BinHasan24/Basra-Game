"""Tests for the capture rules."""

from __future__ import annotations

import itertools
import random

import pytest

from basra.core.capture import Capture, find_capture
from basra.core.cards import Card, full_deck
from basra.core.scoring import card_points
from helpers import cards


def resolve(card: str, table: str) -> Capture:
    """Play ``card`` onto ``table``, both given as text."""
    return find_capture(Card.parse(card), cards(table))


def test_readme_example_ten_takes_ten_and_four_plus_six_but_not_the_queen() -> None:
    capture: Capture = resolve("10s", "10h 4d 6c QS")
    assert capture.captured == tuple(cards("10h 4d 6c"))
    assert not capture.is_basra


def test_jack_on_empty_table_stays_on_table() -> None:
    assert not resolve("JS", "").captures_anything


@pytest.mark.parametrize("card", ["5h", "7d", "QC"])
def test_any_card_on_empty_table_stays_on_table(card: str) -> None:
    assert not resolve(card, "").captures_anything


def test_card_that_matches_nothing_stays_on_table() -> None:
    assert not resolve("5s", "8h 9d").captures_anything


def test_matching_takes_every_card_of_the_rank() -> None:
    assert resolve("5s", "5h 5d 8c").captured == tuple(cards("5h 5d"))


def test_capture_that_clears_the_table_is_a_basra() -> None:
    assert resolve("9s", "4h 5d").is_basra


def test_number_card_does_not_take_face_cards() -> None:
    capture: Capture = resolve("5s", "JH QD KC")
    assert not capture.captures_anything


def test_queen_takes_only_queens() -> None:
    assert resolve("QS", "QH 5D").captured == tuple(cards("QH"))


def test_queen_that_clears_the_table_of_queens_is_a_basra() -> None:
    assert resolve("QS", "QH QD").is_basra


def test_king_does_not_take_queens() -> None:
    assert not resolve("KS", "QH").captures_anything


def test_jack_sweeps_but_is_never_a_basra() -> None:
    capture: Capture = resolve("JS", "5h KC JD")
    assert capture.captured == tuple(cards("5h KC JD"))
    assert not capture.is_basra


@pytest.mark.parametrize("table", ["3h 4c 2s", "6h 4c"])
def test_seven_of_diamonds_on_numbers_adding_up_to_ten_or_less_is_a_basra(table: str) -> None:
    capture: Capture = resolve("7d", table)
    assert capture.captured == tuple(cards(table))
    assert capture.is_basra


def test_seven_of_diamonds_on_numbers_over_ten_sweeps_without_basra() -> None:
    capture: Capture = resolve("7d", "5h 6c")
    assert capture.captured == tuple(cards("5h 6c"))
    assert not capture.is_basra


def test_seven_of_diamonds_on_a_face_card_sweeps_without_basra() -> None:
    capture: Capture = resolve("7d", "3h KC")
    assert capture.captured == tuple(cards("3h KC"))
    assert not capture.is_basra


def test_seven_of_diamonds_left_on_table_counts_as_an_ordinary_seven() -> None:
    assert resolve("7h", "7d").is_basra
    assert resolve("4h", "7d 3c").captured == ()
    assert resolve("10h", "7d 3c").is_basra


def test_number_card_takes_the_most_cards_possible() -> None:
    # 6 = A+2+3 and 2+4, leaving one 3: five cards. 3+3 would only allow four.
    capture: Capture = resolve("6s", "Ah 2d 3c 3h 4d 2s")
    assert len(capture.captured) == 5
    assert Card.parse("3h") not in capture.captured


def test_equal_captures_take_the_one_with_more_points() -> None:
    # 5 = 2+3 either way: take the 2♣ (2 points) rather than the 2♦.
    capture: Capture = resolve("5s", "2d 3h 2c")
    assert capture.captured == tuple(cards("3h 2c"))


def test_captured_cards_keep_table_order() -> None:
    capture: Capture = resolve("10s", "6c 4d 10h")
    assert capture.captured == tuple(cards("6c 4d 10h"))


def test_six_on_three_three_two_four_takes_all_four_and_is_a_basra() -> None:
    # 3+3 and 2+4 are separate groups, so both are taken.
    capture: Capture = resolve("6s", "3h 3d 2c 4s")
    assert capture.captured == tuple(cards("3h 3d 2c 4s"))
    assert capture.is_basra


def test_equal_captures_take_the_oldest_table_cards() -> None:
    # 7 = A+2+4 or A+3+3: same count, same points. The 2 came before the 3s.
    capture: Capture = resolve("7s", "Ah 2s 3c 3d 4s")
    assert capture.captured == tuple(cards("Ah 2s 4s"))


def test_equal_captures_depend_on_table_order() -> None:
    # The same cards in another order: now the 3s are older than the 2.
    capture: Capture = resolve("7s", "3c 3d Ah 2s 4s")
    assert capture.captured == tuple(cards("3c 3d Ah"))


def _brute_force_capture(card: Card, table_cards: list[Card]) -> tuple[Card, ...]:
    """The capture of a number card, by trying every choice (slow but obvious).

    Lists every set of separate groups adding up to the card's value, and keeps the
    largest, then the one with most points, then the one whose sorted table
    positions come first (that is, the oldest cards).
    """
    target: int = card.number_value or 0
    positions: list[int] = [
        position
        for position, table_card in enumerate(table_cards)
        if table_card.is_number and (table_card.number_value or 0) <= target
    ]
    groups: list[frozenset[int]] = [
        frozenset(combo)
        for size in range(1, len(positions) + 1)
        for combo in itertools.combinations(positions, size)
        if sum(table_cards[i].number_value or 0 for i in combo) == target
    ]
    choices: list[frozenset[int]] = [frozenset()]
    for size in range(1, len(groups) + 1):
        for combo in itertools.combinations(groups, size):
            union: frozenset[int] = frozenset().union(*combo)
            if len(union) == sum(len(group) for group in combo):  # groups are separate
                choices.append(union)

    def rank(choice: frozenset[int]) -> tuple[int, int, tuple[int, ...]]:
        points: int = sum(card_points(table_cards[i]) for i in choice)
        return (len(choice), points, tuple(-position for position in sorted(choice)))

    best: frozenset[int] = max(choices, key=rank)
    return tuple(table_cards[i] for i in sorted(best))


@pytest.mark.parametrize("seed", range(300))
def test_number_card_capture_matches_brute_force(seed: int) -> None:
    rng: random.Random = random.Random(seed)
    deck: list[Card] = full_deck()
    rng.shuffle(deck)
    # The 7♦ sweeps the table instead of adding up; it has its own tests.
    card: Card = next(
        candidate
        for candidate in deck
        if candidate.is_number and not candidate.is_seven_of_diamonds
    )
    table_cards: list[Card] = [table_card for table_card in deck if table_card != card][
        : rng.randint(1, 8)
    ]
    expected: tuple[Card, ...] = _brute_force_capture(card, table_cards)
    assert find_capture(card, table_cards).captured == expected


def test_groups_show_the_match_and_the_sum_separately() -> None:
    # The style-frame position: 8 matches the 8♣, and 3 + 5 adds up to 8.
    capture: Capture = resolve("8d", "3h 8c 5d 7s KH")
    assert capture.groups == (tuple(cards("3h 5d")), tuple(cards("8c")))


def test_groups_of_six_on_three_three_two_four_are_both_pairs() -> None:
    capture: Capture = resolve("6s", "3h 3d 2c 4s")
    assert capture.groups == (tuple(cards("3h 3d")), tuple(cards("2c 4s")))


def test_queen_takes_each_matching_queen_as_its_own_group() -> None:
    capture: Capture = resolve("QS", "QH 5D QC")
    assert capture.groups == (tuple(cards("QH")), tuple(cards("QC")))


@pytest.mark.parametrize("card", ["JS", "7d"])
def test_a_sweep_is_one_group_holding_the_whole_table(card: str) -> None:
    capture: Capture = resolve(card, "5h KC 2d")
    assert capture.groups == (tuple(cards("5h KC 2d")),)


@pytest.mark.parametrize(("card", "table"), [("5s", "8h 9d"), ("JS", "")])
def test_a_card_that_takes_nothing_has_no_groups(card: str, table: str) -> None:
    assert resolve(card, table).groups == ()


@pytest.mark.parametrize("seed", range(300))
def test_number_card_groups_add_up_and_split_the_capture(seed: int) -> None:
    rng: random.Random = random.Random(seed)
    deck: list[Card] = full_deck()
    rng.shuffle(deck)
    card: Card = next(
        candidate
        for candidate in deck
        if candidate.is_number and not candidate.is_seven_of_diamonds
    )
    table_cards: list[Card] = [table_card for table_card in deck if table_card != card][
        : rng.randint(1, 8)
    ]
    capture: Capture = find_capture(card, table_cards)
    for group in capture.groups:
        assert sum(group_card.number_value or 0 for group_card in group) == card.number_value
    flattened: list[Card] = [group_card for group in capture.groups for group_card in group]
    assert sorted(flattened, key=table_cards.index) == list(capture.captured)
    assert len(flattened) == len(set(flattened))
