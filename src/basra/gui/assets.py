"""Loading the bundled fonts and pictures.

Files are read with ``importlib.resources`` from the ``basra.assets`` package, so they are
found whether the game runs from the source folder or after ``pip install .``. A missing
file raises ``AssetError`` with a message that says what to do.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from importlib.resources import files
from importlib.resources.abc import Traversable

import pygame

from basra.gui import theme
from basra.gui.layout import Layout

logger: logging.Logger = logging.getLogger(__name__)

REGULAR: str = "IBMPlexSansCondensed-Regular.ttf"
SEMIBOLD: str = "IBMPlexSansCondensed-SemiBold.ttf"
BOLD: str = "IBMPlexSansCondensed-Bold.ttf"
ARABIC_TITLE: str = "ArefRuqaa-Bold.ttf"


class AssetError(Exception):
    """Raised when a file the game ships with cannot be found."""


def _read(folder: str, file_name: str) -> io.BytesIO:
    """Read a bundled file into memory.

    Reading the bytes works even when the package is inside a zip file.

    Raises:
        AssetError: If the file is not installed with the game.
    """
    resource: Traversable = files("basra.assets") / folder / file_name
    if not resource.is_file():
        raise AssetError(f"{folder}/{file_name} is missing. Reinstall the game with pip install .")
    return io.BytesIO(resource.read_bytes())


def load_font(file_name: str, size: int) -> pygame.font.Font:
    """Load a bundled font at a pixel size.

    Args:
        file_name: The font file's name in ``basra/assets/fonts``.
        size: The font size in pixels.

    Returns:
        The font.

    Raises:
        AssetError: If the file is not installed with the game.
    """
    logger.debug("Loading font %s at %d px", file_name, size)
    return pygame.font.Font(_read("fonts", file_name), size)


def load_image(folder: str, file_name: str) -> pygame.Surface:
    """Load a bundled picture, keeping its transparency.

    A display mode must be set first: the picture is converted to the screen's format.

    Args:
        folder: The picture's folder in ``basra/assets``.
        file_name: The picture's file name.

    Returns:
        The picture.

    Raises:
        AssetError: If the file is not installed with the game.
    """
    logger.debug("Loading picture %s/%s", folder, file_name)
    return pygame.image.load(_read(folder, file_name), file_name).convert_alpha()


def load_arabic_font(file_name: str, size: int) -> pygame.font.Font:
    """Load a font for Arabic text, joined and written right to left.

    Without these two settings the letters are drawn apart and in the wrong order.

    Args:
        file_name: The font file's name in ``basra/assets/fonts``.
        size: The font size in pixels.

    Returns:
        The font, set for Arabic script and right-to-left text.
    """
    font: pygame.font.Font = load_font(file_name, size)
    font.set_script("Arab")
    font.set_direction(pygame.DIRECTION_RTL)
    return font


@dataclass(frozen=True, slots=True)
class Fonts:
    """Every font of the playing screen, at the pixel sizes of one layout.

    Attributes:
        title_arabic: The Arabic title.
        title: Headings of the screens between turns.
        heading: Names and short headings.
        body: Sentences.
        small: Notes and card names.
    """

    title_arabic: pygame.font.Font
    title: pygame.font.Font
    heading: pygame.font.Font
    body: pygame.font.Font
    small: pygame.font.Font

    @classmethod
    def for_layout(cls, layout: Layout) -> Fonts:
        """Load the fonts at the sizes the layout's scale asks for.

        Args:
            layout: The geometry of the window the fonts are for.

        Returns:
            The fonts.
        """
        return cls(
            title_arabic=load_arabic_font(ARABIC_TITLE, layout.px(theme.TITLE_SIZE)),
            title=load_font(BOLD, layout.px(theme.SCREEN_TITLE_SIZE)),
            heading=load_font(SEMIBOLD, layout.px(theme.HEADING_SIZE)),
            body=load_font(REGULAR, layout.px(theme.BODY_SIZE)),
            small=load_font(REGULAR, layout.px(theme.SMALL_SIZE)),
        )
