"""The game window: it opens, turns clicks and keys into match actions, and draws each frame.

``GuiApp`` owns the window and the frame loop and nothing else. What happens in the game is
decided by ``play.match.Match``; what the screen looks like is decided by the painters. Each
event becomes one call on the match, and each frame draws the match's current stage.

The painters are made again only when the window changes size, because they keep pictures
(the tray, the cards, rendered text) made for one size.

A panel (``play.panels``) can cover the game: the pause panel, a question before leaving a
match, the rules, the options, the history. While one is open it takes every click and key,
and the game clock (``play.clock``) stands still, so a bot's thinking time and every
movement wait for it.

A match is saved to the scorebook (``play.history``) once, as soon as its winner is known.
Each deal and each played card moves across the table (``gui.effects``).
"""

from __future__ import annotations

import logging
import os
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from enum import Enum, auto
from uuid import uuid4

import pygame

from basra.core.cards import Card
from basra.core.constants import CARDS_PER_DEAL
from basra.core.game import TurnResult
from basra.core.view import PlayerView
from basra.gui import theme
from basra.gui.assets import Fonts
from basra.gui.audio import CardSounds, Sound, sound_for
from basra.gui.controls import ControlsPainter
from basra.gui.effects import PlayedCard, TableEffect
from basra.gui.handover import HandoverPainter, flip_duration, swap_duration
from basra.gui.layout import Layout, Point, card_index_at
from basra.gui.menu import StartScreen
from basra.gui.motion import Animation
from basra.gui.screens import ScreenPainter
from basra.gui.table_painter import HandShown, TablePainter, TableState
from basra.gui.tray import TrayBackground
from basra.play.clock import PausableClock
from basra.play.history import MatchHistory, record_for
from basra.play.match import Match, Stage
from basra.play.messages import (
    DISCARD_NOTE,
    EMPTY_HISTORY,
    QUICK_RULES,
    history_error_line,
    history_line,
    options_lines,
    reveal_line,
    thinking_line,
)
from basra.play.panels import OPENS, Command, Panel, panel_after_back
from basra.play.settings import Settings, TrayFinish
from basra.play.setup import GameSetup
from basra.play.thinking import BotThinking

logger: logging.Logger = logging.getLogger(__name__)

WINDOW_TITLE: str = "Basra"
FRAMES_PER_SECOND: int = 60
WINDOW_SHARE: float = 0.9
"""The first window fills this share of the desktop, keeping the design's proportions."""
LEFT_BUTTON: int = 1
BOT_THINK_SECONDS: float = 0.9
"""How long a bot seems to think before its card is played, so people can follow it."""
BOT_ANSWER_WAIT: float = 0.005
"""How long a frame waits for a bot's card once the thinking time is over."""
TURN_HINT: str = (
    "Point at a card to see it, click to play it. Keys: 1 to 4 choose, Enter plays, "
    "N shows all card names, F11 switches full screen."
)
_CHOICE_KEYS: dict[int, int] = {
    **{pygame.K_1 + position: position for position in range(CARDS_PER_DEAL)},
    **{pygame.K_KP1 + position: position for position in range(CARDS_PER_DEAL)},
}
_GO_ON_KEYS: frozenset[int] = frozenset({pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE})
_STEP_KEYS: dict[int, int] = {pygame.K_LEFT: -1, pygame.K_RIGHT: 1}


def first_window_size(desktop: tuple[int, int]) -> tuple[int, int]:
    """Choose the first window size: as large as allowed, in the design's proportions.

    Args:
        desktop: The desktop's width and height in pixels.

    Returns:
        The window's width and height.
    """
    scale: float = WINDOW_SHARE * min(
        desktop[0] / theme.DESIGN_WIDTH, desktop[1] / theme.DESIGN_HEIGHT
    )
    return round(theme.DESIGN_WIDTH * scale), round(theme.DESIGN_HEIGHT * scale)


