"""Card pictures: the 52 faces and the back, at the layout's card size.

The pictures are PNG files made by ``tools/render_cards.py``; ``assets/cards/CREDITS.txt``
gives their source and licence. Each is loaded on first use, shrunk with smoothing to the
card size and kept, so a frame only copies ready pictures.
"""

from __future__ import annotations

import pygame

from basra.core.cards import Card, Suit
from basra.gui.assets import load_image
from basra.gui.layout import Layout

CARDS_FOLDER: str = "cards"
"""Folder of the card pictures in ``basra/assets``."""
BACK_FILE: str = "back.png"
"""File name of the card back in ``basra/assets/cards``."""
_SUIT_LETTERS: dict[Suit, str] = {
    Suit.SPADES: "S",
    Suit.HEARTS: "H",
    Suit.DIAMONDS: "D",
    Suit.CLUBS: "C",
}


def card_file_name(card: Card) -> str:
    """Return the file name of a card's picture in ``basra/assets/cards``.

    Args:
        card: The card.

    Returns:
        The rank and the suit's letter, e.g. ``"10H.png"`` for the ten of hearts.
    """
    return f"{card.rank.value}{_SUIT_LETTERS[card.suit]}.png"


class CardRenderer:
    """Gives the card pictures of one layout and keeps every one it has made.

    Args:
        layout: The window geometry; it sets the card size.
    """

    def __init__(self, layout: Layout) -> None:
        self._size: tuple[int, int] = layout.card_size
        self._faces: dict[Card, pygame.Surface] = {}
        self._backs: dict[tuple[int, int], pygame.Surface] = {}
        self._back_picture: pygame.Surface | None = None
        """The back at its file size, kept to scale it to any size asked for."""

    def face(self, card: Card) -> pygame.Surface:
        """Return the face of a card, loaded on first use.

        Args:
            card: The card.

        Returns:
            A picture of the card's face at the layout's card size.
        """
        if card not in self._faces:
            picture: pygame.Surface = load_image(CARDS_FOLDER, card_file_name(card))
            self._faces[card] = self._shrink(picture, self._size)
        return self._faces[card]

    def back(self, size: tuple[int, int]) -> pygame.Surface:
        """Return the back of a card at any size, made on first use.

        Args:
            size: Width and height in pixels.

        Returns:
            A picture of a face-down card.
        """
        if size not in self._backs:
            if self._back_picture is None:
                self._back_picture = load_image(CARDS_FOLDER, BACK_FILE)
            self._backs[size] = self._shrink(self._back_picture, size)
        return self._backs[size]

    @staticmethod
    def _shrink(picture: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
        """Scale a large picture to its final size; smoothing averages the pixels."""
        return pygame.transform.smoothscale(picture, size).convert_alpha()
