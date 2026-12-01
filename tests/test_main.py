"""Tests for the entry point: the command line chooses the window or the terminal."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import ClassVar

import pygame
import pytest

from basra import __main__ as entry
from basra.bots.ai_client import AiConfig, Provider
from basra.play.history import MatchHistory
from basra.play.match import Match
from basra.play.settings import Settings
from basra.play.setup import GameSetup


class FakeApp:
    """Stands in for ``GuiApp``: records what it was given instead of opening a window."""

    made: ClassVar[list[FakeApp]] = []

    def __init__(
        self,
        make_match: Callable[[GameSetup], Match],
        setup: GameSetup,
        history: MatchHistory | None = None,
    ) -> None:
        self.setup: GameSetup = setup
        self.history: MatchHistory | None = history
        self.match: Match = make_match(setup)
        self.ran: bool = False
        FakeApp.made.append(self)

    def run(self) -> None:
        """Remember that the window would have opened."""
        self.ran = True


AI_VARIABLES: tuple[str, ...] = (
    "BASRA_AI_PROVIDER",
    "BASRA_AI_MODEL",
    "BASRA_AI_API_KEY",
    "BASRA_AI_URL",
)


@pytest.fixture(autouse=True)
def no_ai_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start every test without the AI settings of the computer it runs on."""
    for name in AI_VARIABLES:
        monkeypatch.delenv(name, raising=False)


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
    assert app.setup.settings == Settings(card_names=True)
    assert app.match.names == ("Ali", "Sara")
    assert app.match.is_bot(1)  # the start screen opens with the medium computer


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
    run_main(monkeypatch, "--no-hints", "--windowed", "--points", "51")
    setup: GameSetup = FakeApp.made[-1].setup
    assert setup.settings == Settings(capture_hints=False, full_screen=False)
    assert setup.winning_score == 51


def test_without_ai_settings_the_setup_has_no_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeApp.made.clear()
    run_main(monkeypatch)
    assert FakeApp.made[-1].setup.ai is None


def test_the_ai_settings_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BASRA_AI_PROVIDER", "anthropic")
    monkeypatch.setenv("BASRA_AI_MODEL", "claude-haiku-5-5")
    monkeypatch.setenv("BASRA_AI_API_KEY", "sk-test")
    FakeApp.made.clear()
    run_main(monkeypatch)
    config: AiConfig | None = FakeApp.made[-1].setup.ai
    assert config is not None
    assert (config.provider, config.model, config.api_key) == (
        Provider.ANTHROPIC,
        "claude-haiku-5-5",
        "sk-test",
    )


def test_incomplete_ai_settings_are_logged_and_ignored(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("BASRA_AI_PROVIDER", "anthropic")
    FakeApp.made.clear()
    run_main(monkeypatch)
    assert FakeApp.made[-1].setup.ai is None
    assert "The AI player is not set up: set BASRA_AI_MODEL" in caplog.text


EXAMPLE_BOT: str = str(Path(__file__).parents[1] / "examples" / "first_card.py")


def test_a_bot_file_is_offered_on_the_start_screen(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeApp.made.clear()
    run_main(monkeypatch, "--bot-file", EXAMPLE_BOT)
    setup: GameSetup = FakeApp.made[-1].setup
    assert setup.external is not None
    assert setup.external().get_name() == "First card"


def test_a_bad_bot_file_stops_before_the_window_opens(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broken: Path = tmp_path / "broken.py"
    broken.write_text("x = 1\n", encoding="utf-8")
    FakeApp.made.clear()
    with pytest.raises(SystemExit, match=r"Could not load the bot: broken\.py must define one"):
        run_main(monkeypatch, "--bot-file", str(broken))
    assert not FakeApp.made
