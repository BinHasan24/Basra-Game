"""Tests for the text cache, text wrapping and the tray background."""

from __future__ import annotations

import pygame
import pytest

from basra.gui import theme
from basra.gui.assets import REGULAR, load_font
from basra.gui.layout import Layout
from basra.gui.text import TextCache, wrap
from basra.gui.tray import TrayBackground, radial_disc
from helpers import SCREEN_SIZES


@pytest.fixture(scope="module")
def font() -> pygame.font.Font:
    """A bundled font at 22 px."""
    return load_font(REGULAR, 22)


def test_the_same_text_is_rendered_once(font: pygame.font.Font) -> None:
    cache: TextCache = TextCache()
    first: pygame.Surface = cache.render(font, "Last move", theme.TEXT)
    assert cache.render(font, "Last move", theme.TEXT) is first
    assert cache.render(font, "Last move", theme.BRASS) is not first


def test_wrapped_lines_fit_and_keep_every_word(font: pygame.font.Font) -> None:
    text: str = "Hussein played Nine of Diamonds and took Nine of Clubs."
    lines: list[str] = wrap(text, font, 200)
    assert all(font.size(line)[0] <= 200 for line in lines)
    assert " ".join(lines) == text


def test_a_word_wider_than_the_line_keeps_its_own_line(font: pygame.font.Font) -> None:
    assert wrap("a extraordinarily b", font, 30) == ["a", "extraordinarily", "b"]


def test_wrapping_nothing_gives_no_lines(font: pygame.font.Font) -> None:
    assert wrap("   ", font, 100) == []


def test_a_radial_disc_fades_from_the_centre_to_the_edge() -> None:
    disc: pygame.Surface = radial_disc(50, (255, 0, 0, 255), (0, 0, 255, 255))
    centre: pygame.Color = disc.get_at((50, 50))
    edge: pygame.Color = disc.get_at((50, 1))
    assert centre.r > edge.r
    assert centre.b < edge.b


@pytest.mark.parametrize("size", SCREEN_SIZES)
def test_the_tray_fills_the_window_with_copper_at_the_centre(size: tuple[int, int]) -> None:
    layout: Layout = Layout(*size)
    background: pygame.Surface = TrayBackground(layout).surface()
    assert background.get_size() == size
    red, green, blue, _ = background.get_at(layout.point(*theme.TRAY_CENTRE))
    assert red > green > blue  # warm copper, not the dark room
    assert background.get_at((0, 0))[:3] == theme.SHADOW


def test_the_tray_is_drawn_once_and_kept() -> None:
    tray: TrayBackground = TrayBackground(Layout(800, 450))
    assert tray.surface() is tray.surface()
