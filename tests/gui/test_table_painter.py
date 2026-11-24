"""Tests for the playing screen drawn from a real engine position."""

from __future__ import annotations

import random
from dataclasses import replace

import pygame
import pytest

from basra.core.capture import Capture
from basra.core.cards import Card
from basra.core.game import BasraGame
from basra.gui import theme
from basra.gui.cards import CardRenderer
from basra.gui.layout import Layout
from basra.gui.table_painter import HandShown, TablePainter, TableState, group_color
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


def two_group_state(hints: bool = True) -> TableState:
    """Seed 0 after two cards: the 10♣ in hand takes 7 + 3 and 10 from the table."""
    game: BasraGame = BasraGame(("Hussein", "Sara"), rng=random.Random(0))
    pick: random.Random = random.Random(0)
    for _ in range(2):
        game.play_card(pick.choice(game.current_view().hand))
    view = game.current_view()
    ten: int = next(index for index, card in enumerate(view.hand) if str(card) == "10♣")
    return TableState(view, game.player_names, ten, hints=hints)


def test_each_capture_group_has_its_own_colour(painter: TablePainter) -> None:
    state: TableState = two_group_state()
    preview: Capture | None = state.preview
    assert preview is not None
    assert len(preview.groups) == 2
    surface: pygame.Surface = draw(painter, state)
    table = state.view.table_cards
    taken: set[int] = {index for index, card in enumerate(table) if card in preview.captured}
    rects: list[pygame.Rect] = LAYOUT.table_rects(len(table), raised=taken)
    for number, group in enumerate(preview.groups):
        rect: pygame.Rect = rects[table.index(group[0])]
        ring_x: int = rect.left - LAYOUT.px(theme.RING_GAP) + 1
        assert surface.get_at((ring_x, rect.centery))[:3] == group_color(number)


def test_with_hints_off_the_chosen_card_shows_nothing_about_the_table(
    painter: TablePainter,
) -> None:
    hidden: TableState = two_group_state(hints=False)
    assert hidden.preview is None
    unchosen: TableState = replace(hidden, selected=None)
    table_area: pygame.Rect = LAYOUT.rect((0, 150, theme.DESIGN_WIDTH, 500))
    assert pixels(draw(painter, hidden), table_area) == pixels(draw(painter, unchosen), table_area)


def test_the_chosen_card_is_named_under_it(painter: TablePainter) -> None:
    state: TableState = two_group_state(hints=False)
    assert state.selected is not None
    card: pygame.Rect = LAYOUT.hand_rects(len(state.view.hand), state.selected)[state.selected]
    below: pygame.Rect = pygame.Rect(card.left, card.bottom + 4, card.width, 30)
    named: bytes = pixels(draw(painter, state), below)
    assert named != pixels(draw(painter, replace(state, selected=None)), below)


def test_the_arabic_title_is_on_the_right(painter: TablePainter) -> None:
    surface: pygame.Surface = draw(painter, demo_state(None))
    right: pygame.Rect = LAYOUT.rect((theme.DESIGN_WIDTH - 200, theme.HEADER_TOP, 160, 60))
    left: pygame.Rect = LAYOUT.rect((theme.MARGIN, theme.HEADER_TOP, 160, 60))
    brass: int = sum(
        1
        for x in range(right.left, right.right)
        for y in range(right.top, right.bottom)
        if surface.get_at((x, y))[:3] == theme.BRASS
    )
    assert brass > 50
    assert all(
        surface.get_at((x, y))[:3] != theme.BRASS
        for x in range(left.left, left.right, 3)
        for y in range(left.top, left.bottom, 3)
    )


@pytest.mark.parametrize("group", range(6))
def test_group_colours_repeat_after_the_palette(group: int) -> None:
    assert group_color(group) == theme.GROUP_COLOURS[group % len(theme.GROUP_COLOURS)]


def test_a_face_down_hand_shows_backs_and_the_banner(
    painter: TablePainter, monkeypatch: pytest.MonkeyPatch
) -> None:
    state: TableState = demo_state(selected=None)
    hand: set[Card] = set(state.view.hand)
    seen: set[Card] = set()
    real_face = CardRenderer.face

    def recording(renderer: CardRenderer, card: Card) -> pygame.Surface:
        seen.add(card)
        return real_face(renderer, card)

    monkeypatch.setattr(CardRenderer, "face", recording)
    waiting: TableState = replace(state, hand_shown=HandShown.FACE_DOWN, banner="Sara, click")
    surface: pygame.Surface = draw(painter, waiting)
    assert not seen & hand
    centre: tuple[int, int] = LAYOUT.point(theme.DESIGN_WIDTH / 2, theme.BANNER_CENTRE)
    plate_row: pygame.Rect = pygame.Rect(0, centre[1] - 2, LAYOUT.width, 4)
    assert pixels(surface, plate_row) != pixels(
        draw(painter, replace(waiting, banner=None)), plate_row
    )


def test_hidden_hands_leave_their_places_empty(painter: TablePainter) -> None:
    state: TableState = demo_state(selected=None)
    hidden: TableState = replace(state, hand_shown=HandShown.HIDDEN, opponent_shown=False)
    empty: TableState = replace(state, view=replace(state.view, hand=(), opponent_card_count=0))
    hand_area: pygame.Rect = LAYOUT.rect((0, theme.HAND_TOP - 40, theme.DESIGN_WIDTH, 200))
    top_area: pygame.Rect = LAYOUT.rect((0, 0, theme.DESIGN_WIDTH, 140))
    for area in (hand_area, top_area):
        assert pixels(draw(painter, hidden), area) == pixels(draw(painter, empty), area)


def test_no_preview_while_the_hand_is_face_down() -> None:
    state: TableState = replace(demo_state(selected=0), hand_shown=HandShown.FACE_DOWN)
    assert state.preview is None


def test_the_turn_seat_names_the_player_to_play_from_the_others_side() -> None:
    state: TableState = demo_state(selected=None)
    assert state.seat_to_play == state.view.seat
    other: int = 1 - state.view.seat
    assert replace(state, turn_seat=other).seat_to_play == other
