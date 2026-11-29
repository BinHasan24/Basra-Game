"""Tests for the screen geometry at the three checked window sizes."""

from __future__ import annotations

import itertools

import pygame
import pytest

from basra.gui import theme
from basra.gui.layout import Layout, card_index_at
from helpers import SCREEN_SIZES


def all_play_rects(layout: Layout, table_count: int) -> list[pygame.Rect]:
    """Every card and plate on a busy screen: 4 opponent cards, the table, 4 hand cards."""
    return [
        *layout.opponent_rects(4),
        *layout.table_rects(table_count),
        *layout.hand_rects(4, selected=0),
        *layout.score_rects(),
    ]


@pytest.mark.parametrize("size", SCREEN_SIZES)
@pytest.mark.parametrize("table_count", [0, 1, 6, 9, 12])
def test_nothing_overlaps_and_nothing_leaves_the_window(
    size: tuple[int, int], table_count: int
) -> None:
    layout: Layout = Layout(*size)
    window: pygame.Rect = pygame.Rect((0, 0), size)
    rects: list[pygame.Rect] = all_play_rects(layout, table_count)
    for rect in rects:
        assert window.contains(rect)
    for first, second in itertools.combinations(rects, 2):
        assert not first.colliderect(second)


@pytest.mark.parametrize("size", SCREEN_SIZES)
def test_the_preview_pill_sits_between_the_table_and_the_raised_hand(size: tuple[int, int]) -> None:
    layout: Layout = Layout(*size)
    pill: pygame.Rect = layout.preview_rect(layout.px(600))
    assert pill.top > max(rect.bottom for rect in layout.table_rects(12, raised=range(12)))
    assert pill.bottom < min(rect.top for rect in layout.hand_rects(4, selected=1))


@pytest.mark.parametrize("size", SCREEN_SIZES)
def test_card_names_under_the_hand_stay_inside_the_window(size: tuple[int, int]) -> None:
    layout: Layout = Layout(*size)
    name_bottom: int = max(rect.bottom for rect in layout.hand_rects(4)) + layout.px(
        theme.NAME_GAP + 2 * theme.CARD_NAME_SIZE
    )
    assert name_bottom <= size[1]


def test_the_scale_fits_the_narrower_side() -> None:
    assert Layout(1600, 900).scale == 1
    assert Layout(3200, 900).scale == 1
    assert Layout(800, 900).scale == 0.5


def test_the_canvas_is_centred_in_a_wider_window() -> None:
    layout: Layout = Layout(2000, 900)
    assert layout.point(0, 0) == (200, 0)
    assert layout.point(theme.DESIGN_WIDTH, theme.DESIGN_HEIGHT) == (1800, 900)


def test_a_row_is_centred_and_keeps_the_gap() -> None:
    layout: Layout = Layout(1600, 900)
    rects: list[pygame.Rect] = layout.centred_row(3, top=100)
    assert rects[0].left - 0 == theme.DESIGN_WIDTH - rects[-1].right
    for left, right in itertools.pairwise(rects):
        assert right.left - left.right == theme.CARD_GAP


def test_the_table_wraps_after_six_cards() -> None:
    rects: list[pygame.Rect] = Layout(1600, 900).table_rects(8)
    assert len({rect.top for rect in rects[:6]}) == 1
    assert rects[6].top > rects[0].top


def test_raised_cards_move_up_and_the_others_stay() -> None:
    layout: Layout = Layout(1600, 900)
    flat: list[pygame.Rect] = layout.table_rects(5)
    raised: list[pygame.Rect] = layout.table_rects(5, raised={0, 2})
    assert raised[0].top == flat[0].top - theme.SELECTED_LIFT
    assert raised[1].top == flat[1].top


def test_a_selected_position_outside_the_hand_lifts_nothing() -> None:
    layout: Layout = Layout(1600, 900)
    assert layout.hand_rects(3, selected=7) == layout.hand_rects(3)


def test_a_click_finds_the_card_under_it_and_misses_the_gaps() -> None:
    rects: list[pygame.Rect] = Layout(1600, 900).hand_rects(4)
    assert card_index_at(rects, rects[2].center) == 2
    assert card_index_at(rects, (rects[0].right + 5, rects[0].centery)) is None


def test_overlapping_cards_give_the_click_to_the_one_drawn_last() -> None:
    first: pygame.Rect = pygame.Rect(0, 0, 100, 100)
    assert card_index_at([first, first.move(50, 0)], (75, 50)) == 1


def test_px_never_rounds_a_positive_length_to_zero() -> None:
    assert Layout(160, 90).px(1) == 1
    assert Layout(160, 90).px(0) == 0


def test_a_hand_card_stays_pointed_at_when_it_rises() -> None:
    layout: Layout = Layout(1600, 900)
    resting: pygame.Rect = layout.hand_rects(4)[2]
    lifted: pygame.Rect = layout.hand_rects(4, selected=2)[2]
    area: pygame.Rect = layout.hand_hit_rects(4)[2]
    assert area.contains(resting)
    assert area.contains(lifted)
