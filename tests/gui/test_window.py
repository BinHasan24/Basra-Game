"""Tests for the game window (gui/app.py): events become match actions, every stage is drawn."""

from __future__ import annotations

import random

import pygame
import pytest

from basra.gui.app import GuiApp, first_window_size
from basra.gui.layout import Layout
from basra.play.match import Stage
from helpers import new_match, play_until

SIZE: tuple[int, int] = (1600, 900)


def new_app() -> GuiApp:
    """An app whose painters are ready for the design-sized window."""
    app: GuiApp = GuiApp(lambda: new_match(26))
    app.draw(pygame.Surface(SIZE))
    return app


def press(app: GuiApp, key: int) -> None:
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=key))


def click(app: GuiApp, point: tuple[int, int]) -> None:
    app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point))


def hand_card_centre(app: GuiApp, position: int) -> tuple[int, int]:
    """Where a hand card is drawn now, with the current choice lifted."""
    rects: list[pygame.Rect] = Layout(*SIZE).hand_rects(
        len(app.match.view.hand), app.match.selected
    )
    return rects[position].center


@pytest.mark.parametrize(
    ("desktop", "expected"), [((1920, 1080), (1728, 972)), ((1366, 768), (1229, 691))]
)
def test_the_first_window_fills_most_of_the_desktop(
    desktop: tuple[int, int], expected: tuple[int, int]
) -> None:
    assert first_window_size(desktop) == expected


def test_space_lifts_the_cover() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_SPACE)
    assert app.match.stage is Stage.TURN


def test_a_number_key_chooses_and_enter_plays() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_SPACE)
    press(app, pygame.K_2)
    assert app.match.selected == 1
    press(app, pygame.K_RETURN)
    assert app.match.stage is Stage.COVER
    assert app.match.last_move is not None


def test_clicking_a_card_chooses_it_and_clicking_it_again_plays_it() -> None:
    app: GuiApp = new_app()
    click(app, (10, 10))  # any click lifts the cover
    click(app, hand_card_centre(app, 2))
    assert app.match.selected == 2
    click(app, hand_card_centre(app, 2))
    assert app.match.stage is Stage.COVER


def test_clicking_beside_the_cards_clears_the_choice() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_SPACE)
    press(app, pygame.K_1)
    click(app, (5, 5))
    assert app.match.selected is None
    assert app.match.stage is Stage.TURN


def test_arrows_move_the_choice_around_the_hand() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_SPACE)
    press(app, pygame.K_RIGHT)
    assert app.match.selected == 0
    press(app, pygame.K_LEFT)
    assert app.match.selected == len(app.match.view.hand) - 1


def test_escape_clears_the_choice() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_SPACE)
    press(app, pygame.K_3)
    press(app, pygame.K_ESCAPE)
    assert app.match.selected is None


def test_n_turns_the_card_names_on_and_off() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_n)
    assert app.show_card_names
    press(app, pygame.K_n)
    assert not app.show_card_names


def test_keys_that_choose_cards_do_nothing_on_the_cover() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_1)
    assert app.match.stage is Stage.COVER
    assert app.match.selected is None


def test_after_the_winner_a_click_starts_a_new_game() -> None:
    app: GuiApp = new_app()
    play_until(app.match, Stage.GAME_OVER, random.Random(26))
    finished = app.match
    click(app, (10, 10))
    assert app.match is not finished
    assert app.match.stage is Stage.COVER


def test_closing_the_window_stops_the_app() -> None:
    app: GuiApp = new_app()
    app.handle(pygame.event.Event(pygame.QUIT))
    assert not app.running


@pytest.mark.parametrize("stage", list(Stage))
def test_every_stage_is_drawn_and_a_new_size_is_followed(stage: Stage) -> None:
    app: GuiApp = new_app()
    play_until(app.match, stage, random.Random(26))
    for size in [(1366, 768), SIZE]:
        surface: pygame.Surface = pygame.Surface(size)
        surface.fill((255, 0, 255))
        app.draw(surface)
        assert surface.get_at((0, 0))[:3] != (255, 0, 255)


def test_run_opens_the_window_and_returns_when_it_is_closed() -> None:
    app: GuiApp = GuiApp(lambda: new_match(26))
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    app.run()
    assert not app.running
    assert pygame.display.get_surface() is not None