@dataclass(frozen=True, slots=True)
class _Painters:
    """Everything drawn for one window size."""

    layout: Layout
    table: TablePainter
    screens: ScreenPainter
    handover: HandoverPainter
    controls: ControlsPainter
    menu: StartScreen

    @classmethod
    def for_size(cls, size: tuple[int, int], finish: TrayFinish) -> _Painters:
        layout: Layout = Layout(*size)
        tray: TrayBackground = TrayBackground(layout, finish)
        fonts: Fonts = Fonts.for_layout(layout)
        table: TablePainter = TablePainter(layout, tray, fonts)
        return cls(
            layout,
            table,
            ScreenPainter(layout, tray, fonts),
            HandoverPainter(layout, table.cards),
            ControlsPainter(layout, fonts),
            StartScreen(layout, tray, fonts),
        )


class _Move(Enum):
    """The two movements of the hand-over between turns."""

    SWAP = auto()
    """The hands change places, face down."""
    FLIP = auto()
    """The next player's hand turns face up."""


@dataclass(frozen=True, slots=True)
class _Motion:
    """A hand-over movement in progress."""

    move: _Move
    animation: Animation
    counts: tuple[int, int] = (0, 0)
    """For a swap: cards in the hand that leaves and in the hand that arrives."""


@dataclass(frozen=True, slots=True)
class _BotTurn:
    """A bot's turn in progress."""

    wait: Animation
    """The thinking time shown to the players."""
    thinking: BotThinking
    """The bot's choice, made on a worker thread."""


