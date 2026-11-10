"""Tests for the capture rules."""

from __future__ import annotations

import itertools
import random

import pytest

from basra.core.capture import Capture, CaptureRules, best_sum_groups
from basra.core.cards import Card
from conftest import cards

RULES: CaptureRules = CaptureRules()


def resolve(card: str, table: str) -> Capture:
    """Play ``card`` onto ``table``, both given as text."""
    return RULES.resolve(Card.parse(card), cards(table))


def test_readme_example() -> None:
    capture: Capture = resolve("10s", "10h 4d 6c QS")
    assert capture.captured == tuple(cards("10h 4d 6c"))
    assert not capture.is_basra


def test_any_card_on_empty_table_stays() -> None:
    for card in ("5h", "JS", "7d", "QC"):
        assert not resolve(card, "").captures_anything


def test_card_that_cannot_capture() -> None:
    assert not resolve("5s", "8h 9d").captures_anything


def test_matching_takes_every_card_of_the_rank() -> None:
    assert resolve("5s", "5h 5d 8c").captured == tuple(cards("5h 5d"))


def test_clearing_the_table_is_a_basra() -> None:
    assert resolve("9s", "4h 5d").is_basra


def test_number_card_does_not_take_face_cards() -> None:
    capture: Capture = resolve("5s", "JH QD KC")
    assert not capture.captures_anything


def test_queen_takes_only_queens() -> None:
    assert resolve("QS", "QH 5D").captured == tuple(cards("QH"))
    assert resolve("QS", "QH QD").is_basra


def test_king_does_not_take_queens() -> None:
    assert not resolve("KS", "QH").captures_anything


def test_jack_sweeps_but_is_never_a_basra() -> None:
    capture: Capture = resolve("JS", "5h KC JD")
    assert capture.captured == tuple(cards("5h KC JD"))
    assert not capture.is_basra


def test_seven_of_diamonds_basra_when_small_numbers() -> None:
    capture: Capture = resolve("7d", "3h 4c 2s")
    assert capture.captured == tuple(cards("3h 4c 2s"))
    assert capture.is_basra


def test_seven_of_diamonds_no_basra_when_total_over_ten() -> None:
    capture: Capture = resolve("7d", "5h 6c")
    assert capture.captured == tuple(cards("5h 6c"))
    assert not capture.is_basra


def test_seven_of_diamonds_no_basra_with_face_card() -> None:
    capture: Capture = resolve("7d", "3h KC")
    assert capture.captured == tuple(cards("3h KC"))
    assert not capture.is_basra


def test_seven_of_diamonds_on_table_is_an_ordinary_seven() -> None:
    assert resolve("7h", "7d").is_basra
    assert resolve("4h", "7d 3c").captured == ()
    assert resolve("10h", "7d 3c").is_basra


def test_takes_the_most_cards() -> None:
    # 6 = A+2+3 and 2+4, leaving one 3: five cards. 3+3 would only allow four.
    capture: Capture = resolve("6s", "Ah 2d 3c 3h 4d 2s")
    assert len(capture.captured) == 5
    assert Card.parse("3h") not in capture.captured


def test_tie_prefers_scoring_cards() -> None:
    # 5 = 2+3 either way: take the 2♣ (2 points) rather than the 2♦.
    capture: Capture = resolve("5s", "2d 3h 2c")
    assert capture.captured == tuple(cards("3h 2c"))


def test_captured_cards_keep_table_order() -> None:
    capture: Capture = resolve("10s", "6c 4d 10h")
    assert capture.captured == tuple(cards("6c 4d 10h"))


def _brute_force_best(values: tuple[int, ...], target: int) -> int:
    """Most items coverable by disjoint groups summing to ``target`` (slow but obvious)."""
    count: int = len(values)
    groups: list[int] = [
        mask
        for mask in range(1, 1 << count)
        if sum(values[i] for i in range(count) if mask >> i & 1) == target
    ]
    best: int = 0
    for size in range(1, len(groups) + 1):
        for combo in itertools.combinations(groups, size):
            union: int = 0
            for group in combo:
                if union & group:
                    break
                union |= group
            else:
                best = max(best, union.bit_count())
    return best


@pytest.mark.parametrize("seed", range(150))
def test_search_matches_brute_force(seed: int) -> None:
    rng: random.Random = random.Random(seed)
    values: tuple[int, ...] = tuple(rng.randint(1, 10) for _ in range(rng.randint(0, 7)))
    target: int = rng.randint(1, 10)
    chosen: frozenset[int] = best_sum_groups(values, (0,) * len(values), target)
    assert len(chosen) == _brute_force_best(values, target)
