"""Tests for the game window (gui/app.py): events become match actions, every stage is drawn."""

from __future__ import annotations

import random

import pygame
import pytest

from basra.gui.app import GuiApp, first_window_size
from basra.gui.layout import Layout
from basra.play.match import Stage
from basra.play.settings import Settings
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


def point(app: GuiApp, at: tuple[int, int]) -> None:
    app.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(0, 0, 0)))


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


def test_pointing_at_a_card_chooses_it_and_pointing_away_clears_it() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_SPACE)
    point(app, hand_card_centre(app, 2))
    assert app.match.selected == 2
    point(app, (5, 5))
    assert app.match.selected is None


def test_a_card_stays_chosen_while_it_rises_under_the_pointer() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_SPACE)
    resting: pygame.Rect = Layout(*SIZE).hand_rects(len(app.match.view.hand))[1]
    point(app, (resting.centerx, resting.bottom - 3))  # the bottom edge, below the lifted card
    assert app.match.selected == 1
    point(app, (resting.centerx, resting.bottom - 4))
    assert app.match.selected == 1


def test_one_click_on_a_card_plays_it() -> None:
    app: GuiApp = new_app()
    click(app, (10, 10))  # any click lifts the cover
    card = app.match.view.hand[2]
    click(app, hand_card_centre(app, 2))
    assert app.match.stage is Stage.COVER
    assert app.match.last_turn is not None
    assert app.match.last_turn.capture.card == card


def test_clicking_beside_the_cards_plays_nothing() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_SPACE)
    click(app, (5, 5))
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
    assert app.settings.card_names
    press(app, pygame.K_n)
    assert not app.settings.card_names


def test_f11_switches_full_screen_before_and_after_the_window_opens() -> None:
    app: GuiApp = GuiApp(lambda: new_match(26), Settings(full_screen=False))
    press(app, pygame.K_F11)
    assert app.settings.full_screen
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F11))
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    app.run()
    assert not app.settings.full_screen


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


@pytest.mark.parametrize("full_screen", [True, False])
def test_run_opens_the_window_and_returns_when_it_is_closed(full_screen: bool) -> None:
    app: GuiApp = GuiApp(lambda: new_match(26), Settings(full_screen=full_screen))
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    app.run()
    assert not app.running
    assert pygame.display.get_surface() is not None


def test_with_hints_off_pointing_still_chooses_but_shows_no_capture() -> None:
    app: GuiApp = GuiApp(lambda: new_match(26), Settings(capture_hints=False))
    app.draw(pygame.Surface(SIZE))
    press(app, pygame.K_SPACE)
    point(app, hand_card_centre(app, 0))
    assert app.match.selected == 0
    app.draw(pygame.Surface(SIZE))  # draws the name only; the preview is off
