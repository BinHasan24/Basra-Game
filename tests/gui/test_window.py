"""Tests for the game window (gui/app.py): events become match actions, every stage is drawn."""

from __future__ import annotations

import random
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pygame
import pytest

from basra.bots.base import BasraBot
from basra.bots.medium import MediumBot
from basra.core.capture import find_capture
from basra.core.cards import Card
from basra.core.game import BasraGame
from basra.core.view import PlayerView
from basra.gui import app as window
from basra.gui import theme
from basra.gui.app import BOT_THINK_SECONDS, GuiApp, first_window_size
from basra.gui.assets import Fonts
from basra.gui.audio import CardSounds, Sound, sound_for
from basra.gui.cards import CardRenderer
from basra.gui.controls import ControlsPainter
from basra.gui.effects import FLIGHT_SECONDS
from basra.gui.layout import Layout
from basra.gui.table_painter import TablePainter, TableState
from basra.play.history import HISTORY_PAGE_SIZE, MatchHistory, MatchRecord
from basra.play.match import Match, Stage
from basra.play.messages import EMPTY_HISTORY
from basra.play.panels import Command, Panel, commands_for
from basra.play.settings import Settings, TrayFinish
from basra.play.setup import GameSetup, SeatChoice, SeatKind
from helpers import new_match, play_until

SIZE: tuple[int, int] = (1600, 900)


class FakeClock:
    """A clock that only moves when a test says so."""

    def __init__(self) -> None:
        self.now: float = 0.0

    def __call__(self) -> float:
        """Read the time."""
        return self.now

    def wait(self, seconds: float = 10.0) -> None:
        """Let time pass."""
        self.now += seconds


class RushingClock(FakeClock):
    """A clock that jumps ten seconds every time it is read, so movements end at once."""

    def __call__(self) -> float:
        """Read the time, which has jumped ahead since the last reading."""
        self.now += 10.0
        return self.now


def new_app(settings: Settings | None = None, clock: FakeClock | None = None) -> GuiApp:
    """An app whose painters are ready for the design-sized window.

    Unless a clock is given, every movement ends as soon as it starts, so a test can press
    keys one after the other as a player who waits for each movement would.
    """
    setup: GameSetup = GameSetup(settings=settings or Settings())
    app: GuiApp = GuiApp(lambda _: new_match(26), setup, clock or RushingClock())
    app.start_game()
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
    setup: GameSetup = GameSetup(settings=Settings(full_screen=False))
    app: GuiApp = GuiApp(lambda _: new_match(26), setup, RushingClock())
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


def test_after_the_winner_a_click_goes_back_to_the_start_screen() -> None:
    app: GuiApp = new_app()
    play_until(app.match, Stage.GAME_OVER, random.Random(26))
    finished: Match = app.match
    click(app, (10, 10))
    assert app.in_menu
    with pytest.raises(RuntimeError, match="start screen"):
        _ = app.match
    press(app, pygame.K_RETURN)
    assert app.match is not finished


def test_the_window_opens_on_the_start_screen_and_typing_names_the_players() -> None:
    chosen: list[GameSetup] = []

    def make(setup: GameSetup) -> Match:
        chosen.append(setup)
        return setup.make_match(random.Random(1))

    app: GuiApp = GuiApp(make, None, RushingClock())
    app.draw(pygame.Surface(SIZE))
    assert app.in_menu
    app.handle(pygame.event.Event(pygame.TEXTINPUT, text="Hussein"))
    press(app, pygame.K_TAB)
    app.handle(pygame.event.Event(pygame.TEXTINPUT, text="Sara!"))
    press(app, pygame.K_BACKSPACE)
    press(app, pygame.K_RETURN)
    assert not app.in_menu
    assert chosen[-1].seats[0].name == "Hussein"
    assert app.match.names == ("Hussein", "Sara")


def test_clicking_start_game_begins_and_f11_works_on_the_start_screen() -> None:
    app: GuiApp = GuiApp(lambda setup: setup.make_match(random.Random(1)), None, RushingClock())
    app.draw(pygame.Surface(SIZE))
    press(app, pygame.K_F11)
    assert not app.settings.full_screen
    start: pygame.Rect = Layout(*SIZE).rect(theme.MENU_START)
    click(app, start.center)
    assert not app.in_menu
    assert not app.match.is_bot(0)


