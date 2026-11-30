"""The background of the playing screen: a dark room, a lamp's light and a copper tray.

It is drawn once per window size and then only copied to the screen each frame, so the
hammer marks and the blur cost nothing while playing.
"""

from __future__ import annotations

import logging
import math
import random
import time

import pygame

from basra.gui import theme
from basra.gui.layout import Layout
from basra.play.settings import TrayFinish

logger: logging.Logger = logging.getLogger(__name__)

type RGBA = tuple[int, int, int, int]


def radial_disc(radius: int, inner: RGBA, outer: RGBA) -> pygame.Surface:
    """Draw a disc whose colour fades from ``inner`` at the centre to ``outer`` at the edge.

    Args:
        radius: The disc's radius in pixels.
        inner: Colour and opacity at the centre.
        outer: Colour and opacity at the edge.

    Returns:
        A transparent surface of side ``2 * radius`` holding the disc.
    """
    disc: pygame.Surface = pygame.Surface((2 * radius, 2 * radius), pygame.SRCALPHA)
    for step in range(theme.GRADIENT_STEPS, 0, -1):
        share: float = step / theme.GRADIENT_STEPS  # 1 at the edge, near 0 at the centre
        color: RGBA = (
            round(inner[0] + (outer[0] - inner[0]) * share),
            round(inner[1] + (outer[1] - inner[1]) * share),
            round(inner[2] + (outer[2] - inner[2]) * share),
            round(inner[3] + (outer[3] - inner[3]) * share),
        )
        pygame.draw.circle(disc, color, (radius, radius), max(1, round(radius * share)))
    return disc


