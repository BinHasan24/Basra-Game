"""Tests for the entry point: the command line chooses the window or the terminal."""

from __future__ import annotations

from collections.abc import Callable
from typing import ClassVar

import pygame
import pytest

from basra import __main__ as entry
from basra.play.match import Match, Stage
from basra.play.settings import Settings


class FakeApp:
    """Stands in for ``GuiApp``: records what it was given instead of opening a window."""

    made: ClassVar[list[FakeApp]] = []

    def __init__(self, new_match: Callable[[], Match], settings: Settings) -> None:
        self.match: Match = new_match()
        self.settings: Settings = settings
        self.ran: bool = False
        FakeApp.made.append(self)

    def run(self) -> None:
        """Remember that the window would have opened."""
        self.ran = True


def run_main(monkeypatch: pytest.MonkeyPatch, *arguments: str) -> None:
    monkeypatch.setattr("sys.argv", ["basra", *arguments])
    monkeypatch.setattr(entry, "GuiApp", FakeApp)
    monkeypatch.setattr(pygame, "quit", lambda: None)  # keep the test session's pygame
    entry.main()


def test_the_window_opens_by_default_with_the_names_given(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    FakeApp.made.clear()
    run_main(monkeypatch, "--names", "Ali", "Sara", "--card-names")
    app: FakeApp = FakeApp.made[-1]
    assert app.ran
    assert app.settings == Settings(card_names=True)
    assert app.match.names == ("Ali", "Sara")
    assert app.match.stage is Stage.COVER


def test_console_plays_in_the_terminal_and_stops_cleanly_at_the_end_of_input(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_more_input(prompt: str) -> str:
        raise EOFError

    FakeApp.made.clear()
    monkeypatch.setattr("builtins.input", no_more_input)
    run_main(monkeypatch, "--console", "--seed", "1")
    assert not FakeApp.made
    assert "Game stopped." in capsys.readouterr().out


def test_the_hard_and_windowed_options_reach_the_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeApp.made.clear()
    run_main(monkeypatch, "--no-hints", "--windowed")
    assert FakeApp.made[-1].settings == Settings(capture_hints=False, full_screen=False)