def test_n_on_the_start_screen_is_a_letter_not_a_setting() -> None:
    app: GuiApp = GuiApp(lambda setup: setup.make_match(random.Random(1)), None, RushingClock())
    app.draw(pygame.Surface(SIZE))
    press(app, pygame.K_n)
    app.handle(pygame.event.Event(pygame.TEXTINPUT, text="n"))
    assert not app.settings.card_names
    assert app.setup.seats[0].name == "n"


def test_closing_the_window_stops_the_app() -> None:
    app: GuiApp = new_app()
    app.handle(pygame.event.Event(pygame.QUIT))
    assert not app.running


@pytest.mark.parametrize("stage", [Stage.COVER, Stage.TURN, Stage.HAND_OVER, Stage.GAME_OVER])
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
    setup: GameSetup = GameSetup(settings=Settings(full_screen=full_screen))
    app: GuiApp = GuiApp(lambda _: new_match(26), setup, RushingClock())
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    app.run()
    assert not app.running
    assert pygame.display.get_surface() is not None


def test_with_hints_off_pointing_still_chooses_but_shows_no_capture() -> None:
    app: GuiApp = new_app(Settings(capture_hints=False))
    press(app, pygame.K_SPACE)
    point(app, hand_card_centre(app, 0))
    assert app.match.selected == 0
    app.draw(pygame.Surface(SIZE))  # draws the name only; the preview is off


def stage(app: GuiApp) -> Stage:
    """The match's stage, read fresh after the actions of a test."""
    return app.match.stage


def faces_drawn_while(monkeypatch: pytest.MonkeyPatch, app: GuiApp, clock: FakeClock) -> set[Card]:
    """Draw the app for 1.5 s in steps of 0.1 s; return every card face drawn."""
    seen: set[Card] = set()
    real_face = CardRenderer.face

    def recording(renderer: CardRenderer, card: Card) -> pygame.Surface:
        seen.add(card)
        return real_face(renderer, card)

    monkeypatch.setattr(CardRenderer, "face", recording)
    surface: pygame.Surface = pygame.Surface(SIZE)
    for _ in range(15):
        app.draw(surface)
        clock.wait(0.1)
    return seen


def app_with_clock() -> tuple[GuiApp, FakeClock]:
    clock: FakeClock = FakeClock()
    return new_app(clock=clock), clock


def test_after_a_card_is_played_the_hands_change_places(monkeypatch: pytest.MonkeyPatch) -> None:
    app, clock = app_with_clock()
    press(app, pygame.K_SPACE)
    clock.wait()
    leaving = set(app.match.view.hand)
    press(app, pygame.K_1)
    press(app, pygame.K_RETURN)
    assert app.match.stage is Stage.COVER
    assert app.is_moving
    arriving = set(app.match.view.hand)
    seen: set[Card] = faces_drawn_while(monkeypatch, app, clock)  # the swap and after it
    assert not app.is_moving
    played = app.match.last_turn
    assert played is not None
    leaving.remove(played.capture.card)  # played, so public: it flies face up to the table
    assert not seen & (leaving | arriving), "a hand was shown face up between turns"


def test_a_click_skips_the_swap_and_a_second_click_turns_the_hand_over() -> None:
    app, clock = app_with_clock()
    press(app, pygame.K_SPACE)
    clock.wait()
    press(app, pygame.K_1)
    press(app, pygame.K_RETURN)
    click(app, (10, 10))
    assert not app.is_moving
    assert stage(app) is Stage.COVER
    click(app, (10, 10))
    assert stage(app) is Stage.TURN
    assert app.is_moving  # the cards are turning over


def test_cards_cannot_be_played_while_they_turn_over() -> None:
    app, clock = app_with_clock()
    press(app, pygame.K_SPACE)
    assert app.is_moving
    click(app, hand_card_centre(app, 0))  # skips the flip, plays nothing
    assert stage(app) is Stage.TURN
    assert app.match.last_move is None
    clock.wait()
    click(app, hand_card_centre(app, 0))
    assert stage(app) is Stage.COVER


