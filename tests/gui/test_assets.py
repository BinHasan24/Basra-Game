"""Tests for loading the bundled fonts."""

from __future__ import annotations

import pygame
import pytest

from basra.gui.assets import (
    ARABIC_TITLE,
    BOLD,
    REGULAR,
    SEMIBOLD,
    AssetError,
    Fonts,
    load_arabic_font,
    load_font,
)
from basra.gui.layout import Layout


@pytest.mark.parametrize("file_name", [REGULAR, SEMIBOLD, BOLD, ARABIC_TITLE])
def test_every_bundled_font_loads(file_name: str) -> None:
    assert load_font(file_name, 20).size("Basra")[0] > 0


def test_a_missing_font_gives_a_clear_error() -> None:
    with pytest.raises(AssetError, match="Reinstall the game"):
        load_font("NoSuchFont.ttf", 20)


def test_arabic_text_is_joined_so_it_is_narrower_than_its_letters_apart() -> None:
    joined: int = load_arabic_font(ARABIC_TITLE, 60).size("باصرة")[0]
    apart: int = sum(load_arabic_font(ARABIC_TITLE, 60).size(letter)[0] for letter in "باصرة")
    assert joined < apart


def test_fonts_grow_with_the_window() -> None:
    small: Fonts = Fonts.for_layout(Layout(1366, 768))
    large: Fonts = Fonts.for_layout(Layout(2560, 1440))
    assert large.body.get_height() > small.body.get_height()
    assert isinstance(small.heading, pygame.font.Font)
