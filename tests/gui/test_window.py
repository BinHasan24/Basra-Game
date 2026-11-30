"""Tests for the game window (gui/app.py): events become match actions, every stage is drawn."""

from __future__ import annotations

import random
import threading
import time

import pygame
import pytest

from basra.bots.base import BasraBot
from basra.bots.medium import MediumBot
from basra.core.cards import Card
from basra.core.game import BasraGame
from basra.core.view import PlayerView
from basra.gui import app as window
from basra.gui import theme
from basra.gui.app import GuiApp, first_window_size
from basra.gui.cards import CardRenderer
from basra.gui.layout import Layout
from basra.play.match import Match, Stage
from basra.play.settings import Settings
from basra.play.setup import GameSetup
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