def test_the_turning_hand_ends_face_up() -> None:
    app, clock = app_with_clock()
    press(app, pygame.K_SPACE)
    for _ in range(8):
        app.draw(pygame.Surface(SIZE))
        clock.wait(0.1)
    assert not app.is_moving


LONG_WAIT: float = 2.0
"""Far longer than a test bot needs; only reached if its worker thread hangs."""


@pytest.fixture
def patient_window(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let each frame wait for a bot's worker thread, so slow test machines give the same result.

    The real window waits a few milliseconds per frame; a fast bot is done long before.
    """
    monkeypatch.setattr(window, "BOT_ANSWER_WAIT", LONG_WAIT)


def bot_app(clock: FakeClock, bot_seat: int = 0, bot: BasraBot | None = None) -> GuiApp:
    """A person against a bot, the medium computer unless another is given.

    With ``bot_seat`` 0 the person plays first.
    """

    def new(_: GameSetup) -> Match:
        bots: list[BasraBot | None] = [None, None]
        bots[bot_seat] = bot or MediumBot()
        return Match(BasraGame(("Hussein", "Computer"), rng=random.Random(5)), bots)

    app: GuiApp = GuiApp(new, None, clock)
    app.start_game()
    app.draw(pygame.Surface(SIZE))
    return app


@pytest.mark.usefixtures("patient_window")
def test_the_computer_plays_after_its_thinking_time() -> None:
    clock: FakeClock = FakeClock()
    app: GuiApp = bot_app(clock, bot_seat=1)  # seat 1 plays first: the computer
    assert stage(app) is Stage.BOT_TURN
    app.update()
    clock.wait(0.2)
    app.update()
    assert stage(app) is Stage.BOT_TURN  # still thinking
    clock.wait(1.0)
    app.update()
    assert stage(app) is Stage.TURN
    assert app.match.last_move is not None
    assert app.match.last_move.startswith("Computer played")


@pytest.mark.usefixtures("patient_window")
def test_against_the_computer_the_persons_hand_stays_up_and_its_hand_is_never_shown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock: FakeClock = FakeClock()
    app: GuiApp = bot_app(clock, bot_seat=1)
    computer_hand: set[Card] = set(app.match.view.hand)  # the computer plays first
    person_hand: set[Card] = set(app.match.screen_view.hand)
    seen: set[Card] = faces_drawn_while(monkeypatch, app, clock)
    assert person_hand <= seen
    assert not computer_hand & seen


@pytest.mark.usefixtures("patient_window")
def test_after_the_persons_card_the_computer_plays_without_any_hand_over() -> None:
    clock: FakeClock = FakeClock()
    app: GuiApp = bot_app(clock, bot_seat=0)  # the person plays first
    assert stage(app) is Stage.TURN
    press(app, pygame.K_1)
    press(app, pygame.K_RETURN)
    assert stage(app) is Stage.BOT_TURN
    assert not app.is_moving
    app.update()
    clock.wait(2)
    app.update()
    assert stage(app) is Stage.TURN


def test_a_bots_turn_is_drawn_with_its_name() -> None:
    clock: FakeClock = FakeClock()
    app: GuiApp = bot_app(clock, bot_seat=1)
    surface: pygame.Surface = pygame.Surface((1366, 768))
    surface.fill((255, 0, 255))
    app.draw(surface)
    assert surface.get_at((0, 0))[:3] != (255, 0, 255)


class WaitingBot(MediumBot):
    """Plays like the medium computer, but only once the test lets it answer, like an AI."""

    def __init__(self) -> None:
        super().__init__()
        self.may_answer: threading.Event = threading.Event()

    def choose_card(self, view: PlayerView) -> Card:
        """Wait for the test, then choose."""
        self.may_answer.wait(LONG_WAIT)
        return super().choose_card(view)


def test_the_window_keeps_drawing_and_listening_while_a_slow_bot_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock: FakeClock = FakeClock()
    bot: WaitingBot = WaitingBot()
    app: GuiApp = bot_app(clock, bot_seat=1, bot=bot)
    app.update()  # the bot starts choosing on its worker thread
    clock.wait(5.0)  # its thinking time is long over
    started: float = time.monotonic()
    app.update()
    app.draw(pygame.Surface(SIZE))
    press(app, pygame.K_F11)
    assert time.monotonic() - started < 0.5
    assert stage(app) is Stage.BOT_TURN
    assert app.settings.full_screen is False
    bot.may_answer.set()
    monkeypatch.setattr(window, "BOT_ANSWER_WAIT", LONG_WAIT)
    app.update()
    assert stage(app) is Stage.TURN


# --- Panels over the game -----------------------------------------------------


def button(app: GuiApp, command: Command) -> tuple[int, int]:
    """The centre of a button on the screen now."""
    layout: Layout = Layout(*SIZE)
    painter: ControlsPainter = ControlsPainter(layout, Fonts.for_layout(layout))
    return painter.buttons(app.panel, app.in_menu)[command].center


def test_p_and_the_pause_button_both_pause_and_escape_resumes() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_p)
    assert app.panel is Panel.PAUSED
    press(app, pygame.K_ESCAPE)
    assert app.panel is None
    click(app, button(app, Command.PAUSE))
    assert app.panel is Panel.PAUSED
    click(app, button(app, Command.RESUME))
    assert app.panel is None


def test_while_paused_the_table_takes_no_clicks_or_keys() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_SPACE)
    press(app, pygame.K_p)
    click(app, hand_card_centre(app, 0))
    press(app, pygame.K_1)
    press(app, pygame.K_RETURN)
    point(app, hand_card_centre(app, 1))
    assert app.match.last_move is None
    assert app.match.selected is None
    assert app.panel is Panel.PAUSED


@pytest.mark.usefixtures("patient_window")
def test_the_computer_waits_while_the_game_is_paused() -> None:
    clock: FakeClock = FakeClock()
    app: GuiApp = bot_app(clock, bot_seat=1)
    app.update()
    press(app, pygame.K_p)
    clock.wait(60)
    app.update()
    assert stage(app) is Stage.BOT_TURN
    press(app, pygame.K_ESCAPE)
    app.update()
    assert stage(app) is Stage.BOT_TURN  # its thinking time stood still during the pause
    clock.wait(BOT_THINK_SECONDS + 0.1)
    app.update()
    assert stage(app) is Stage.TURN


def test_a_movement_stands_still_while_paused() -> None:
    app, clock = app_with_clock()
    press(app, pygame.K_SPACE)
    assert app.is_moving
    press(app, pygame.K_p)
    clock.wait()
    assert app.is_moving
    press(app, pygame.K_ESCAPE)
    clock.wait()
    assert not app.is_moving


def test_restart_asks_first_and_back_returns_to_the_pause_panel() -> None:
    app: GuiApp = new_app()
    old: Match = app.match
    press(app, pygame.K_p)
    click(app, button(app, Command.RESTART))
    assert app.panel is Panel.RESTART
    click(app, button(app, Command.BACK))
    assert app.panel is Panel.PAUSED
    assert app.match is old
    click(app, button(app, Command.RESTART))
    click(app, button(app, Command.RESTART_NOW))
    assert app.panel is None
    assert app.match is not old


def test_main_menu_asks_first_then_leaves_the_match() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_p)
    click(app, button(app, Command.MAIN_MENU))
    assert app.panel is Panel.LEAVE
    click(app, button(app, Command.LEAVE_NOW))
    assert app.in_menu
    assert app.panel is None


def test_the_rules_open_from_the_start_screen_and_from_the_pause_panel() -> None:
    app: GuiApp = GuiApp(lambda _: new_match(26), None, RushingClock())
    app.draw(pygame.Surface(SIZE))
    click(app, button(app, Command.RULES))
    assert app.panel is Panel.RULES
    app.draw(pygame.Surface(SIZE))
    press(app, pygame.K_ESCAPE)
    assert app.panel is None
    assert app.in_menu
    app.start_game()
    press(app, pygame.K_p)
    click(app, button(app, Command.RULES))
    click(app, button(app, Command.BACK))
    assert app.panel is Panel.PAUSED


def test_quit_closes_the_window_from_the_start_screen_and_from_a_match() -> None:
    app: GuiApp = GuiApp(lambda _: new_match(26), None, RushingClock())
    app.draw(pygame.Surface(SIZE))
    click(app, button(app, Command.QUIT))
    assert not app.running
    playing: GuiApp = new_app()
    press(playing, pygame.K_p)
    click(playing, button(playing, Command.QUIT))
    assert not playing.running


def test_p_on_the_start_screen_does_not_pause() -> None:
    app: GuiApp = GuiApp(lambda _: new_match(26), None, RushingClock())
    app.draw(pygame.Surface(SIZE))
    press(app, pygame.K_p)
    assert app.panel is None


def test_a_bot_that_answers_during_the_pause_never_plays_into_the_restarted_match() -> None:
    clock: FakeClock = FakeClock()
    bot: WaitingBot = WaitingBot()
    app: GuiApp = bot_app(clock, bot_seat=1, bot=bot)
    app.update()  # the bot starts choosing on its worker thread
    press(app, pygame.K_p)
    bot.may_answer.set()  # it answers while the game is paused
    clock.wait()
    app.update()
    assert app.match.last_move is None
    old: Match = app.match
    click(app, button(app, Command.RESTART))
    click(app, button(app, Command.RESTART_NOW))
    assert app.match is not old
    app.update()
    assert app.match.last_move is None


def test_every_panel_is_drawn_over_the_game() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_p)
    for command in (Command.RESTART, Command.BACK, Command.MAIN_MENU, Command.BACK, Command.RULES):
        click(app, button(app, command))
        surface: pygame.Surface = pygame.Surface(SIZE)
        app.draw(surface)
        first: Command = commands_for(app.panel, in_menu=False)[0]
        x, y = button(app, first)
        assert surface.get_at((x, y - 20))[:3] == theme.FIELD  # above the label


def test_options_change_the_tray_for_this_game_and_the_next() -> None:
    app: GuiApp = new_app()
    press(app, pygame.K_p)
    click(app, button(app, Command.OPTIONS))
    assert app.panel is Panel.OPTIONS
    centre: tuple[int, int] = Layout(*SIZE).point(*theme.TRAY_CENTRE)
    click(app, button(app, Command.TRAY))
    assert app.settings.tray is TrayFinish.SILVER
    app.draw(pygame.Surface(SIZE))
    click(app, button(app, Command.BACK))
    press(app, pygame.K_ESCAPE)
    surface: pygame.Surface = pygame.Surface(SIZE)
    app.draw(surface)
    red, green, _, _ = surface.get_at(centre)
    assert abs(red - green) < 20  # silver now, not copper
    app.start_game()
    assert app.settings.tray is TrayFinish.SILVER


def test_options_open_from_the_start_screen_and_say_what_is_chosen() -> None:
    app: GuiApp = GuiApp(lambda _: new_match(26), None, RushingClock())
    app.draw(pygame.Surface(SIZE))
    click(app, button(app, Command.OPTIONS))
    for _ in range(2):
        click(app, button(app, Command.TRAY))
        app.draw(pygame.Surface(SIZE))  # a frame between the clicks, as in the real window
    assert app.settings.tray is TrayFinish.ENGRAVED
    click(app, button(app, Command.BACK))
    assert app.panel is None
    assert app.in_menu


def record_sounds(monkeypatch: pytest.MonkeyPatch, works: bool = True) -> list[Sound]:
    """Record the sounds the window plays instead of playing them."""
    played: list[Sound] = []

    def recording(sounds: CardSounds, sound: Sound) -> bool:
        played.append(sound)
        return works

    monkeypatch.setattr(CardSounds, "play", recording)
    return played


def test_with_sound_off_no_sound_plays(monkeypatch: pytest.MonkeyPatch) -> None:
    played: list[Sound] = record_sounds(monkeypatch)
    app: GuiApp = new_app()
    press(app, pygame.K_SPACE)
    press(app, pygame.K_1)
    press(app, pygame.K_RETURN)
    assert played == []


def test_with_sound_on_the_deal_and_each_card_are_heard(monkeypatch: pytest.MonkeyPatch) -> None:
    played: list[Sound] = record_sounds(monkeypatch)
    app: GuiApp = new_app(Settings(sound=True))
    press(app, pygame.K_SPACE)
    press(app, pygame.K_1)
    press(app, pygame.K_RETURN)
    turn = app.match.last_turn
    assert turn is not None
    assert played == [Sound.DEAL, sound_for(turn)]


def test_the_sound_button_turns_sound_on_with_a_sample(monkeypatch: pytest.MonkeyPatch) -> None:
    played: list[Sound] = record_sounds(monkeypatch)
    app: GuiApp = new_app()
    press(app, pygame.K_p)
    click(app, button(app, Command.OPTIONS))
    click(app, button(app, Command.SOUND))
    assert app.settings.sound
    assert played == [Sound.PLAY]
    click(app, button(app, Command.SOUND))
    assert not app.settings.sound
    assert played == [Sound.PLAY]


def test_a_computer_that_cannot_play_sound_turns_it_off(monkeypatch: pytest.MonkeyPatch) -> None:
    record_sounds(monkeypatch, works=False)
    app: GuiApp = new_app(Settings(sound=True))
    assert not app.settings.sound


def test_the_next_hand_is_dealt_with_its_sound(monkeypatch: pytest.MonkeyPatch) -> None:
    played: list[Sound] = record_sounds(monkeypatch)
    app: GuiApp = new_app(Settings(sound=True))
    play_until(app.match, Stage.HAND_OVER, random.Random(3))
    played.clear()
    press(app, pygame.K_SPACE)
    assert played == [Sound.DEAL]


def finish_match(app: GuiApp, clock: FakeClock) -> None:
    """Let two computers play the app's match to its end, as the window would."""
    for _ in range(3000):
        if app.match.stage is Stage.GAME_OVER:
            return
        app.update()
        clock.wait()
        if app.match.stage is Stage.HAND_OVER:
            press(app, pygame.K_RETURN)
    raise AssertionError("the match did not end")


def computers_app(clock: FakeClock, history: MatchHistory | None) -> GuiApp:
    """Two computers playing to 1 point, so a match ends after one hand."""
    setup: GameSetup = GameSetup(winning_score=1, seats=(SeatChoice(kind=SeatKind.COMPUTER),) * 2)
    app: GuiApp = GuiApp(lambda chosen: chosen.make_match(random.Random(9)), setup, clock, history)
    app.start_game()
    app.draw(pygame.Surface(SIZE))
    return app


@pytest.mark.usefixtures("patient_window")
def test_a_finished_match_is_saved_once_and_a_restarted_one_never(tmp_path: Path) -> None:
    history: MatchHistory = MatchHistory(tmp_path / "matches.sqlite3")
    clock: FakeClock = FakeClock()
    app: GuiApp = computers_app(clock, history)
    finish_match(app, clock)
    app.update()
    app.draw(pygame.Surface(SIZE))
    (saved,) = history.page(0)
    assert saved.winner == app.match.winner_name
    assert saved.kinds == ("Medium", "Medium")
    app.start_game()  # a new match, left before it ends
    press(app, pygame.K_p)
    click(app, button(app, Command.RESTART))
    click(app, button(app, Command.RESTART_NOW))
    assert len(history.page(0)) == 1


@pytest.mark.usefixtures("patient_window")
def test_a_scorebook_that_cannot_be_written_is_logged_and_the_game_goes_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    blocker: Path = tmp_path / "file"
    blocker.write_text("not a folder", encoding="utf-8")
    clock: FakeClock = FakeClock()
    app: GuiApp = computers_app(clock, MatchHistory(blocker / "matches.sqlite3"))
    finish_match(app, clock)
    assert "Could not save this match" in caplog.text


def history_lines(app: GuiApp) -> tuple[str, ...]:
    return app._panel_lines()


def test_the_history_panel_pages_through_the_scorebook(tmp_path: Path) -> None:
    history: MatchHistory = MatchHistory(tmp_path / "matches.sqlite3")
    when: datetime = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)
    for minute in range(HISTORY_PAGE_SIZE + 1):
        record: MatchRecord = MatchRecord(
            when + timedelta(minutes=minute), ("A", "B"), ("Person", "Easy"), (5, 1), "A", 5
        )
        history.save(str(minute), record)
    app: GuiApp = GuiApp(lambda _: new_match(26), None, RushingClock(), history)
    app.draw(pygame.Surface(SIZE))
    click(app, button(app, Command.HISTORY))
    assert app.panel is Panel.HISTORY
    assert len(app.panel_lines) == HISTORY_PAGE_SIZE
    assert app.panel_lines[0].startswith("2026-11-30 09:06")
    click(app, button(app, Command.OLDER))
    assert app.panel_lines == ("2026-11-30 09:00   A (Person)  5 - 1  B (Easy)   Winner: A",)
    click(app, button(app, Command.OLDER))  # nothing older: the last page stays
    assert len(app.panel_lines) == 1
    click(app, button(app, Command.NEWER))
    click(app, button(app, Command.NEWER))  # nothing newer: still the first page
    assert len(app.panel_lines) == HISTORY_PAGE_SIZE
    app.draw(pygame.Surface(SIZE))