class TrayBackground:
    """The playing screen's background for one window size, drawn on first use.

    Args:
        layout: The window geometry.
        finish: The look of the tray: copper, silver, or copper with engraved stars.
    """

    def __init__(self, layout: Layout, finish: TrayFinish = TrayFinish.COPPER) -> None:
        self._layout: Layout = layout
        self._finish: TrayFinish = finish
        self._surface: pygame.Surface | None = None

    def surface(self) -> pygame.Surface:
        """Return the finished background, drawing it the first time.

        Returns:
            A surface the size of the window.
        """
        if self._surface is None:
            started: float = time.perf_counter()
            self._surface = self._draw()
            logger.debug("Tray drawn in %.0f ms", 1000 * (time.perf_counter() - started))
        return self._surface

    def _draw(self) -> pygame.Surface:
        """Draw the room, the light pool, the tray's shadow and the tray."""
        layout: Layout = self._layout
        surface: pygame.Surface = pygame.Surface((layout.width, layout.height)).convert()
        surface.fill(theme.SHADOW)
        centre: tuple[int, int] = layout.point(*theme.TRAY_CENTRE)
        pool: pygame.Surface = radial_disc(
            layout.px(theme.LIGHT_POOL_RADIUS), (*theme.LAMP_LIGHT, 255), (*theme.SHADOW, 0)
        )
        surface.blit(pool, pool.get_rect(center=centre))
        surface.blit(self._draw_shadow(), self._shadow_rect(centre))
        tray: pygame.Surface = self._draw_tray()
        surface.blit(tray, tray.get_rect(center=centre))
        return surface

    def _shadow_rect(self, centre: tuple[int, int]) -> pygame.Rect:
        """Where the tray's blurred shadow goes: under the tray, a little lower."""
        side: int = 2 * self._layout.px(theme.TRAY_RADIUS + 3 * theme.TRAY_SHADOW_BLUR)
        rect: pygame.Rect = pygame.Rect(0, 0, side, side)
        rect.center = (centre[0], centre[1] + self._layout.px(theme.TRAY_SHADOW_DROP))
        return rect

    def _draw_shadow(self) -> pygame.Surface:
        """A dark disc, blurred, that makes the tray stand off the table."""
        blur: int = self._layout.px(theme.TRAY_SHADOW_BLUR)
        radius: int = self._layout.px(theme.TRAY_RADIUS)
        side: int = 2 * self._layout.px(theme.TRAY_RADIUS + 3 * theme.TRAY_SHADOW_BLUR)
        shadow: pygame.Surface = pygame.Surface((side, side), pygame.SRCALPHA)
        pygame.draw.circle(shadow, (0, 0, 0, 150), (side // 2, side // 2), radius)
        return pygame.transform.gaussian_blur(shadow, blur)

    def _draw_tray(self) -> pygame.Surface:
        """The metal disc: a gradient, hammer marks, a brass rim and an engraved ring."""
        radius: int = self._layout.px(theme.TRAY_RADIUS)
        light, dark = (
            (theme.SILVER_LIGHT, theme.SILVER_DARK)
            if self._finish is TrayFinish.SILVER
            else (theme.COPPER_LIGHT, theme.COPPER_DARK)
        )
        tray: pygame.Surface = radial_disc(radius, (*light, 255), (*dark, 255))
        tray.blit(self._draw_dimples(radius), (0, 0))
        _keep_inside_circle(tray, radius)
        self._draw_rim(tray, radius)
        if self._finish is TrayFinish.ENGRAVED:
            self._draw_stars(tray, radius)
        return tray

    def _draw_stars(self, tray: pygame.Surface, radius: int) -> None:
        """A ring of small engraved stars near the edge, in brass outline."""
        ring: float = radius * theme.ENGRAVED_RING
        for index in range(theme.ENGRAVED_STARS):
            angle: float = index * math.tau / theme.ENGRAVED_STARS
            centre: tuple[int, int] = (
                radius + int(ring * math.cos(angle)),
                radius + int(ring * math.sin(angle)),
            )
            pygame.draw.polygon(tray, theme.BRASS, self._star(centre), 1)

    def _star(self, centre: tuple[int, int]) -> list[tuple[float, float]]:
        """The corners of one star: tips and inner corners in turn, around its centre."""
        outer: int = self._layout.px(theme.STAR_OUTER)
        inner: int = self._layout.px(theme.STAR_INNER)
        corners: int = 2 * theme.STAR_TIPS
        return [
            (
                centre[0]
                + math.cos(corner * math.tau / corners) * (inner if corner % 2 else outer),
                centre[1]
                + math.sin(corner * math.tau / corners) * (inner if corner % 2 else outer),
            )
            for corner in range(corners)
        ]

    def _draw_dimples(self, radius: int) -> pygame.Surface:
        """Hammer marks: a light rim above and a dark rim below each, softened by a blur."""
        rng: random.Random = random.Random(theme.TRAY_TEXTURE_SEED)
        dimples: pygame.Surface = pygame.Surface((2 * radius, 2 * radius), pygame.SRCALPHA)
        for _ in range(theme.TRAY_DIMPLES):
            angle: float = rng.random() * math.tau
            distance: float = math.sqrt(rng.random()) * radius * 0.92  # spread evenly over the area
            x: float = radius + distance * math.cos(angle)
            y: float = radius + distance * math.sin(angle)
            size: float = self._layout.px(rng.uniform(5, 9))
            pygame.draw.circle(dimples, (255, 200, 150, 22), (x, y - size / 4), size)
            pygame.draw.circle(dimples, (70, 30, 12, 26), (x, y + size / 3), size * 0.8)
        return pygame.transform.gaussian_blur(dimples, self._layout.px(2))

    def _draw_rim(self, tray: pygame.Surface, radius: int) -> None:
        """The brass rim, two engraved circles and a ring of engraved dots."""
        centre: tuple[int, int] = (radius, radius)
        rim: int = self._layout.px(theme.TRAY_RIM)
        pygame.draw.aacircle(tray, theme.BRASS, centre, radius, rim)
        pygame.draw.aacircle(tray, theme.BRASS, centre, radius - 2 * rim, self._layout.px(1))
        dots: int = radius - self._layout.px(theme.TRAY_DOT_RING)
        pygame.draw.aacircle(tray, theme.COPPER_LINE, centre, dots - 3 * rim, self._layout.px(1))
        for index in range(theme.TRAY_DOTS):
            angle: float = index / theme.TRAY_DOTS * math.tau
            point: tuple[float, float] = (
                radius + dots * math.cos(angle),
                radius + dots * math.sin(angle),
            )
            pygame.draw.aacircle(tray, theme.COPPER_LINE, point, self._layout.px(1.5))


def _keep_inside_circle(surface: pygame.Surface, radius: int) -> None:
    """Make every pixel outside the circle of ``radius`` fully transparent."""
    mask: pygame.Surface = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    pygame.draw.aacircle(mask, (255, 255, 255, 255), (radius, radius), radius)
    surface.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
