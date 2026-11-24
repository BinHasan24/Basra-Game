"""Render the card pictures the game ships, from their SVG sources.

The game only loads PNG files, so it needs no SVG library. This script makes them, once,
after a source or a setting here changes::

    pip install -e ".[assets]"
    python tools/render_cards.py

Sources, in ``tools/card_sources/`` (see the README there):

- the 52 faces: Chris Aguilar's Vectorized Playing Cards, as optimised in
  digitaldesignlabs/responsive-playing-cards (LGPL-3.0);
- the back: drawn for this project.

Every change made to the sources happens here, in this order:

1. The white card body becomes warm ivory, with corners rounded to the game's card radius.
2. The small-card layout is hidden (resvg ignores the media query that hides it).
3. resvg renders the SVG ``WIDTH`` pixels wide.
4. The paper is aged lightly: yellowing, soft stains and worn edges. The inks only fade a
   little, so red and black stay easy to tell apart. (Fine grain was tried and dropped: it
   vanishes when the card is shrunk to play size, and it made the PNGs four times larger.)
5. Everything outside the rounded corners becomes transparent.

The output is the same on every run: the stains of each card come from a seed made from its
file name.
"""

from __future__ import annotations

import io
import logging
import os
import random
import re
import zlib
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # no window: pygame only edits pictures here

import pygame
import resvg_py

from basra.core.cards import full_deck
from basra.gui import theme
from basra.gui.cards import BACK_FILE, card_file_name

logger: logging.Logger = logging.getLogger("render_cards")

ROOT: Path = Path(__file__).resolve().parent.parent
SOURCES: Path = ROOT / "tools" / "card_sources"
OUTPUT: Path = ROOT / "src" / "basra" / "assets" / "cards"

WIDTH: int = 360
"""Width of each PNG; about twice the largest card the game draws (176 px at 2560 x 1440)."""
FACE_VIEWBOX: tuple[float, float] = (225, 314)
"""Size of the faces' SVG canvas."""
CARD_EDGE_WIDTH: float = 1.2
"""Width of the thin line around the card body, in SVG units."""
IVORY: str = "#f8f1e1"
IVORY_RGBA: tuple[int, int, int, int] = (248, 241, 225, 255)
CARD_EDGE: str = "#b9a989"
PAPER_TOLERANCE: tuple[int, int, int, int] = (40, 40, 40, 255)
"""How far a pixel may be from ivory and still count as paper rather than ink."""

# The light ageing chosen on 24 Nov 2026 (docs/DECISIONS.md, decision 16).
INK_FADE: float = 0.08
"""Share of grey laid over the inks."""
INK_FLOOR: tuple[int, int, int] = (22, 18, 14)
"""No ink channel is darker than this: black ink turns very dark brown."""
PAPER_TINT: tuple[int, int, int] = (252, 244, 228)
STAIN_DEPTH: int = 18
"""How much darker than the paper the soft stains may be, 0-255."""
STAIN_GRID: tuple[int, int] = (6, 8)
"""Stains are this many random tones, blown up smoothly over the card."""
STAIN_WARMTH: tuple[int, int] = (4, 10)
"""Most extra darkening of green and of blue in a stain, so stains are brown, not grey."""
INK_EDGE_BLUR: int = 1
"""Blur of the ink mask, so ink edges get no hard ring of unaged paper."""
EDGE_WEAR: tuple[int, int, int] = (236, 224, 204)
EDGE_WEAR_WIDTH: float = 1 / 12
"""Width of the worn border, as a share of the card width."""
EDGE_WEAR_BLUR: float = 1 / 22

_PAPER_RECT: re.Pattern[str] = re.compile(
    r'<rect width="100%" height="100%"(?: x="0" y="0")? fill="#fefefe"/>'
)
_STYLE: re.Pattern[str] = re.compile(r"<style>.*?</style>", re.DOTALL)


def corner_radius(picture_width: float) -> float:
    """Return the card corner radius for a picture of the given width.

    Args:
        picture_width: The picture's width, in any unit.

    Returns:
        The radius in the same unit, in the game's proportion of radius to card width.
    """
    return picture_width * theme.CARD_RADIUS / theme.CARD_WIDTH


def prepare_face(svg: str) -> str:
    """Apply steps 1 and 2 to a face's SVG text.

    Args:
        svg: The source SVG.

    Returns:
        The SVG with an ivory, rounded body and only the full-size layout.

    Raises:
        ValueError: If the SVG has no white card body to replace.
    """
    width, height = FACE_VIEWBOX
    inset: float = CARD_EDGE_WIDTH / 2  # keeps the whole edge line inside the canvas
    body: str = (
        f'<rect x="{inset}" y="{inset}" width="{width - CARD_EDGE_WIDTH}" '
        f'height="{height - CARD_EDGE_WIDTH}" rx="{corner_radius(width):.1f}" '
        f'fill="{IVORY}" stroke="{CARD_EDGE}" stroke-width="{CARD_EDGE_WIDTH}"/>'
    )
    svg, count = _PAPER_RECT.subn(body, svg)
    if count != 1:
        raise ValueError("expected exactly one white card body")
    return _STYLE.sub("<style>.mini-card{display:none}</style>", svg)


