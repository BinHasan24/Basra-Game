"""Tests for the choices made before a game."""

from __future__ import annotations

import random

import pytest

from basra.bots.factory import Level
from basra.play.match import Match, Stage
from basra.play.settings import Settings
from basra.play.setup import NAME_LENGTH, GameSetup, SeatChoice, SeatKind


def test_by_default_a_person_plays_the_medium_computer_to_101() -> None:
    setup: GameSetup = GameSetup()
    assert setup.seats[0].kind is SeatKind.PERSON
    assert setup.seats[1] == SeatChoice(kind=SeatKind.COMPUTER, level=Level.MEDIUM)
    assert setup.winning_score == 101
    assert setup.settings == Settings()


@pytest.mark.parametrize(
    ("choice", "seat", "expected"),
    [
        (SeatChoice("  Hussein "), 0, "Hussein"),
        (SeatChoice(""), 1, "Player 2"),
        (SeatChoice("", SeatKind.COMPUTER, Level.HARD), 1, "Hard computer"),
        (SeatChoice("A" * 30), 0, "A" * NAME_LENGTH),
    ],
)
def test_the_name_shown_is_trimmed_or_a_default(
    choice: SeatChoice, seat: int, expected: str
) -> None:
    assert choice.shown_name(seat) == expected


def test_changing_one_seat_keeps_the_other() -> None:
    setup: GameSetup = GameSetup().with_seat(1, SeatChoice("Sara"))
    assert setup.seats[1] == SeatChoice("Sara")
    assert setup.seats[0] == GameSetup().seats[0]


@pytest.mark.parametrize(("asked", "kept"), [(51, 51), (0, 1), (5000, 1000)])
def test_points_to_win_stay_from_1_to_1000(asked: int, kept: int) -> None:
    assert GameSetup().with_winning_score(asked).winning_score == kept


def test_the_match_gets_the_names_the_bots_and_the_points() -> None:
    setup: GameSetup = GameSetup(
        seats=(SeatChoice("Hussein"), SeatChoice("", SeatKind.COMPUTER, Level.HARD)),
        winning_score=51,
    )
    match: Match = setup.make_match(random.Random(1))
    assert match.names == ("Hussein", "Hard computer")
    assert match.winning_score == 51
    assert match.is_bot(1)
    assert not match.is_bot(0)
    assert match.stage in (Stage.TURN, Stage.BOT_TURN)


def test_two_people_start_with_the_hand_over() -> None:
    setup: GameSetup = GameSetup(seats=(SeatChoice("A"), SeatChoice("B")))
    assert setup.make_match(random.Random(1)).stage is Stage.COVER
