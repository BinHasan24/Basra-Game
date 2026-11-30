"""The start screen: both players' names and kinds, the points to win, and the settings.

The screen edits a ``GameSetup`` and nothing else. Every control is listed once, with its
rectangle, by ``StartScreen.controls``; drawing and clicking both use that list, so what is
drawn and what can be clicked never drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum, auto

import pygame

from basra.bots.ai_client import AiConfig
from basra.bots.factory import LEVEL_NOTES, Level
from basra.core.constants import MAX_WINNING_SCORE
from basra.gui import theme
from basra.gui.assets import Fonts
from basra.gui.layout import Box, Layout, Point
from basra.gui.table_painter import TITLE_ARABIC
from basra.gui.text import TextCache, wrap
from basra.gui.tray import TrayBackground
from basra.play.settings import Settings
from basra.play.setup import NAME_LENGTH, WINNING_CHOICES, GameSetup, SeatChoice, SeatKind

SCREEN_TITLE: str = "New game"
POINTS_HEADING: str = "Points to win"
POINTS_NOTE: str = (
    "Both players agree on this before the first deal. Basra is usually played to 101."
)
OTHER_POINTS: str = "Other..."
START_LABEL: str = "Start game"
START_HINT: str = "Enter starts, Tab moves between names"
PERSON_NOTE: str = "A person at this computer."
EXTERNAL_NOTE: str = "Plays {bot}, the bot loaded with --bot-file."
AI_NOTE: str = "Asks {model}. If no card comes in {seconds:g} seconds, the hard computer plays it."
NO_AI_NOTE: str = (
    "No AI is set up on this computer, so the hard computer plays this seat. "
    'README.md, "Player vs AI", says how to set it up.'
)
POINTS_DIGITS: int = len(str(MAX_WINNING_SCORE))
TOGGLES: tuple[tuple[str, str, str], ...] = (
    ("capture_hints", "Capture hints", "Point at a card to see what it takes"),
    ("card_names", "Card names", "English name under each card"),
    ("full_screen", "Full screen", "F11 switches at any time"),
)
"""Each setting: its field in ``Settings``, its label, and its note."""


def ai_note(config: AiConfig | None) -> str:
    """The note under an AI seat: which model it asks, or that no AI is set up.

    Args:
        config: The AI settings, or ``None``.

    Returns:
        One or two sentences for the start screen. The key is never part of them.
    """
    if config is None:
        return NO_AI_NOTE
    return AI_NOTE.format(model=config.description, seconds=config.timeout)


class Control(Enum):
    """The kinds of things on the start screen that react to a click."""

    NAME = auto()
    KIND = auto()
    LEVEL = auto()
    POINTS = auto()
    OTHER_POINTS = auto()
    TOGGLE = auto()
    START = auto()


type ControlValue = int | str | SeatKind | Level | tuple[int, SeatKind] | tuple[int, Level] | None


@dataclass(frozen=True, slots=True)
class Spot:
    """One clickable control and where it is.

    Attributes:
        control: What kind of control it is.
        value: What it sets: a seat, a kind, a level, points, or a setting's field name.
        rect: Where it is drawn, in window pixels.
    """

    control: Control
    value: ControlValue
    rect: pygame.Rect


class StartScreen:
    """Draws the start screen and edits the setup it holds.

    Args:
        layout: The window geometry.
        tray: The background, shared with the other screens.
        fonts: The fonts of this layout.
    """

    def __init__(self, layout: Layout, tray: TrayBackground, fonts: Fonts) -> None:
        self._layout: Layout = layout
        self._tray: TrayBackground = tray
        self._fonts: Fonts = fonts
        self._text: TextCache = TextCache()
        self._setup: GameSetup = GameSetup()
        self._focus: int | None = 0
        """The seat whose name is being typed, or ``None``."""
        self._other_text: str = ""
        self._typing_points: bool = False
        self._shade: pygame.Surface = pygame.Surface((layout.width, layout.height))
        self._shade.fill(theme.SHADOW)
        self._shade.set_alpha(theme.MENU_SHADE_ALPHA)

    @property
    def setup(self) -> GameSetup:
        """The choices so far."""
        return self._setup

    def begin(self, setup: GameSetup) -> None:
        """Show these choices, e.g. those of the last game, with the first name to type.

        Args:
            setup: The choices to start from.
        """
        self._setup = setup
        self._focus = 0
        self._typing_points = False
        points: int = setup.winning_score
        self._other_text = "" if points in WINNING_CHOICES else str(points)

    @property
    def focus(self) -> int | None:
        """The seat whose name is being typed, or ``None``."""
        return self._focus

    # --- Geometry ------------------------------------------------------------

    def controls(self) -> list[Spot]:
        """Every clickable control, with its rectangle, in drawing order.

        Returns:
            The controls for the current choices: the level chips appear only for a
            computer seat.
        """
        spots: list[Spot] = []
        for seat in range(len(self._setup.seats)):
            spots.extend(self._seat_controls(seat))
        left, top = self._inside(theme.MENU_GAME_BOX, theme.MENU_CHIPS_TOP)
        for points in WINNING_CHOICES:
            spots.append(Spot(Control.POINTS, points, self._chip(str(points), (left, top))))
            left = spots[-1].rect.right + self._layout.px(theme.MENU_CHIP_GAP)
        other: pygame.Rect = self._chip(OTHER_POINTS, (left, top))
        spots.append(Spot(Control.OTHER_POINTS, None, other))
        for row, (name, _, _) in enumerate(TOGGLES):
            spots.append(Spot(Control.TOGGLE, name, self._toggle_rect(row)))
        spots.append(Spot(Control.START, None, self._layout.rect(theme.MENU_START)))
        return spots

    def _seat_controls(self, seat: int) -> list[Spot]:
        """The name box, the kind chips and, for a computer, the level chips of a seat."""
        box: Box = theme.MENU_SEAT_BOXES[seat]
        left, top = self._inside(box, theme.MENU_NAME_TOP)
        width: int = self._layout.px(box[2] - 2 * theme.MENU_PADDING)
        spots: list[Spot] = [
            Spot(
                Control.NAME,
                seat,
                pygame.Rect(left, top, width, self._layout.px(theme.MENU_FIELD_HEIGHT)),
            )
        ]
        x, y = self._inside(box, theme.MENU_KIND_TOP)
        for kind in SeatKind:
            if kind is SeatKind.EXTERNAL and self._setup.external is None:
                continue  # offered only when a bot file was loaded
            spots.append(Spot(Control.KIND, (seat, kind), self._chip(kind.value, (x, y))))
            x = spots[-1].rect.right + self._layout.px(theme.MENU_CHIP_GAP)
        if self._setup.seats[seat].kind is SeatKind.COMPUTER:
            x, y = self._inside(box, theme.MENU_LEVEL_TOP)
            for level in Level:
                spots.append(Spot(Control.LEVEL, (seat, level), self._chip(level.value, (x, y))))
                x = spots[-1].rect.right + self._layout.px(theme.MENU_CHIP_GAP)
        return spots

    def _inside(self, box: Box, top: float) -> Point:
        """A point inside a panel: its left padding, ``top`` design units down."""
        return self._layout.point(box[0] + theme.MENU_PADDING, box[1] + top)

    def _chip(self, label: str, topleft: Point) -> pygame.Rect:
        """The rounded button that holds a short label."""
        width: int = self._fonts.body.size(label)[0] + 2 * self._layout.px(theme.MENU_CHIP_PADDING)
        return pygame.Rect(topleft, (width, self._layout.px(theme.MENU_CHIP_HEIGHT)))

    def _toggle_rect(self, row: int) -> pygame.Rect:
        """The switch of one setting; its label is drawn to the right of it."""
        box: Box = theme.MENU_GAME_BOX
        x, y = self._layout.point(box[0] + theme.MENU_TOGGLES_LEFT, box[1] + theme.MENU_TOGGLES_TOP)
        step: int = self._layout.px(theme.MENU_TOGGLE_STEP)
        size: tuple[int, int] = (
            self._layout.px(theme.MENU_TOGGLE_WIDTH),
            self._layout.px(theme.MENU_TOGGLE_HEIGHT),
        )
        return pygame.Rect((x, y + row * step), size)

    # --- Input -----------------------------------------------------------------

    def click(self, point: Point) -> bool:
        """React to a click.

        Args:
            point: Where the mouse was clicked.

        Returns:
            True if the click was on "Start game".
        """
        spot: Spot | None = next(
            (spot for spot in self.controls() if spot.rect.collidepoint(point)), None
        )
        self._typing_points = spot is not None and spot.control is Control.OTHER_POINTS
        self._focus = None
        if spot is None:
            return False
        if spot.control is Control.NAME and isinstance(spot.value, int):
            self._focus = spot.value
        if spot.control is Control.START:
            return True
        self._apply(spot)
        return False

    def _apply(self, spot: Spot) -> None:
        """Change the setup for a clicked chip or switch."""
        setup: GameSetup = self._setup
        if spot.control is Control.KIND and isinstance(spot.value, tuple):
            seat, kind = spot.value
            if isinstance(kind, SeatKind):
                self._setup = setup.with_seat(seat, replace(setup.seats[seat], kind=kind))
        elif spot.control is Control.LEVEL and isinstance(spot.value, tuple):
            seat, level = spot.value
            if isinstance(level, Level):
                self._setup = setup.with_seat(seat, replace(setup.seats[seat], level=level))
        elif spot.control is Control.POINTS and isinstance(spot.value, int):
            self._other_text = ""
            self._setup = setup.with_winning_score(spot.value)
        elif spot.control is Control.TOGGLE and isinstance(spot.value, str):
            current: bool = bool(getattr(setup.settings, spot.value))
            settings: Settings = replace(setup.settings, **{spot.value: not current})
            self._setup = replace(setup, settings=settings)

    def type_text(self, text: str) -> None:
        """Add typed letters to the name being typed, or digits to the points.

        Args:
            text: The characters typed.
        """
        if self._typing_points:
            digits: str = "".join(char for char in text if char.isdigit())
            self._other_text = (self._other_text + digits)[:POINTS_DIGITS]
            if self._other_text:
                self._setup = self._setup.with_winning_score(int(self._other_text))
                self._other_text = str(self._setup.winning_score)  # shows the points kept
        elif self._focus is not None:
            choice: SeatChoice = self._setup.seats[self._focus]
            name: str = (choice.name + text)[:NAME_LENGTH]
            self._setup = self._setup.with_seat(self._focus, replace(choice, name=name))

    def erase(self) -> None:
        """Remove the last character of the name or the points being typed."""
        if self._typing_points:
            self._other_text = self._other_text[:-1]
            if self._other_text:
                self._setup = self._setup.with_winning_score(int(self._other_text))
        elif self._focus is not None:
            choice: SeatChoice = self._setup.seats[self._focus]
            self._setup = self._setup.with_seat(self._focus, replace(choice, name=choice.name[:-1]))

    def next_field(self) -> None:
        """Move the typing to the next name: first, second, then neither."""
        self._typing_points = False
        self._focus = {None: 0, 0: 1, 1: None}[self._focus]

    def change_settings(self, settings: Settings) -> None:
        """Take settings changed with a key (N or F11) while this screen is shown.

        Args:
            settings: The new settings.
        """
        self._setup = replace(self._setup, settings=settings)

    # --- Drawing ---------------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the whole start screen.

        Args:
            surface: The window surface.
        """
        surface.blit(self._tray.surface(), (0, 0))
        surface.blit(self._shade, (0, 0))
        self._draw_headings(surface)
        for seat, box in enumerate(theme.MENU_SEAT_BOXES):
            self._draw_panel(surface, self._layout.rect(box))
            self._draw_seat_texts(surface, seat)
        self._draw_panel(surface, self._layout.rect(theme.MENU_GAME_BOX))
        self._draw_game_texts(surface)
        for spot in self.controls():
            self._draw_control(surface, spot)

    def _draw_headings(self, surface: pygame.Surface) -> None:
        """The screen's title on the left, the Arabic title on the right."""
        title: pygame.Surface = self._text.render(self._fonts.title, SCREEN_TITLE, theme.TEXT)
        surface.blit(title, self._layout.point(theme.MARGIN, theme.MENU_TITLE_TOP))
        arabic: pygame.Surface = self._text.render(
            self._fonts.title_arabic, TITLE_ARABIC, theme.BRASS
        )
        right: Point = self._layout.point(theme.DESIGN_WIDTH - theme.MARGIN, theme.HEADER_TOP)
        surface.blit(arabic, arabic.get_rect(topright=right))

    def _draw_panel(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        radius: int = self._layout.px(theme.PANEL_RADIUS)
        pygame.draw.rect(surface, theme.PANEL, rect, border_radius=radius)
        pygame.draw.rect(surface, theme.PANEL_EDGE, rect, self._layout.px(2), radius)

    def _draw_seat_texts(self, surface: pygame.Surface, seat: int) -> None:
        """A seat's label above its name box, and the note under its chips."""
        box: Box = theme.MENU_SEAT_BOXES[seat]
        label: pygame.Surface = self._text.render(
            self._fonts.small, f"Player {seat + 1}", theme.TEXT_QUIET
        )
        surface.blit(label, self._inside(box, theme.MENU_LABEL_TOP))
        note, note_top = self._seat_note(self._setup.seats[seat])
        left, top = self._inside(box, note_top)
        width: int = self._layout.px(box[2] - 2 * theme.MENU_PADDING)
        for line in wrap(note, self._fonts.small, width):
            words: pygame.Surface = self._text.render(self._fonts.small, line, theme.TEXT_QUIET)
            surface.blit(words, (left, top))
            top += words.get_height()

    def _seat_note(self, choice: SeatChoice) -> tuple[str, float]:
        """The note under a seat's chips, and how far down its panel it starts."""
        if choice.kind is SeatKind.COMPUTER:
            return LEVEL_NOTES[choice.level], theme.MENU_NOTE_TOP
        if choice.kind is SeatKind.AI:
            return ai_note(self._setup.ai), theme.MENU_LEVEL_TOP
        if choice.kind is SeatKind.EXTERNAL and self._setup.external is not None:
            return EXTERNAL_NOTE.format(bot=self._setup.external.__name__), theme.MENU_LEVEL_TOP
        return PERSON_NOTE, theme.MENU_LEVEL_TOP

    def _draw_game_texts(self, surface: pygame.Surface) -> None:
        """The points heading and note, and each setting's label and note."""
        box: Box = theme.MENU_GAME_BOX
        heading: pygame.Surface = self._text.render(self._fonts.heading, POINTS_HEADING, theme.TEXT)
        surface.blit(heading, self._inside(box, theme.MENU_LABEL_TOP))
        left, top = self._inside(box, theme.MENU_POINTS_NOTE_TOP)
        width: int = self._layout.px(theme.MENU_TOGGLES_LEFT - 2 * theme.MENU_PADDING)
        for line in wrap(POINTS_NOTE, self._fonts.small, width):
            words: pygame.Surface = self._text.render(self._fonts.small, line, theme.TEXT_QUIET)
            surface.blit(words, (left, top))
            top += words.get_height()
        for row, (_, label, note) in enumerate(TOGGLES):
            switch: pygame.Rect = self._toggle_rect(row)
            x: int = switch.right + self._layout.px(theme.MENU_CHIP_GAP)
            name: pygame.Surface = self._text.render(self._fonts.heading, label, theme.TEXT)
            surface.blit(name, name.get_rect(bottomleft=(x, switch.centery + self._layout.px(4))))
            hint: pygame.Surface = self._text.render(self._fonts.small, note, theme.TEXT_QUIET)
            surface.blit(hint, hint.get_rect(topleft=(x, switch.centery + self._layout.px(4))))
        start: pygame.Rect = self._layout.rect(theme.MENU_START)
        hint = self._text.render(self._fonts.small, START_HINT, theme.TEXT_QUIET)
        surface.blit(
            hint, hint.get_rect(midright=(start.left - self._layout.px(24), start.centery))
        )

    def _draw_control(self, surface: pygame.Surface, spot: Spot) -> None:
        """Draw one control as chosen or not."""
        if spot.control is Control.NAME and isinstance(spot.value, int):
            self._draw_name_box(surface, spot.rect, spot.value)
        elif spot.control is Control.TOGGLE and isinstance(spot.value, str):
            self._draw_switch(surface, spot.rect, bool(getattr(self._setup.settings, spot.value)))
        elif spot.control is Control.START:
            radius: int = spot.rect.height // 2
            pygame.draw.rect(surface, theme.BRASS, spot.rect, border_radius=radius)
            words: pygame.Surface = self._text.render(self._fonts.title, START_LABEL, theme.SHADOW)
            surface.blit(words, words.get_rect(center=spot.rect.center))
        else:
            self._draw_chip(surface, spot)

    def _is_chosen(self, spot: Spot) -> bool:
        """True if a chip shows the current choice."""
        setup: GameSetup = self._setup
        if spot.control is Control.KIND and isinstance(spot.value, tuple):
            return setup.seats[spot.value[0]].kind is spot.value[1]
        if spot.control is Control.LEVEL and isinstance(spot.value, tuple):
            return setup.seats[spot.value[0]].level is spot.value[1]
        if spot.control is Control.POINTS:
            return setup.winning_score == spot.value and not self._other_text
        return spot.control is Control.OTHER_POINTS and (
            self._typing_points or setup.winning_score not in WINNING_CHOICES
        )

    def _draw_chip(self, surface: pygame.Surface, spot: Spot) -> None:
        label: str = str(spot.value)
        if spot.control in (Control.KIND, Control.LEVEL) and isinstance(spot.value, tuple):
            label = str(spot.value[1].value)
        elif spot.control is Control.OTHER_POINTS:
            label = self._other_text + ("|" if self._typing_points else "") or OTHER_POINTS
        chosen: bool = self._is_chosen(spot)
        radius: int = spot.rect.height // 2
        pygame.draw.rect(
            surface, theme.BRASS if chosen else theme.FIELD, spot.rect, border_radius=radius
        )
        if not chosen:
            pygame.draw.rect(surface, theme.PANEL_EDGE, spot.rect, self._layout.px(1.5), radius)
        words: pygame.Surface = self._text.render(
            self._fonts.body, label, theme.SHADOW if chosen else theme.TEXT
        )
        surface.blit(words, words.get_rect(center=spot.rect.center))

    def _draw_name_box(self, surface: pygame.Surface, rect: pygame.Rect, seat: int) -> None:
        typing: bool = self._focus == seat
        radius: int = self._layout.px(theme.MENU_FIELD_RADIUS)
        pygame.draw.rect(surface, theme.FIELD, rect, border_radius=radius)
        pygame.draw.rect(
            surface, theme.BRASS if typing else theme.PANEL_EDGE, rect, self._layout.px(2), radius
        )
        choice: SeatChoice = self._setup.seats[seat]
        shown: str = choice.name or ("" if typing else choice.shown_name(seat))
        color: theme.Color = theme.TEXT if choice.name else theme.TEXT_QUIET
        words: pygame.Surface = self._text.render(self._fonts.heading, shown or " ", color)
        place: pygame.Rect = words.get_rect(midleft=(rect.left + self._layout.px(16), rect.centery))
        surface.blit(words, place)
        if typing:
            x: int = place.right + self._layout.px(3) if choice.name else place.left
            pygame.draw.line(
                surface,
                theme.BRASS,
                (x, rect.top + self._layout.px(12)),
                (x, rect.bottom - self._layout.px(12)),
                self._layout.px(2),
            )

    def _draw_switch(self, surface: pygame.Surface, rect: pygame.Rect, on: bool) -> None:
        radius: int = rect.height // 2
        pygame.draw.rect(surface, theme.BRASS if on else theme.FIELD, rect, border_radius=radius)
        pygame.draw.rect(surface, theme.PANEL_EDGE, rect, self._layout.px(1.5), radius)
        knob_x: int = rect.right - radius if on else rect.left + radius
        pygame.draw.circle(
            surface,
            theme.TEXT if on else theme.TEXT_QUIET,
            (knob_x, rect.centery),
            radius - self._layout.px(4),
        )
