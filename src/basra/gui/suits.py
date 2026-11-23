"""The four suit symbols, drawn with circles and polygons.

Drawing them as shapes, not as font characters, means they look the same on every machine
and scale to any size. Each painter fits its symbol in a square of side ``size`` centred
on ``centre``.
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from basra.core.cards import Suit
from basra.gui import theme

type FloatPoint = tuple[float, float]
type _Painter = Callable[[pygame.Surface, FloatPoint, float, theme.Color], None]


def suit_color(suit: Suit) -> theme.Color:
    """Return the colour a suit is printed in: red for hearts and diamonds, else ink."""
    return theme.TEA_RED if suit in (Suit.HEARTS, Suit.DIAMONDS) else theme.INK


def draw_suit(surface: pygame.Surface, suit: Suit, centre: FloatPoint, size: float) -> None:
    """Draw a suit symbol in its own colour.

    Args:
        surface: Where to draw.
        suit: Which symbol.
        centre: The centre of the symbol, in pixels.
        size: The width and height of the symbol, in pixels.
    """
    _PAINTERS[suit](surface, centre, size / 2, suit_color(suit))


def _diamond(surface: pygame.Surface, centre: FloatPoint, half: float, color: theme.Color) -> None:
    """Four points around the centre, narrower than tall."""
    x, y = centre
    points: list[FloatPoint] = [
        (x, y - half),
        (x + 0.72 * half, y),
        (x, y + half),
        (x - 0.72 * half, y),
    ]
    pygame.draw.polygon(surface, color, points)


def _heart(surface: pygame.Surface, centre: FloatPoint, half: float, color: theme.Color) -> None:
    """Two circles on top of a triangle pointing down."""
    x, y = centre
    for side in (-1, 1):
        pygame.draw.circle(surface, color, (x + side * 0.5 * half, y - 0.35 * half), 0.52 * half)
    points: list[FloatPoint] = [
        (x - half, y - 0.15 * half),
        (x + half, y - 0.15 * half),
        (x, y + half),
    ]
    pygame.draw.polygon(surface, color, points)


def _stem(surface: pygame.Surface, centre: FloatPoint, half: float, color: theme.Color) -> None:
    """The foot shared by spades and clubs: a narrow triangle at the bottom."""
    x, y = centre
    points: list[FloatPoint] = [
        (x, y + 0.1 * half),
        (x - 0.32 * half, y + half),
        (x + 0.32 * half, y + half),
    ]
    pygame.draw.polygon(surface, color, points)


def _spade(surface: pygame.Surface, centre: FloatPoint, half: float, color: theme.Color) -> None:
    """An upside-down heart on a stem."""
    x, y = centre
    for side in (-1, 1):
        pygame.draw.circle(surface, color, (x + side * 0.5 * half, y + 0.12 * half), 0.5 * half)
    points: list[FloatPoint] = [
        (x, y - half),
        (x - 0.98 * half, y + 0.24 * half),
        (x + 0.98 * half, y + 0.24 * half),
    ]
    pygame.draw.polygon(surface, color, points)
    _stem(surface, centre, half, color)


def _club(surface: pygame.Surface, centre: FloatPoint, half: float, color: theme.Color) -> None:
    """Three circles joined in the middle, on a stem."""
    x, y = centre
    for dx, dy in ((0.0, -0.52), (-0.55, 0.14), (0.55, 0.14)):
        pygame.draw.circle(surface, color, (x + dx * half, y + dy * half), 0.42 * half)
    points: list[FloatPoint] = [
        (x, y - 0.2 * half),
        (x - 0.42 * half, y + 0.32 * half),
        (x + 0.42 * half, y + 0.32 * half),
    ]
    pygame.draw.polygon(surface, color, points)
    _stem(surface, centre, half, color)


_PAINTERS: dict[Suit, _Painter] = {
    Suit.DIAMONDS: _diamond,
    Suit.HEARTS: _heart,
    Suit.SPADES: _spade,
    Suit.CLUBS: _club,
}