def test_without_a_scorebook_the_history_panel_says_none_is_finished_yet() -> None:
    app: GuiApp = GuiApp(lambda _: new_match(26), None, RushingClock())
    app.draw(pygame.Surface(SIZE))
    click(app, button(app, Command.HISTORY))
    assert app.panel_lines == (EMPTY_HISTORY,)


def test_a_scorebook_that_cannot_be_read_says_so_on_the_panel(tmp_path: Path) -> None:
    broken: Path = tmp_path / "matches.sqlite3"
    broken.write_text("this is not a database", encoding="utf-8")
    app: GuiApp = GuiApp(lambda _: new_match(26), None, RushingClock(), MatchHistory(broken))
    app.draw(pygame.Surface(SIZE))
    click(app, button(app, Command.HISTORY))
    assert app.panel_lines[0].startswith("Cannot open scorebook:")


def tables_drawn(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Card, ...]]:
    """Record the table cards of every playing screen drawn from now on."""
    tables: list[tuple[Card, ...]] = []
    real_draw = TablePainter.draw

    def recording(painter: TablePainter, surface: pygame.Surface, state: TableState) -> None:
        tables.append(state.view.table_cards)
        real_draw(painter, surface, state)

    monkeypatch.setattr(TablePainter, "draw", recording)
    return tables


