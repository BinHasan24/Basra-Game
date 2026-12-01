"""Tests for the players' settings: switching them and choosing the tray."""

from __future__ import annotations

import pytest

from basra.play.messages import options_lines
from basra.play.settings import Settings, TrayFinish


def test_the_tray_finishes_go_round_in_order() -> None:
    finish: TrayFinish = TrayFinish.COPPER
    seen: list[TrayFinish] = []
    for _ in range(len(TrayFinish)):
        seen.append(finish)
        finish = finish.following()
    assert seen == list(TrayFinish)
    assert finish is TrayFinish.COPPER


@pytest.mark.parametrize("name", ["capture_hints", "card_names", "full_screen", "sound"])
def test_switching_turns_one_setting_over_and_leaves_the_rest(name: str) -> None:
    settings: Settings = Settings()
    switched: Settings = settings.switched(name)
    assert getattr(switched, name) is not getattr(settings, name)
    assert switched.switched(name) == settings


def test_only_on_off_settings_can_be_switched() -> None:
    with pytest.raises(ValueError, match="'tray' is not an on/off setting"):
        Settings().switched("tray")


def test_the_options_panel_says_what_is_chosen() -> None:
    assert options_lines(Settings(tray=TrayFinish.SILVER)) == ("Tray: Silver", "Sound: off")
    assert options_lines(Settings(sound=True))[1] == "Sound: on"
