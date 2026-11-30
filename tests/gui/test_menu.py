"""Tests for the start screen: every control changes the setup it should."""

from __future__ import annotations

import pygame
import pytest

from basra.bots.ai_client import AiConfig, Provider
from basra.bots.factory import Level
from basra.bots.medium import MediumBot
from basra.gui.assets import Fonts
from basra.gui.layout import Layout
from basra.gui.menu import EXTERNAL_NOTE, NO_AI_NOTE, Control, Spot, StartScreen, ai_note
from basra.gui.tray import TrayBackground
from basra.play.setup import GameSetup, SeatChoice, SeatKind
from helpers import SCREEN_SIZES

LAYOUT: Layout = Layout(1600, 900)


def screen(setup: GameSetup | None = None, layout: Layout = LAYOUT) -> StartScreen:
    start: StartScreen = StartScreen(layout, TrayBackground(layout), Fonts.for_layout(layout))
    start.begin(setup or GameSetup())
    return start


def spot(start: StartScreen, control: Control, value: object = None) -> Spot:
    """The control of a kind and value on the screen now."""
    return next(s for s in start.controls() if s.control is control and s.value == value)


def test_it_opens_ready_to_type_the_first_name() -> None:
    start: StartScreen = screen()
    assert start.focus == 0
    start.type_text("Hussein")
    assert start.setup.seats[0].name == "Hussein"


def test_names_are_cut_at_sixteen_letters_and_can_be_erased() -> None:
    start: StartScreen = screen()
    start.type_text("A" * 40)
    assert start.setup.seats[0].name == "A" * 16
    start.erase()
    assert start.setup.seats[0].name == "A" * 15


def test_tab_moves_between_the_two_names_then_leaves_them() -> None:
    start: StartScreen = screen()
    start.next_field()
    assert start.focus == 1
    start.next_field()
    assert start.focus is None
    start.type_text("ignored")
    assert start.setup.seats == GameSetup().seats


def test_clicking_a_name_box_types_into_it() -> None:
    start: StartScreen = screen()
    start.click(spot(start, Control.NAME, 1).rect.center)
    assert start.focus == 1
    start.type_text("Sara")
    assert start.setup.seats[1].name == "Sara"


def test_the_level_chips_appear_only_for_a_computer() -> None:
    start: StartScreen = screen()
    levels = [s for s in start.controls() if s.control is Control.LEVEL]
    assert {s.value for s in levels} == {(1, level) for level in Level}
    start.click(spot(start, Control.KIND, (0, SeatKind.COMPUTER)).rect.center)
    assert start.setup.seats[0].kind is SeatKind.COMPUTER
    assert any(s.value == (0, Level.HARD) for s in start.controls() if s.control is Control.LEVEL)


def test_a_level_chip_sets_the_computers_level() -> None:
    start: StartScreen = screen()
    start.click(spot(start, Control.LEVEL, (1, Level.HARD)).rect.center)
    assert start.setup.seats[1] == SeatChoice(kind=SeatKind.COMPUTER, level=Level.HARD)


def test_points_chips_and_typed_points() -> None:
    start: StartScreen = screen()
    start.click(spot(start, Control.POINTS, 151).rect.center)
    assert start.setup.winning_score == 151
    start.click(spot(start, Control.OTHER_POINTS).rect.center)
    start.type_text("3a5")
    assert start.setup.winning_score == 35
    start.type_text("99999")
    assert start.setup.winning_score == 1000  # kept to 1,000, and shown as 1000
    start.erase()
    assert start.setup.winning_score == 100


@pytest.mark.parametrize("name", ["capture_hints", "card_names", "full_screen"])
def test_each_switch_turns_its_setting_over(name: str) -> None:
    start: StartScreen = screen()
    before: bool = getattr(start.setup.settings, name)
    start.click(spot(start, Control.TOGGLE, name).rect.center)
    assert getattr(start.setup.settings, name) is not before


def test_only_start_game_reports_a_start() -> None:
    start: StartScreen = screen()
    assert not start.click((1, 1))
    assert start.focus is None
    assert start.click(spot(start, Control.START).rect.center)


def test_other_points_from_last_game_are_shown_as_typed() -> None:
    start: StartScreen = screen(GameSetup().with_winning_score(75))
    assert start.setup.winning_score == 75
    start.click(spot(start, Control.OTHER_POINTS).rect.center)
    start.erase()
    assert start.setup.winning_score == 7


@pytest.mark.parametrize("size", SCREEN_SIZES)
def test_the_screen_draws_at_every_size_with_every_control_inside_it(
    size: tuple[int, int],
) -> None:
    layout: Layout = Layout(*size)
    start: StartScreen = screen(layout=layout)
    start.click(spot(start, Control.KIND, (0, SeatKind.COMPUTER)).rect.center)
    surface: pygame.Surface = pygame.Surface(size)
    start.draw(surface)
    window: pygame.Rect = surface.get_rect()
    for control in start.controls():
        assert window.contains(control.rect)


def test_the_ai_chip_makes_an_ai_seat_without_level_chips() -> None:
    start: StartScreen = screen()
    start.click(spot(start, Control.KIND, (1, SeatKind.AI)).rect.center)
    assert start.setup.seats[1].kind is SeatKind.AI
    assert not [s for s in start.controls() if s.control is Control.LEVEL]


def test_the_ai_note_names_the_model_or_says_there_is_none() -> None:
    assert ai_note(None) == NO_AI_NOTE
    config: AiConfig = AiConfig(Provider.ANTHROPIC, "claude-haiku-5-5", "sk-secret", "u")
    note: str = ai_note(config)
    assert note == (
        "Asks claude-haiku-5-5 (anthropic). If no card comes in 8 seconds, "
        "the hard computer plays it."
    )
    assert "sk-secret" not in note


@pytest.mark.parametrize("size", SCREEN_SIZES)
def test_an_ai_seat_draws_at_every_size(size: tuple[int, int]) -> None:
    layout: Layout = Layout(*size)
    setup: GameSetup = GameSetup().with_seat(1, SeatChoice(kind=SeatKind.AI))
    start: StartScreen = screen(setup, layout)
    surface: pygame.Surface = pygame.Surface(size)
    start.draw(surface)
    assert all(surface.get_rect().contains(s.rect) for s in start.controls())


def kinds_offered(start: StartScreen, seat: int) -> list[SeatKind]:
    return [
        s.value[1] for s in start.controls() if s.control is Control.KIND and s.value[0] == seat
    ]


def test_the_external_chip_appears_only_when_a_bot_file_was_loaded() -> None:
    assert SeatKind.EXTERNAL not in kinds_offered(screen(), 1)
    start: StartScreen = screen(GameSetup(external=MediumBot))
    assert SeatKind.EXTERNAL in kinds_offered(start, 1)
    start.click(spot(start, Control.KIND, (1, SeatKind.EXTERNAL)).rect.center)
    assert start.setup.seats[1].kind is SeatKind.EXTERNAL


@pytest.mark.parametrize("size", SCREEN_SIZES)
def test_an_external_seat_names_its_bot_and_draws_at_every_size(size: tuple[int, int]) -> None:
    setup: GameSetup = GameSetup(external=MediumBot).with_seat(
        1, SeatChoice(kind=SeatKind.EXTERNAL)
    )
    start: StartScreen = screen(setup, Layout(*size))
    surface: pygame.Surface = pygame.Surface(size)
    start.draw(surface)
    assert all(surface.get_rect().contains(s.rect) for s in start.controls())
    assert (
        EXTERNAL_NOTE.format(bot="MediumBot") == "Plays MediumBot, the bot loaded with --bot-file."
    )
