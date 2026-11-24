"""Tests for the playing screen drawn from a real engine position."""

from __future__ import annotations

import random
from dataclasses import replace

import pygame
import pytest

from basra.core.capture import Capture
from basra.core.game import BasraGame
from basra.gui import theme
from basra.gui.layout import Layout
from basra.gui.table_painter import TablePainter, TableState
from helpers import SCREEN_SIZES

LAYOUT: Layout = Layout(1600, 900)


def demo_state(selected: int | None = 0, *, names_on: bool = False) -> TableState:
    """Seed 26: the first player holds 9♣ and the table is 9♠ 5♦ 3♠ A♣, a basra."""
    game: BasraGame = BasraGame(("Hussein", "Sara"), rng=random.Random(26))
    return TableState(game.current_view(), game.player_names, selected, None, names_on)


@pytest.fixture(scope="module")
def painter() -> TablePainter:
    """A painter for the design-sized window."""
    return TablePainter(LAYOUT)


def draw(painter: TablePainter, state: TableState) -> pygame.Surface:
    """Draw a state on a fresh window-sized surface."""
    surface: pygame.Surface = pygame.Surface((LAYOUT.width, LAYOUT.height))
    painter.draw(surface, state)
    return surface


def pixels(surface: pygame.Surface, area: pygame.Rect) -> bytes:
    """Return the raw colours inside an area, to compare two drawings."""
    return pygame.image.tobytes(surface.subsurface(area).copy(), "RGB")


def test_the_preview_comes_from_the_engine() -> None:
    preview: Capture | None = demo_state(selected=0).preview
    assert preview is not None
    assert preview.is_basra


@pytest.mark.parametrize("selected", [None, 9])
def test_no_preview_without_a_valid_selection(selected: int | None) -> None:
    assert demo_state(selected).preview is None


def test_cards_the_preview_takes_get_a_brass_ring(painter: TablePainter) -> None:
    state: TableState = demo_state(selected=0)
    surface: pygame.Surface = draw(painter, state)
    taken: pygame.Rect = LAYOUT.table_rects(4, raised=range(4))[0]
    ring_x: int = taken.left - LAYOUT.px(theme.RING_GAP) + 1  # inside the ring's stroke
    assert surface.get_at((ring_x, taken.centery))[:3] == theme.BRASS


def test_cards_that_stay_are_dimmed_during_a_preview(painter: TablePainter) -> None:
    game: BasraGame = BasraGame(("Hussein", "Sara"), rng=random.Random(26))
    view = game.current_view()
    king: int = next(index for index, card in enumerate(view.hand) if str(card) == "K♠")
    dimmed: pygame.Surface = draw(painter, TableState(view, game.player_names, king))
    plain: pygame.Surface = draw(painter, TableState(view, game.player_names, None))
    corner: tuple[int, int] = LAYOUT.table_rects(4)[0].move(20, 60).topleft
    assert sum(dimmed.get_at(corner)[:3]) < sum(plain.get_at(corner)[:3])


def test_card_names_appear_under_the_hand_only_when_asked(painter: TablePainter) -> None:
    hand_card: pygame.Rect = LAYOUT.hand_rects(4)[1]
    below: pygame.Rect = pygame.Rect(hand_card.left, hand_card.bottom + 4, hand_card.width, 30)
    with_names: pygame.Surface = draw(painter, demo_state(None, names_on=True))
    without: pygame.Surface = draw(painter, demo_state(None, names_on=False))
    assert pixels(with_names, below) != pixels(without, below)


@pytest.mark.parametrize("size", SCREEN_SIZES)
def test_a_whole_hand_of_positions_can_be_drawn(size: tuple[int, int]) -> None:
    layout: Layout = Layout(*size)
    painter: TablePainter = TablePainter(layout)
    surface: pygame.Surface = pygame.Surface(size)
    game: BasraGame = BasraGame(("Hussein", "Sara"), rng=random.Random(3))
    pick: random.Random = random.Random(3)
    for _ in range(48):  # one full hand: 6 rounds of 8 cards
        view = game.current_view()
        painter.draw(surface, TableState(view, game.player_names, 0, "Last move text."))
        game.play_card(pick.choice(view.hand))


def test_the_hint_is_drawn_only_when_given(painter: TablePainter) -> None:
    state: TableState = demo_state(selected=None)
    area: pygame.Rect = LAYOUT.rect(
        (theme.MARGIN, theme.HINT_TOP, theme.HINT_WIDTH, theme.SMALL_SIZE * 2)
    )
    without: bytes = pixels(draw(painter, state), area)
    with_hint: bytes = pixels(draw(painter, replace(state, hint="Click a card")), area)
    assert without != with_hint