def test_while_a_played_card_flies_the_table_waits_for_it(monkeypatch: pytest.MonkeyPatch) -> None:
    app, clock = app_with_clock()
    press(app, pygame.K_SPACE)
    clock.wait()
    table: tuple[Card, ...] = app.match.view.table_cards
    position: int = next(
        index
        for index, card in enumerate(app.match.view.hand)
        if len(find_capture(card, table).captured) < len(table)  # something stays on the table
    )
    press(app, pygame.K_1 + position)
    press(app, pygame.K_RETURN)
    tables: list[tuple[Card, ...]] = tables_drawn(monkeypatch)
    app.draw(pygame.Surface(SIZE))
    assert tables[-1] == ()  # the effect draws the table as it was, under the flying card
    press(app, pygame.K_p)
    clock.wait()  # paused: the card is still in the air
    press(app, pygame.K_ESCAPE)
    app.draw(pygame.Surface(SIZE))
    assert tables[-1] == ()
    clock.wait(FLIGHT_SECONDS)
    app.draw(pygame.Surface(SIZE))
    assert tables[-1] == app.match.view.table_cards != ()


def test_leaving_a_match_stops_its_moving_cards() -> None:
    app, _ = app_with_clock()
    press(app, pygame.K_p)
    click(app, button(app, Command.MAIN_MENU))
    click(app, button(app, Command.LEAVE_NOW))
    app.draw(pygame.Surface(SIZE))
    assert app.in_menu
