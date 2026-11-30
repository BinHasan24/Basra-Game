"""Tests for drawing the buttons and the panels over the game."""

from __future__ import annotations

import pygame
import pytest

from basra.gui import theme
from basra.gui.assets import Fonts
from basra.gui.controls import ControlsPainter
from basra.gui.layout import Layout
from basra.play.messages import QUICK_RULES
from basra.play.panels import Command, Panel, commands_for
from helpers import SCREEN_SIZES

SCREENS: list[tuple[Panel | None, bool]] = [
    (None, True),
    (None, False),
    *[(panel, False) for panel in Panel],
]
"""Every screen with buttons: the start screen, the match, and each panel."""


def painter(size: tuple[int, int]) -> ControlsPainter:
    layout: Layout = Layout(*size)
    return ControlsPainter(layout, Fonts.for_layout(layout))


@pytest.mark.parametrize("size", SCREEN_SIZES)
@pytest.mark.parametrize(("panel", "in_menu"), SCREENS)
def test_every_button_fits_the_window_and_no_two_overlap(
    size: tuple[int, int], panel: Panel | None, in_menu: bool
) -> None:
    buttons: dict[Command, pygame.Rect] = painter(size).buttons(panel, in_menu)
    window: pygame.Rect = pygame.Rect((0, 0), size)
    rects: list[pygame.Rect] = list(buttons.values())
    assert tuple(buttons) == commands_for(panel, in_menu)
    assert all(window.contains(rect) for rect in rects)
    for index, rect in enumerate(rects):
        assert rect.collidelist(rects[index + 1 :]) == -1


@pytest.mark.parametrize(("panel", "in_menu"), SCREENS)
def test_each_screen_draws_its_buttons(panel: Panel | None, in_menu: bool) -> None:
    surface: pygame.Surface = pygame.Surface((1600, 900))
    surface.fill((255, 0, 255))
    painter((1600, 900)).draw(surface, panel, in_menu, QUICK_RULES)
    for rect in painter((1600, 900)).buttons(panel, in_menu).values():
        assert surface.get_at(rect.center)[:3] != (255, 0, 255)


def test_an_open_panel_hides_the_whole_game() -> None:
    surface: pygame.Surface = pygame.Surface((1600, 900))
    surface.fill((255, 0, 255))
    painter((1600, 900)).draw(surface, Panel.PAUSED, False, ())
    assert pygame.mask.from_threshold(surface, (255, 0, 255), (1, 1, 1, 255)).count() == 0


def test_a_line_too_long_for_the_panel_is_shrunk_to_fit() -> None:
    surface: pygame.Surface = pygame.Surface((1600, 900))
    painter((1600, 900)).draw(surface, Panel.RULES, False, ("word " * 200,))
    panel: pygame.Rect = Layout(1600, 900).rect(theme.CONTROL_PANEL)
    beyond: pygame.Surface = surface.subsurface((panel.right, 0, 1600 - panel.right, 900))
    assert pygame.transform.average_color(beyond)[:3] == theme.SHADOW
