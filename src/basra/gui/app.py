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
from collections.abc import Callable
from dataclasses import dataclass, replace

import pygame

from basra.core.constants import CARDS_PER_DEAL
from basra.gui import theme
from basra.gui.assets import Fonts
from basra.gui.layout import Layout, Point, card_index_at
from basra.gui.screens import ScreenPainter
from basra.gui.table_painter import TablePainter, TableState
from basra.gui.tray import TrayBackground
from basra.play.match import Match, Stage
from basra.play.settings import Settings

logger: logging.Logger = logging.getLogger(__name__)

WINDOW_TITLE: str = "Basra"
FRAMES_PER_SECOND: int = 60
WINDOW_SHARE: float = 0.9
"""The first window fills this share of the desktop, keeping the design's proportions."""
LEFT_BUTTON: int = 1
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

    @classmethod
    def for_size(cls, size: tuple[int, int]) -> _Painters:
        layout: Layout = Layout(*size)
        tray: TrayBackground = TrayBackground(layout)
        fonts: Fonts = Fonts.for_layout(layout)
        return cls(layout, TablePainter(layout, tray, fonts), ScreenPainter(layout, tray, fonts))


class GuiApp:
    """The window of a game for two players sharing one computer.

    Args:
        new_match: Makes a new match; called at the start and for every new game.
        settings: How the game is shown; the keys N and F11 change it while playing.
    """

    def __init__(self, new_match: Callable[[], Match], settings: Settings | None = None) -> None:
        self._new_match: Callable[[], Match] = new_match
        self._match: Match = new_match()
        self._settings: Settings = settings if settings is not None else Settings()
        self._running: bool = True
        self._painters: _Painters | None = None
        self._screen: pygame.Surface | None = None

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
            painters.table.draw(surface, self._table_state())
        elif stage is Stage.COVER:
            painters.screens.draw_cover(surface, self._match)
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
        elif self._match.stage is not Stage.TURN:
            if key in _GO_ON_KEYS:
                self._go_on()
        elif key in _CHOICE_KEYS:
            self._match.select(_CHOICE_KEYS[key])
        elif key in _STEP_KEYS:
            self._step_choice(_STEP_KEYS[key])
        elif key in _GO_ON_KEYS:
            self._match.play_selected()
        elif key == pygame.K_ESCAPE:
            self._match.select(None)

    def _step_choice(self, step: int) -> None:
        """Move the choice one card left or right, wrapping around the hand."""
        count: int = len(self._match.view.hand)
        selected: int | None = self._match.selected
        self._match.select(0 if selected is None else (selected + step) % count)

    def _card_at(self, point: Point) -> int | None:
        """The hand card under the pointer during a turn, or ``None``."""
        if self._match.stage is not Stage.TURN or self._painters is None:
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
        if self._match.stage is not Stage.TURN:
            self._go_on()
            return
        clicked: int | None = self._card_at(point)
        if clicked is not None:
            self._match.select(clicked)
            self._match.play_selected()

    def _go_on(self) -> None:
        """Leave a screen that waits for the players; after the winner, start a new game."""
        if self._match.stage is Stage.GAME_OVER:
            self._match = self._new_match()
            logger.info("New game")
        else:
            self._match.confirm()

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
