"""Tests for the choices made before a game."""

from __future__ import annotations

import logging
import random
from dataclasses import replace
from typing import ClassVar

import pytest

from basra.bots.ai_client import AiConfig, Provider
from basra.bots.factory import Level
from basra.bots.medium import MediumBot
from basra.play.match import Match, Stage
from basra.play.settings import Settings
from basra.play.setup import EXTERNAL_NAME, NAME_LENGTH, GameSetup, SeatChoice, SeatKind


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


def test_an_ai_seat_is_named_and_played_by_a_bot() -> None:
    setup: GameSetup = GameSetup().with_seat(1, SeatChoice(kind=SeatKind.AI))
    assert setup.seats[1].shown_name(1) == "AI player"
    match: Match = setup.make_match(random.Random(1))
    assert match.names[1] == "AI player"
    assert match.is_bot(1)


def test_an_ai_seat_asks_the_configured_model(caplog: pytest.LogCaptureFixture) -> None:
    config: AiConfig = AiConfig(Provider.OPENAI, "local-model", "", "http://127.0.0.1:9/x")
    setup: GameSetup = replace(GameSetup(ai=config), winning_score=51)
    setup = setup.with_seat(1, SeatChoice(kind=SeatKind.AI))
    with caplog.at_level(logging.INFO):
        setup.make_match(random.Random(1))
    assert "The AI player asks local-model (openai)" in caplog.text


class CountedBot(MediumBot):
    """A medium computer that counts how many were made."""

    made: ClassVar[int] = 0

    def __init__(self) -> None:
        CountedBot.made += 1


def test_an_external_seat_plays_a_new_bot_of_the_loaded_class_each_match() -> None:
    setup: GameSetup = GameSetup(external=CountedBot)
    setup = setup.with_seat(1, SeatChoice(kind=SeatKind.EXTERNAL))
    assert setup.seats[1].shown_name(1) == EXTERNAL_NAME
    CountedBot.made = 0
    match: Match = setup.make_match(random.Random(1))
    setup.make_match(random.Random(1))
    assert match.names[1] == "Guest bot"
    assert match.is_bot(1)
    assert CountedBot.made == 2


def test_an_external_seat_without_a_loaded_class_is_played_by_the_computer() -> None:
    setup: GameSetup = GameSetup().with_seat(1, SeatChoice(kind=SeatKind.EXTERNAL))
    assert setup.make_match(random.Random(1)).is_bot(1)