class GuiApp:
    """The window of a game of Basra: the start screen, then the game.

    Args:
        make_match: Makes a match from the choices on the start screen.
        setup: The choices the start screen opens with.
        clock: Returns the real time in seconds; tests pass a clock they control. The game
            reads it through a ``PausableClock``, which stands still while a panel is open.
        history: The scorebook finished matches are saved to, or ``None`` to save nothing,
            as in the tests.
    """

    def __init__(
        self,
        make_match: Callable[[GameSetup], Match],
        setup: GameSetup | None = None,
        clock: Callable[[], float] = time.monotonic,
        history: MatchHistory | None = None,
    ) -> None:
        self._make_match: Callable[[GameSetup], Match] = make_match
        self._setup: GameSetup = setup if setup is not None else GameSetup()
        self._match: Match | None = None
        """The match being played, or ``None`` while the start screen is shown."""
        self._clock: PausableClock = PausableClock(clock)
        self._panel: Panel | None = None
        """The panel over the game, or ``None``."""
        self._sounds: CardSounds = CardSounds()
        self._history: MatchHistory | None = history
        self._history_page: int = 0
        self._history_lines: tuple[str, ...] = ()
        """The History panel's text: the page of the scorebook shown."""
        self._match_id: str = ""
        """A name unique to the current match, so it is saved once."""
        self._is_saved: bool = False
        self._running: bool = True
        self._painters: _Painters | None = None
        self._screen: pygame.Surface | None = None
        self._motion: _Motion | None = None
        self._bot_turn: _BotTurn | None = None
        """While a bot is choosing: its thinking time and its worker thread."""
        self._effect: TableEffect | None = None
        """Cards moving on the table, or ``None``."""

    @property
    def match(self) -> Match:
        """The match being played.

        Raises:
            RuntimeError: While the start screen is shown.
        """
        if self._match is None:
            raise RuntimeError("no match: the start screen is shown")
        return self._match

    @property
    def in_menu(self) -> bool:
        """True while the start screen is shown."""
        return self._match is None

    @property
    def setup(self) -> GameSetup:
        """The choices on the start screen, kept for the next game."""
        return self._setup

    @property
    def running(self) -> bool:
        """False once the players have closed the window."""
        return self._running

    @property
    def settings(self) -> Settings:
        """How the game is shown now."""
        return self._setup.settings

    @property
    def panel(self) -> Panel | None:
        """The panel over the game, or ``None`` when nothing covers it."""
        return self._panel

    @property
    def is_moving(self) -> bool:
        """True while the hands are changing places or turning over."""
        return self._current_motion() is not None

    def start_game(self) -> None:
        """Leave the start screen and begin a match with its choices."""
        self._match = self._make_match(self._setup)
        self._match_id = uuid4().hex
        self._is_saved = False
        self._motion = None
        self._bot_turn = None
        self._effect = TableEffect(self._clock.now())
        self._sound(Sound.DEAL)
        logger.info("New game: %s", " against ".join(self.match.names))

    def run(self) -> None:
        """Open the window and play until it is closed."""
        # On Windows with display scaling, this keeps text sharp instead of blurred.
        os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption(WINDOW_TITLE)
        self._open_window()
        pygame.key.start_text_input()  # names are typed on the start screen
        clock: pygame.time.Clock = pygame.time.Clock()
        while self._running:
            for event in pygame.event.get():
                self.handle(event)
            self.update()
            if self._screen is not None:
                self.draw(self._screen)
            pygame.display.flip()
            clock.tick(FRAMES_PER_SECOND)

    def _open_window(self) -> None:
        """Open the window full screen or as a large window, as the settings say."""
        if self.settings.full_screen:
            self._screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            desktop: tuple[int, int] = pygame.display.get_desktop_sizes()[0]
            self._screen = pygame.display.set_mode(first_window_size(desktop), pygame.RESIZABLE)
        logger.info(
            "%s at %d x %d",
            "Full screen" if self.settings.full_screen else "Window",
            *self._screen.get_size(),
        )

    def update(self) -> None:
        """Move the game on by itself: a bot plays once it has chosen and its time is over.

        The bot chooses on a worker thread (``play.thinking``), so the window keeps drawing
        and answering events while an AI waits for the network. While a panel is open the
        bot may go on choosing, but its card waits: only the match that asked plays it, and
        only once the game goes on.
        """
        if self._panel is not None:
            return
        match: Match | None = self._match
        if match is None or match.stage is not Stage.BOT_TURN:
            self._bot_turn = None
            return
        now: float = self._clock.now()
        if self._bot_turn is None:
            thinking: BotThinking = BotThinking(match.bot_choice, match.view.hand[0])
            self._bot_turn = _BotTurn(Animation(now, BOT_THINK_SECONDS), thinking)
            return
        if not self._bot_turn.wait.is_done(now):
            return
        card: Card | None = self._bot_turn.thinking.result(BOT_ANSWER_WAIT)
        if card is not None:
            self._bot_turn = None
            before: PlayerView = match.view
            self._after_play(match.play_bot_card(card), before)

    def handle(self, event: pygame.event.Event) -> None:
        """React to one window event.

        Args:
            event: A quit, key or mouse event; others are ignored.
        """
        if event.type == pygame.QUIT:
            self._running = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            self._on_key(event.key)  # full screen switches on every screen
        elif self._on_controls(event):
            return  # a panel or a button took the event
        elif self._match is None:
            self._handle_menu(event)
        elif event.type == pygame.KEYDOWN:
            self._on_key(event.key)
        elif event.type == pygame.MOUSEMOTION:
            self._on_point(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == LEFT_BUTTON:
            self._on_click(event.pos)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the match's current stage, filling the surface.

        Args:
            surface: The window surface, or any surface of the window's size.
        """
        painters: _Painters = self._painters_for(surface.get_size())
        if self._panel is None and self._match is None:
            painters.menu.draw(surface)
        elif self._panel is None:
            self._draw_match(surface, painters)
        painters.controls.draw(surface, self._panel, self.in_menu, self.panel_lines)

    def _draw_match(self, surface: pygame.Surface, painters: _Painters) -> None:
        """Draw the match's current stage, and any cards moving over it.

        While a played card flies, the table under it is drawn by the effect, as it was
        before the play, so the card does not appear in its new place before it lands.
        """
        effect: TableEffect | None = self._current_effect()
        now: float = self._clock.now()
        if effect is not None and effect.is_flying(now):
            painters.table.draw(surface, self._flight_state())
        else:
            self._draw_stage(surface, painters)
        if effect is not None:
            effect.draw(surface, painters.table.cards, painters.layout, now)

    def _draw_stage(self, surface: pygame.Surface, painters: _Painters) -> None:
        """Draw the match's current stage."""
        stage: Stage = self.match.stage
        if stage is Stage.TURN:
            self._draw_turn(surface, painters)
        elif stage is Stage.BOT_TURN:
            painters.table.draw(surface, self._bot_turn_state())
        elif stage is Stage.COVER:
            self._draw_handover(surface, painters)
        elif stage is Stage.HAND_OVER:
            painters.screens.draw_hand_over(surface, self.match)
        else:
            painters.screens.draw_game_over(surface, self.match)

    # --- Panels and buttons -------------------------------------------------

    def _on_controls(self, event: pygame.event.Event) -> bool:
        """Give an event to the panels and buttons first.

        While a panel is open it takes every event, so nothing reaches the game behind it.

        Returns:
            True if the event was used here and must go no further.
        """
        if event.type == pygame.KEYDOWN:
            if self._panel is not None and event.key == pygame.K_ESCAPE:
                self._command(Command.BACK)
                return True
            if self._panel is None and not self.in_menu and event.key == pygame.K_p:
                self._command(Command.PAUSE)
                return True
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == LEFT_BUTTON:
            command: Command | None = self._button_at(event.pos)
            if command is not None:
                self._command(command)
                return True
        return self._panel is not None

    def _button_at(self, point: Point) -> Command | None:
        """The button under the pointer, or ``None``."""
        if self._painters is None:
            return None
        buttons: dict[Command, pygame.Rect] = self._painters.controls.buttons(
            self._panel, self.in_menu
        )
        return next(
            (command for command, rect in buttons.items() if rect.collidepoint(point)), None
        )

    def _command(self, command: Command) -> None:
        """Carry out what a button says."""
        if command in OPENS:
            self._open(OPENS[command])
            return
        match command:
            case Command.RESUME:
                self._open(None)
            case Command.BACK if self._panel is not None:
                self._open(panel_after_back(self._panel, self.in_menu))
            case Command.RESTART_NOW:
                self._open(None)
                self.start_game()
            case Command.LEAVE_NOW:
                self._open(None)
                self._back_to_start_screen()
            case Command.QUIT:
                self._running = False
            case Command.TRAY:
                self._change_settings(replace(self.settings, tray=self.settings.tray.following()))
                self._painters = None  # the tray is drawn once per size, so draw it again
            case Command.SOUND:
                self._change_settings(self.settings.switched("sound"))
                self._sound(Sound.PLAY)  # turning it on plays a sample
            case Command.HISTORY:
                self._show_history_page(0)
                self._open(Panel.HISTORY)
            case Command.NEWER:
                self._show_history_page(self._history_page - 1)
            case Command.OLDER:
                self._show_history_page(self._history_page + 1)

    def _open(self, panel: Panel | None) -> None:
        """Show a panel, or close it with ``None``; the clock stands still while one is open."""
        self._panel = panel
        if panel is None:
            self._clock.resume()
        else:
            self._clock.pause()

    @property
    def panel_lines(self) -> tuple[str, ...]:
        """The text of the open panel as it is drawn, one line each; empty without a panel."""
        if self._panel is Panel.RULES:
            return QUICK_RULES
        if self._panel in (Panel.RESTART, Panel.LEAVE):
            return (DISCARD_NOTE,)
        if self._panel is Panel.OPTIONS:
            return options_lines(self.settings)
        if self._panel is Panel.HISTORY:
            return self._history_lines
        return ()

    def _show_history_page(self, number: int) -> None:
        """Read a page of the scorebook; past the oldest match, the last page stays shown."""
        number = max(0, number)
        try:
            records = self._history.page(number) if self._history is not None else ()
        except sqlite3.Error as error:
            self._history_lines = (history_error_line(error),)
            return
        if records or number == 0:
            self._history_page = number
            self._history_lines = tuple(history_line(record) for record in records) or (
                EMPTY_HISTORY,
            )

    def _back_to_start_screen(self) -> None:
        """End the match and show the start screen with the last choices."""
        self._match = None
        self._motion = None
        self._bot_turn = None
        self._effect = None
        if self._painters is not None:
            self._painters.menu.begin(self._setup)

    # --- Input --------------------------------------------------------------

    def _on_key(self, key: int) -> None:
        """Choose, move the choice, play, or go on, depending on the key and the stage."""
        if key == pygame.K_n:
            self._change_settings(replace(self.settings, card_names=not self.settings.card_names))
        elif key == pygame.K_F11:
            self._change_settings(replace(self.settings, full_screen=not self.settings.full_screen))
            if self._screen is not None:  # only once the window is open
                self._open_window()
        elif self._current_motion() is not None:
            self._motion = None  # any other key skips the movement
        elif self.match.stage is not Stage.TURN:
            if key in _GO_ON_KEYS:
                self._go_on()
        elif key in _CHOICE_KEYS:
            self.match.select(_CHOICE_KEYS[key])
        elif key in _STEP_KEYS:
            self._step_choice(_STEP_KEYS[key])
        elif key in _GO_ON_KEYS:
            self._play()
        elif key == pygame.K_ESCAPE:
            self.match.select(None)

    def _handle_menu(self, event: pygame.event.Event) -> None:
        """Typing, clicking and keys on the start screen."""
        if self._painters is None:
            return
        menu: StartScreen = self._painters.menu
        if event.type == pygame.TEXTINPUT:
            menu.type_text(event.text)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE:
                menu.erase()
            elif event.key == pygame.K_TAB:
                menu.next_field()
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._setup = menu.setup
                self.start_game()
                return
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == LEFT_BUTTON:
            starting: bool = menu.click(event.pos)
            self._setup = menu.setup
            if starting:
                self.start_game()
            return
        self._setup = menu.setup

    def _change_settings(self, settings: Settings) -> None:
        """Keep new settings for this game and the next, and show them on the start screen."""
        self._setup = replace(self._setup, settings=settings)
        if self._painters is not None:
            self._painters.menu.change_settings(settings)

    def _step_choice(self, step: int) -> None:
        """Move the choice one card left or right, wrapping around the hand."""
        count: int = len(self.match.view.hand)
        selected: int | None = self.match.selected
        self.match.select(0 if selected is None else (selected + step) % count)

    def _card_at(self, point: Point) -> int | None:
        """The hand card under the pointer during a turn, or ``None``."""
        if self.match.stage is not Stage.TURN or self._painters is None or self.is_moving:
            return None
        rects: list[pygame.Rect] = self._painters.layout.hand_hit_rects(len(self.match.view.hand))
        return card_index_at(rects, point)

    def _on_point(self, point: Point) -> None:
        """Pointing at a card chooses it; moving off the cards clears the choice."""
        if self.match.stage is not Stage.TURN:
            return
        pointed: int | None = self._card_at(point)
        if pointed != self.match.selected:
            self.match.select(pointed)

    def _on_click(self, point: Point) -> None:
        """During a turn, one click on a card plays it; on other screens a click goes on."""
        if self._current_motion() is not None:
            self._motion = None  # a click skips the movement
            return
        if self.match.stage is not Stage.TURN:
            self._go_on()
            return
        clicked: int | None = self._card_at(point)
        if clicked is not None:
            self.match.select(clicked)
            self._play()

    def _play(self) -> None:
        """Play the chosen card; if the next player takes over, the hands change places."""
        before: PlayerView = self.match.view
        result: TurnResult | None = self.match.play_selected()
        self._after_play(result, before)
        if result is None or self.match.stage is not Stage.COVER:
            return
        view = self.match.view
        counts: tuple[int, int] = (view.opponent_card_count, len(view.hand))
        self._motion = _Motion(
            _Move.SWAP, Animation(self._clock.now(), swap_duration(max(counts))), counts
        )

    def _go_on(self) -> None:
        """Leave a screen that waits for the players; after the winner, start a new game.

        On the hand-over, the next player's cards turn face up.
        """
        if self.match.stage is Stage.GAME_OVER:
            self._back_to_start_screen()
            return
        revealing: bool = self.match.stage is Stage.COVER
        hand_number: int = self.match.hand_number
        self.match.confirm()
        if self.match.hand_number != hand_number:  # the next hand was dealt
            self._effect = TableEffect(self._clock.now())
            self._sound(Sound.DEAL)
        if revealing:
            duration: float = flip_duration(len(self.match.view.hand))
            self._motion = _Motion(_Move.FLIP, Animation(self._clock.now(), duration))

    def _after_play(self, result: TurnResult | None, before: PlayerView) -> None:
        """What follows a card played by a person or a bot.

        The card flies to the table, its sound plays, and a won match is saved.

        Args:
            result: What the card did, or ``None`` if no card was played.
            before: The view of the player who played, from just before the card.
        """
        if result is None:
            return
        from_top: bool = self.match.is_bot(result.seat) and result.seat != self.match.screen_seat
        played: PlayedCard = PlayedCard(result, before, from_top)
        self._effect = TableEffect.after_play(self._clock.now(), played)
        self._sound(sound_for(result))
        if self.match.winner_name is not None:
            self._save_match()

    def _save_match(self) -> None:
        """Save the finished match to the scorebook, once; a failure is only logged."""
        if self._history is None or self._is_saved:
            return
        try:
            ended: datetime = datetime.now().astimezone()
            self._history.save(self._match_id, record_for(self.match, self._setup, ended))
        except (OSError, sqlite3.Error) as error:
            logger.warning("Could not save this match: %s", error)
            return
        self._is_saved = True
        logger.info("Match saved to %s", self._history.path)

    def _sound(self, sound: Sound) -> None:
        """Play a sound if sound is on; turn sound off if this computer cannot play it."""
        if self.settings.sound and not self._sounds.play(sound):
            self._change_settings(replace(self.settings, sound=False))

    def _current_effect(self) -> TableEffect | None:
        """The cards still moving on the table, forgetting an effect that has ended."""
        if self._effect is not None and self._effect.is_over(self._clock.now()):
            self._effect = None
        return self._effect

    def _current_motion(self) -> _Motion | None:
        """The movement still in progress, forgetting one that has ended."""
        if self._motion is not None and self._motion.animation.is_done(self._clock.now()):
            self._motion = None
        return self._motion

    # --- Drawing ------------------------------------------------------------

    def _painters_for(self, size: tuple[int, int]) -> _Painters:
        """Return the painters for this window size, making them if the size changed."""
        if (
            self._painters is None
            or (self._painters.layout.width, self._painters.layout.height) != size
        ):
            self._painters = _Painters.for_size(size, self.settings.tray)
            self._painters.menu.begin(self._setup)
            logger.debug("Painters made for %d x %d", *size)
        return self._painters

    def _table_state(self) -> TableState:
        """What the playing screen shows for the current turn."""
        return TableState(
            view=self.match.view,
            names=self.match.names,
            selected=self.match.selected,
            last_move=self.match.last_move,
            show_card_names=self.settings.card_names,
            hint=TURN_HINT,
            hints=self.settings.capture_hints,
        )

    def _flight_state(self) -> TableState:
        """The playing screen under a flying card: without its table cards.

        Between turns the hand at the bottom is drawn face down, as the hands are changing
        places while the card flies.
        """
        state: TableState = (
            self._bot_turn_state() if self.match.stage is Stage.BOT_TURN else self._table_state()
        )
        empty_table: PlayerView = replace(state.view, table_cards=())
        state = replace(state, view=empty_table, selected=None, hint=None)
        if self.match.stage is Stage.COVER:
            state = replace(state, hand_shown=HandShown.FACE_DOWN)
        return state

    def _bot_turn_state(self) -> TableState:
        """A bot's turn, seen from the side of the person at the screen."""
        name: str = self.match.current_name
        return TableState(
            view=self.match.screen_view,
            names=self.match.names,
            last_move=self.match.last_move,
            show_card_names=self.settings.card_names,
            banner=thinking_line(name),
            turn_seat=self.match.current_seat,
        )

    def _draw_turn(self, surface: pygame.Surface, painters: _Painters) -> None:
        """The playing screen; while the hand turns over, its cards are drawn turning."""
        motion: _Motion | None = self._current_motion()
        if motion is None:
            painters.table.draw(surface, self._table_state())
            return
        state: TableState = replace(self._table_state(), selected=None, hand_shown=HandShown.HIDDEN)
        painters.table.draw(surface, state)
        seconds: float = self._clock.now() - motion.animation.start
        painters.handover.draw_flip(surface, seconds, self.match.view.hand)

    def _draw_handover(self, surface: pygame.Surface, painters: _Painters) -> None:
        """Between turns: the hands change places, then wait face down for a click.

        Nothing here draws a face of either hand.
        """
        motion: _Motion | None = self._current_motion()
        base: TableState = replace(self._table_state(), selected=None, hint=None)
        if motion is not None and motion.move is _Move.SWAP:
            hidden: TableState = replace(base, hand_shown=HandShown.HIDDEN, opponent_shown=False)
            painters.table.draw(surface, hidden)
            seconds: float = self._clock.now() - motion.animation.start
            painters.handover.draw_swap(surface, seconds, motion.counts)
            return
        waiting: TableState = replace(
            base,
            hand_shown=HandShown.FACE_DOWN,
            banner=reveal_line(self.match.current_name),
        )
        painters.table.draw(surface, waiting)
