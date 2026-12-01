"""Tests for the card sounds: which sound a card makes, and a computer without sound."""

from __future__ import annotations

import logging

import pygame
import pytest

from basra.core.capture import Capture
from basra.core.cards import Card
from basra.core.game import TurnResult
from basra.gui.audio import CardSounds, Sound, sound_file, sound_for


def result(captured: str, is_basra: bool = False) -> TurnResult:
    capture: Capture = Capture(
        Card.parse("9D"), tuple(Card.parse(text) for text in captured.split()), is_basra
    )
    return TurnResult(seat=0, capture=capture)


@pytest.mark.parametrize("sound", list(Sound))
def test_every_sound_has_its_file(sound: Sound) -> None:
    assert sound_file(sound).is_file()


def test_a_basra_a_capture_and_a_laid_card_each_have_their_sound() -> None:
    assert sound_for(result("9S", is_basra=True)) is Sound.BASRA
    assert sound_for(result("9S")) is Sound.TAKE
    assert sound_for(result("")) is Sound.PLAY


def test_a_sound_plays_and_is_loaded_only_once(monkeypatch: pytest.MonkeyPatch) -> None:
    sounds: CardSounds = CardSounds()
    loads: list[object] = []
    real_sound = pygame.mixer.Sound

    def counting(*args: object, **kwargs: object) -> pygame.mixer.Sound:
        loads.append(args or kwargs)
        return real_sound(**kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(pygame.mixer, "Sound", counting)
    assert sounds.play(Sound.TAKE)
    assert sounds.play(Sound.TAKE)
    assert len(loads) == 1


def test_without_a_sound_device_play_says_so_and_logs_it(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def no_device() -> None:
        raise pygame.error("no audio device")

    monkeypatch.setattr(pygame.mixer, "get_init", lambda: None)
    monkeypatch.setattr(pygame.mixer, "init", no_device)
    with caplog.at_level(logging.WARNING):
        assert not CardSounds().play(Sound.DEAL)
    assert "Sound is off: no audio device" in caplog.text
