"""Tests for the panels over the game: which buttons each shows and where Back leads."""

from __future__ import annotations

import pytest

from basra.core.constants import ROUNDS_PER_HAND, SEVEN_OF_DIAMONDS_BASRA_LIMIT
from basra.play.messages import QUICK_RULES
from basra.play.panels import (
    MATCH_COMMANDS,
    OPENS,
    PANEL_COMMANDS,
    START_SCREEN_COMMANDS,
    Command,
    Panel,
    commands_for,
    panel_after_back,
)


def test_without_a_panel_the_start_screen_and_the_match_have_their_own_buttons() -> None:
    assert commands_for(None, in_menu=True) == START_SCREEN_COMMANDS
    assert commands_for(None, in_menu=False) == MATCH_COMMANDS == (Command.PAUSE,)


@pytest.mark.parametrize("panel", list(Panel))
def test_every_panel_has_buttons_and_a_way_out(panel: Panel) -> None:
    commands: tuple[Command, ...] = commands_for(panel, in_menu=False)
    assert commands == PANEL_COMMANDS[panel]
    assert Command.BACK in commands or Command.RESUME in commands


def test_the_pause_panel_offers_every_way_to_leave_the_game() -> None:
    assert PANEL_COMMANDS[Panel.PAUSED][:3] == (Command.RESUME, Command.RESTART, Command.MAIN_MENU)
    assert Command.QUIT in PANEL_COMMANDS[Panel.PAUSED]


def test_losing_a_match_is_always_asked_first() -> None:
    assert OPENS[Command.RESTART] is Panel.RESTART
    assert OPENS[Command.MAIN_MENU] is Panel.LEAVE
    assert Command.RESTART_NOW in PANEL_COMMANDS[Panel.RESTART]
    assert Command.LEAVE_NOW in PANEL_COMMANDS[Panel.LEAVE]


def test_every_button_is_shown_somewhere() -> None:
    shown: set[Command] = set(START_SCREEN_COMMANDS) | set(MATCH_COMMANDS)
    for commands in PANEL_COMMANDS.values():
        shown |= set(commands)
    assert shown == set(Command)


@pytest.mark.parametrize("panel", [p for p in Panel if p is not Panel.PAUSED])
def test_during_a_match_back_returns_to_the_pause_panel(panel: Panel) -> None:
    assert panel_after_back(panel, in_menu=False) is Panel.PAUSED


def test_back_on_the_pause_panel_returns_to_the_game() -> None:
    assert panel_after_back(Panel.PAUSED, in_menu=False) is None


@pytest.mark.parametrize("panel", list(Panel))
def test_on_the_start_screen_back_closes_the_panel(panel: Panel) -> None:
    assert panel_after_back(panel, in_menu=True) is None


def test_the_quick_rules_agree_with_the_engine() -> None:
    rules: str = " ".join(QUICK_RULES)
    assert (SEVEN_OF_DIAMONDS_BASRA_LIMIT, ROUNDS_PER_HAND) == (10, 6)  # written as words
    assert "at most ten" in rules
    assert "After six deals" in rules
    assert "10-point basra" in rules
    assert "target is 101" in rules
