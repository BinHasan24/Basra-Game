"""Tests for the screens between turns: the cover, the hand scores and the winner."""

from __future__ import annotations

import random

import pygame
import pytest

from basra.gui.assets import Fonts
from basra.gui.layout import Layout
from basra.gui.screens import ScreenPainter, scores_line
from basra.gui.tray import TrayBackground
from basra.play.match import Match, Stage
from helpers import SCREEN_SIZES, new_match, play_until


def painter_for(size: tuple[int, int]) -> ScreenPainter:
    layout: Layout = Layout(*size)
    return ScreenPainter(layout, TrayBackground(layout), Fonts.for_layout(layout))


def test_the_scores_line_names_both_players() -> None:
    assert scores_line(("Hussein", "Sara"), (23, 41)) == "Hussein 23, Sara 41"


def test_the_cover_shows_nothing_of_the_hands() -> None:
    # Two games with different deals but the same names and scores: if the cover drew any
    # card, the pictures would differ.
    painter: ScreenPainter = painter_for((1600, 900))
    pictures: list[bytes] = []
    for seed in (1, 2):
        surface: pygame.Surface = pygame.Surface((1600, 900))
        painter.draw_cover(surface, new_match(seed))
        pictures.append(pygame.image.tobytes(surface, "RGB"))
    assert pictures[0] == pictures[1]


@pytest.mark.parametrize("size", SCREEN_SIZES)
@pytest.mark.parametrize("stage", [Stage.COVER, Stage.HAND_OVER, Stage.GAME_OVER])
def test_every_screen_draws_at_every_size(size: tuple[int, int], stage: Stage) -> None:
    match: Match = new_match(3)
    play_until(match, stage, random.Random(3))
    painter: ScreenPainter = painter_for(size)
    surface: pygame.Surface = pygame.Surface(size)
    surface.fill((255, 0, 255))
    {
        Stage.COVER: painter.draw_cover,
        Stage.HAND_OVER: painter.draw_hand_over,
        Stage.GAME_OVER: painter.draw_game_over,
    }[stage](surface, match)
    # The tray fills the window, so no pixel of the test colour is left anywhere.
    corner: pygame.Color = surface.get_at((0, 0))
    assert corner[:3] != (255, 0, 255)
    assert pygame.transform.average_color(surface)[:3] != (255, 0, 255)
