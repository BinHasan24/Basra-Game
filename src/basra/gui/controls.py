"""The buttons over the game and the panel they open: Pause, the pause panel, the questions.

``ControlsPainter.buttons`` lists every button with its rectangle, and both drawing and
clicking use that one list, so what is drawn and what can be clicked never drift apart.
Which buttons a screen has comes from ``play.panels``; this module only draws them.
"""

from __future__ import annotations

import pygame

from basra.gui import theme
from basra.gui.assets import Fonts
from basra.gui.layout import Layout
from basra.gui.text import TextCache
from basra.play.panels import Command, Panel, commands_for


class ControlsPainter:
    """Draws the buttons and the open panel for one window size.

    Args:
        layout: The window geometry.
        fonts: The fonts for this size.
    """

    def __init__(self, layout: Layout, fonts: Fonts) -> None:
        self._layout: Layout = layout
        self._fonts: Fonts = fonts
        self._text: TextCache = TextCache()

    def buttons(self, panel: Panel | None, in_menu: bool) -> dict[Command, pygame.Rect]:
        """Every button on the screen now, with the rectangle that is drawn and clicked.

        Args:
            panel: The open panel, or ``None``.
            in_menu: True on the start screen, False during a match.

        Returns:
            The buttons in drawing order, each with its rectangle in window pixels.
        """
        commands: tuple[Command, ...] = commands_for(panel, in_menu)
        boxes: list[tuple[int, int, int, int]]
        if panel is None and in_menu:
            boxes = _menu_row(commands)
        elif panel is None:
            boxes = [theme.PAUSE_BUTTON]
        elif panel is Panel.PAUSED:
            boxes = _column(commands)
        else:
            boxes = _centred_row(commands)
        return {
            command: self._layout.rect(box) for command, box in zip(commands, boxes, strict=True)
        }

    def draw(
        self, surface: pygame.Surface, panel: Panel | None, in_menu: bool, lines: tuple[str, ...]
    ) -> None:
        """Draw the open panel with its text, if any, and then every button.

        The panel hides the whole game, the cards in hand included, so a paused game shows
        nobody's hand.

        Args:
            surface: The window surface.
            panel: The open panel, or ``None``.
            in_menu: True on the start screen, False during a match.
            lines: The panel's text, one line each.
        """
        if panel is not None:
            self._draw_panel(surface, panel, lines)
        for command, rect in self.buttons(panel, in_menu).items():
            self._draw_button(surface, command, rect)

    def _draw_panel(self, surface: pygame.Surface, panel: Panel, lines: tuple[str, ...]) -> None:
        """The dark room, the panel, its title and its lines."""
        layout: Layout = self._layout
        surface.fill(theme.SHADOW)
        rect: pygame.Rect = layout.rect(theme.CONTROL_PANEL)
        radius: int = layout.px(theme.CONTROL_PANEL_RADIUS)
        pygame.draw.rect(surface, theme.PANEL, rect, border_radius=radius)
        pygame.draw.rect(surface, theme.PANEL_EDGE, rect, layout.px(theme.CONTROL_EDGE), radius)
        title: pygame.Surface = self._text.render(self._fonts.title, panel.value, theme.BRASS)
        surface.blit(title, layout.point(theme.CONTROL_TEXT_LEFT, theme.CONTROL_TITLE_TOP))
        widest: int = layout.px(theme.CONTROL_TEXT_WIDTH)
        for row, line in enumerate(lines):
            words: pygame.Surface = self._text.render(self._fonts.body, line, theme.TEXT)
            if words.get_width() > widest:
                words = pygame.transform.smoothscale_by(words, widest / words.get_width())
            top: int = theme.CONTROL_LINES_TOP + row * theme.CONTROL_LINE_STEP
            surface.blit(words, layout.point(theme.CONTROL_TEXT_LEFT, top))

    def _draw_button(self, surface: pygame.Surface, command: Command, rect: pygame.Rect) -> None:
        """One button: a rounded field with an edge and its label in the middle."""
        radius: int = self._layout.px(theme.CONTROL_BUTTON_RADIUS)
        pygame.draw.rect(surface, theme.FIELD, rect, border_radius=radius)
        edge: int = self._layout.px(theme.CONTROL_EDGE)
        pygame.draw.rect(surface, theme.PANEL_EDGE, rect, edge, radius)
        label: pygame.Surface = self._text.render(self._fonts.heading, command.value, theme.TEXT)
        surface.blit(label, label.get_rect(center=rect.center))


def _menu_row(commands: tuple[Command, ...]) -> list[tuple[int, int, int, int]]:
    """The start screen's boxes, side by side along the bottom."""
    return [
        (
            theme.MENU_BUTTONS_LEFT + index * theme.MENU_BUTTON_STEP,
            theme.MENU_BUTTONS_TOP,
            *theme.MENU_BUTTON_SIZE,
        )
        for index in range(len(commands))
    ]


def _column(commands: tuple[Command, ...]) -> list[tuple[int, int, int, int]]:
    """The pause panel's boxes, one under another."""
    return [
        (
            theme.PAUSED_BUTTONS_LEFT,
            theme.PAUSED_BUTTONS_TOP + index * theme.PAUSED_BUTTON_STEP,
            *theme.PAUSED_BUTTON_SIZE,
        )
        for index in range(len(commands))
    ]


def _centred_row(commands: tuple[Command, ...]) -> list[tuple[int, int, int, int]]:
    """The other panels' boxes, in a row centred on the canvas."""
    left: float = theme.PANEL_BUTTONS_CENTRE - len(commands) * theme.PANEL_BUTTON_STEP / 2
    return [
        (
            round(left + index * theme.PANEL_BUTTON_STEP),
            theme.PANEL_BUTTONS_TOP,
            *theme.PANEL_BUTTON_SIZE,
        )
        for index in range(len(commands))
    ]
