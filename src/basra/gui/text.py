"""Text pictures, kept once rendered, and text wrapped to a width.

Rendering text is one of the slowest things pygame does, and the same strings are drawn
every frame, so each one is rendered once and kept.
"""

from __future__ import annotations

import pygame

from basra.gui import theme


class TextCache:
    """Renders strings and keeps the pictures for the next frame."""

    def __init__(self) -> None:
        self._pictures: dict[tuple[int, str, theme.Color], pygame.Surface] = {}

    def render(self, font: pygame.font.Font, text: str, color: theme.Color) -> pygame.Surface:
        """Return a picture of ``text``, rendering it only the first time.

        Args:
            font: The font to draw with. It must live as long as this cache.
            text: The words.
            color: The text colour.

        Returns:
            The rendered text on a transparent background.
        """
        key: tuple[int, str, theme.Color] = (id(font), text, color)
        if key not in self._pictures:
            self._pictures[key] = font.render(text, True, color).convert_alpha()
        return self._pictures[key]


def wrap(text: str, font: pygame.font.Font, width: int) -> list[str]:
    """Split text into lines no wider than ``width`` pixels, without cutting words.

    Args:
        text: The text to split.
        font: The font it will be drawn in.
        width: The widest a line may be, in pixels. A single longer word keeps its own line.

    Returns:
        The lines, top to bottom.
    """
    lines: list[str] = []
    line: str = ""
    for word in text.split():
        longer: str = f"{line} {word}" if line else word
        if line and font.size(longer)[0] > width:
            lines.append(line)
            line = word
        else:
            line = longer
    if line:
        lines.append(line)
    return lines