def render_svg(svg: str) -> pygame.Surface:
    """Render SVG text to a surface ``WIDTH`` pixels wide (step 3)."""
    png: bytes = bytes(resvg_py.svg_to_bytes(svg_string=svg, width=WIDTH))
    return pygame.image.load(io.BytesIO(png)).convert_alpha()


def _paper_layer(size: tuple[int, int], rng: random.Random) -> pygame.Surface:
    """Yellowing x stains x worn edges, as one layer to multiply over the paper."""
    width: int = size[0]
    layer: pygame.Surface = pygame.Surface(size)
    layer.fill(PAPER_TINT)
    stains: pygame.Surface = pygame.Surface(STAIN_GRID)
    for x in range(STAIN_GRID[0]):
        for y in range(STAIN_GRID[1]):
            value: int = 255 - rng.randint(0, STAIN_DEPTH)
            green: int = value - rng.randint(0, STAIN_WARMTH[0])
            blue: int = value - rng.randint(0, STAIN_WARMTH[1])
            stains.set_at((x, y), (value, green, blue))
    layer.blit(
        pygame.transform.smoothscale(stains, size), (0, 0), special_flags=pygame.BLEND_RGB_MULT
    )
    frame: pygame.Surface = pygame.Surface(size)
    frame.fill((255, 255, 255))
    pygame.draw.rect(
        frame,
        EDGE_WEAR,
        frame.get_rect(),
        round(width * EDGE_WEAR_WIDTH),
        round(corner_radius(width)),
    )
    blurred: pygame.Surface = pygame.transform.gaussian_blur(frame, round(width * EDGE_WEAR_BLUR))
    layer.blit(blurred, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return layer


def age(picture: pygame.Surface, seed: int) -> pygame.Surface:
    """Age the paper of a card picture lightly and fade its inks a little (step 4).

    Args:
        picture: The rendered card.
        seed: Seed for this card's stains.

    Returns:
        A new, aged picture.
    """
    aged: pygame.Surface = picture.copy()
    grey: pygame.Surface = pygame.transform.grayscale(picture)
    grey.set_alpha(round(255 * INK_FADE))
    aged.blit(grey, (0, 0))
    aged.fill(INK_FLOOR, special_flags=pygame.BLEND_RGB_MAX)
    layer: pygame.Surface = _paper_layer(picture.get_size(), random.Random(seed))
    # Only the paper takes the layer: where there is ink, the layer is made white.
    paper: pygame.Mask = pygame.mask.from_threshold(picture, IVORY_RGBA, PAPER_TOLERANCE)
    ink: pygame.Surface = paper.to_surface(setcolor=(0, 0, 0, 255), unsetcolor=(255, 255, 255, 255))
    layer.blit(
        pygame.transform.gaussian_blur(ink, INK_EDGE_BLUR),
        (0, 0),
        special_flags=pygame.BLEND_RGB_MAX,
    )
    aged.blit(layer, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return aged


def round_corners(picture: pygame.Surface) -> pygame.Surface:
    """Make everything outside the card's rounded rectangle transparent (step 5)."""
    shape: pygame.Surface = pygame.Surface(picture.get_size(), pygame.SRCALPHA)
    radius: int = round(corner_radius(picture.get_width()))
    pygame.draw.rect(shape, (255, 255, 255, 255), shape.get_rect(), border_radius=radius)
    cut: pygame.Surface = picture.copy()
    cut.blit(shape, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return cut


def make_picture(svg: str, name: str) -> pygame.Surface:
    """Render, age and cut one card picture (steps 3 to 5)."""
    seed: int = zlib.crc32(name.encode())
    return round_corners(age(render_svg(svg), seed))


def main() -> None:
    """Write the 52 faces and the back into the game's assets."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    pygame.display.init()
    pygame.display.set_mode((1, 1))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for card in full_deck():
        name: str = card_file_name(card)
        svg: str = (SOURCES / "faces" / Path(name).with_suffix(".svg")).read_text(encoding="utf-8")
        pygame.image.save(make_picture(prepare_face(svg), name), OUTPUT / name)
    back_svg: str = (SOURCES / "back.svg").read_text(encoding="utf-8")
    pygame.image.save(make_picture(back_svg, BACK_FILE), OUTPUT / BACK_FILE)
    logger.info("Wrote %d pictures to %s", len(full_deck()) + 1, OUTPUT)


if __name__ == "__main__":
    main()
