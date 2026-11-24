"""The game window: it opens, turns clicks and keys into match actions, and draws each frame.

``GuiApp`` owns the window and the frame loop and nothing else. What happens in the game is
decided by ``play.match.Match``; what the screen looks like is decided by the painters. Each
event becomes one call on the match, and each frame draws the match's current stage.

The painters are made again only when the window changes size, because they keep pictures
(the tray, the cards, rendered text) made for one size.
"""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import Enum, auto

import pygame

from basra.core.constants import CARDS_PER_DEAL
from basra.gui import theme
from basra.gui.assets import Fonts
from basra.gui.handover import HandoverPainter, flip_duration, swap_duration
from basra.gui.layout import Layout, Point, card_index_at
from basra.gui.motion import Animation
from basra.gui.screens import ScreenPainter
from basra.gui.table_painter import HandShown, TablePainter, TableState
from basra.gui.tray import TrayBackground
from basra.play.match import Match, Stage
from basra.play.messages import reveal_line, thinking_line
from basra.play.settings import Settings

logger: logging.Logger = logging.getLogger(__name__)

WINDOW_TITLE: str = "Basra"
FRAMES_PER_SECOND: int = 60
WINDOW_SHARE: float = 0.9
"""The first window fills this share of the desktop, keeping the design's proportions."""
LEFT_BUTTON: int = 1
BOT_THINK_SECONDS: float = 0.9
"""How long a bot seems to think before its card is played, so people can follow it."""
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

    @classmethod
    def for_size(cls, size: tuple[int, int]) -> _Painters:
        layout: Layout = Layout(*size)
        tray: TrayBackground = TrayBackground(layout)
        fonts: Fonts = Fonts.for_layout(layout)
        table: TablePainter = TablePainter(layout, tray, fonts)
        return cls(
            layout, table, ScreenPainter(layout, tray, fonts), HandoverPainter(layout, table.cards)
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


class GuiApp:
    """The window of a game for two players sharing one computer.

    Args:
        new_match: Makes a new match; called at the start and for every new game.
        settings: How the game is shown; the keys N and F11 change it while playing.
        clock: Returns the time in seconds; tests pass a clock they control.
    """

    def __init__(
        self,
        new_match: Callable[[], Match],
        settings: Settings | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._new_match: Callable[[], Match] = new_match
        self._match: Match = new_match()
        self._settings: Settings = settings if settings is not None else Settings()
        self._clock: Callable[[], float] = clock
        self._running: bool = True
        self._painters: _Painters | None = None
        self._screen: pygame.Surface | None = None
        self._motion: _Motion | None = None
        self._bot_wait: Animation | None = None
        """While a bot seems to think: when its card will be played."""

    @property
    def match(self) -> Match:
        """The match being played."""
        return self._match

    @property
    def running(self) -> bool:
        """False once the players have closed the window."""
        return self._running

    @property
    def settings(self) -> Settings:
        """How the game is shown now."""
        return self._settings

    @property
    def is_moving(self) -> bool:
        """True while the hands are changing places or turning over."""
        return self._current_motion() is not None

    def run(self) -> None:
        """Open the window and play until it is closed."""
        # On Windows with display scaling, this keeps text sharp instead of blurred.
        os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption(WINDOW_TITLE)
        self._open_window()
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
        if self._settings.full_screen:
            self._screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            desktop: tuple[int, int] = pygame.display.get_desktop_sizes()[0]
            self._screen = pygame.display.set_mode(first_window_size(desktop), pygame.RESIZABLE)
        logger.info(
            "%s at %d x %d",
            "Full screen" if self._settings.full_screen else "Window",
            *self._screen.get_size(),
        )

    def update(self) -> None:
        """Move the game on by itself: a bot plays once its thinking time is over."""
        if self._match.stage is not Stage.BOT_TURN:
            self._bot_wait = None
            return
        now: float = self._clock()
        if self._bot_wait is None:
            self._bot_wait = Animation(now, BOT_THINK_SECONDS)
        elif self._bot_wait.is_done(now):
            self._bot_wait = None
            self._match.play_bot_turn()

    def handle(self, event: pygame.event.Event) -> None:
        """React to one window event.

        Args:
            event: A quit, key or mouse event; others are ignored.
        """
        if event.type == pygame.QUIT:
            self._running = False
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
        stage: Stage = self._match.stage
        if stage is Stage.TURN:
            self._draw_turn(surface, painters)
        elif stage is Stage.BOT_TURN:
            painters.table.draw(surface, self._bot_turn_state())
        elif stage is Stage.COVER:
            self._draw_handover(surface, painters)
        elif stage is Stage.HAND_OVER:
            painters.screens.draw_hand_over(surface, self._match)
        else:
            painters.screens.draw_game_over(surface, self._match)

    # --- Input --------------------------------------------------------------

    def _on_key(self, key: int) -> None:
        """Choose, move the choice, play, or go on, depending on the key and the stage."""
        if key == pygame.K_n:
            self._settings = replace(self._settings, card_names=not self._settings.card_names)
        elif key == pygame.K_F11:
            self._settings = replace(self._settings, full_screen=not self._settings.full_screen)
            if self._screen is not None:  # only once the window is open
                self._open_window()
        elif self._current_motion() is not None:
            self._motion = None  # any other key skips the movement
        elif self._match.stage is not Stage.TURN:
            if key in _GO_ON_KEYS:
                self._go_on()
        elif key in _CHOICE_KEYS:
            self._match.select(_CHOICE_KEYS[key])
        elif key in _STEP_KEYS:
            self._step_choice(_STEP_KEYS[key])
        elif key in _GO_ON_KEYS:
            self._play()
        elif key == pygame.K_ESCAPE:
            self._match.select(None)

    def _step_choice(self, step: int) -> None:
        """Move the choice one card left or right, wrapping around the hand."""
        count: int = len(self._match.view.hand)
        selected: int | None = self._match.selected
        self._match.select(0 if selected is None else (selected + step) % count)

    def _card_at(self, point: Point) -> int | None:
        """The hand card under the pointer during a turn, or ``None``."""
        if self._match.stage is not Stage.TURN or self._painters is None or self.is_moving:
            return None
        rects: list[pygame.Rect] = self._painters.layout.hand_hit_rects(len(self._match.view.hand))
        return card_index_at(rects, point)

    def _on_point(self, point: Point) -> None:
        """Pointing at a card chooses it; moving off the cards clears the choice."""
        if self._match.stage is not Stage.TURN:
            return
        pointed: int | None = self._card_at(point)
        if pointed != self._match.selected:
            self._match.select(pointed)

    def _on_click(self, point: Point) -> None:
        """During a turn, one click on a card plays it; on other screens a click goes on."""
        if self._current_motion() is not None:
            self._motion = None  # a click skips the movement
            return
        if self._match.stage is not Stage.TURN:
            self._go_on()
            return
        clicked: int | None = self._card_at(point)
        if clicked is not None:
            self._match.select(clicked)
            self._play()

    def _play(self) -> None:
        """Play the chosen card; if the next player takes over, the hands change places."""
        if self._match.play_selected() is None or self._match.stage is not Stage.COVER:
            return
        view = self._match.view
        counts: tuple[int, int] = (view.opponent_card_count, len(view.hand))
        self._motion = _Motion(
            _Move.SWAP, Animation(self._clock(), swap_duration(max(counts))), counts
        )

    def _go_on(self) -> None:
        """Leave a screen that waits for the players; after the winner, start a new game.

        On the hand-over, the next player's cards turn face up.
        """
        if self._match.stage is Stage.GAME_OVER:
            self._match = self._new_match()
            logger.info("New game")
            return
        revealing: bool = self._match.stage is Stage.COVER
        self._match.confirm()
        if revealing:
            duration: float = flip_duration(len(self._match.view.hand))
            self._motion = _Motion(_Move.FLIP, Animation(self._clock(), duration))

    def _current_motion(self) -> _Motion | None:
        """The movement still in progress, forgetting one that has ended."""
        if self._motion is not None and self._motion.animation.is_done(self._clock()):
            self._motion = None
        return self._motion

    # --- Drawing ------------------------------------------------------------

    def _painters_for(self, size: tuple[int, int]) -> _Painters:
        """Return the painters for this window size, making them if the size changed."""
        if (
            self._painters is None
            or (self._painters.layout.width, self._painters.layout.height) != size
        ):
            self._painters = _Painters.for_size(size)
            logger.debug("Painters made for %d x %d", *size)
        return self._painters

    def _table_state(self) -> TableState:
        """What the playing screen shows for the current turn."""
        return TableState(
            view=self._match.view,
            names=self._match.names,
            selected=self._match.selected,
            last_move=self._match.last_move,
            show_card_names=self._settings.card_names,
            hint=TURN_HINT,
            hints=self._settings.capture_hints,
        )

    def _bot_turn_state(self) -> TableState:
        """A bot's turn, seen from the side of the person at the screen."""
        name: str = self._match.current_name
        return TableState(
            view=self._match.screen_view,
            names=self._match.names,
            last_move=self._match.last_move,
            show_card_names=self._settings.card_names,
            banner=thinking_line(name),
            turn_seat=self._match.current_seat,
        )

    def _draw_turn(self, surface: pygame.Surface, painters: _Painters) -> None:
        """The playing screen; while the hand turns over, its cards are drawn turning."""
        motion: _Motion | None = self._current_motion()
        if motion is None:
            painters.table.draw(surface, self._table_state())
            return
        state: TableState = replace(self._table_state(), selected=None, hand_shown=HandShown.HIDDEN)
        painters.table.draw(surface, state)
        seconds: float = self._clock() - motion.animation.start
        painters.handover.draw_flip(surface, seconds, self._match.view.hand)

    def _draw_handover(self, surface: pygame.Surface, painters: _Painters) -> None:
        """Between turns: the hands change places, then wait face down for a click.

        Nothing here draws a face of either hand.
        """
        motion: _Motion | None = self._current_motion()
        base: TableState = replace(self._table_state(), selected=None, hint=None)
        if motion is not None and motion.move is _Move.SWAP:
            hidden: TableState = replace(base, hand_shown=HandShown.HIDDEN, opponent_shown=False)
            painters.table.draw(surface, hidden)
            seconds: float = self._clock() - motion.animation.start
            painters.handover.draw_swap(surface, seconds, motion.counts)
            return
        waiting: TableState = replace(
            base,
            hand_shown=HandShown.FACE_DOWN,
            banner=reveal_line(self._match.current_name),
        )
        painters.table.draw(surface, waiting)
