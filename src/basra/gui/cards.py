"""Drawing cards: faces and backs, for one card size.

Each picture is drawn once at twice the size and shrunk (``theme.SUPERSAMPLE``), which
smooths the edges of the shapes, and then kept: the same 52 faces are drawn every frame,
so they are never drawn twice.
"""

from __future__ import annotations

import logging

import pygame

from basra.core.cards import Card, Rank, Suit
from basra.gui import theme
from basra.gui.assets import BOLD, load_font
from basra.gui.layout import Layout
from basra.gui.suits import draw_suit, suit_color

logger: logging.Logger = logging.getLogger(__name__)

_PICTURE_RANKS: frozenset[Rank] = frozenset({Rank.JACK, Rank.QUEEN, Rank.KING})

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
    """Draws the cards of one layout and keeps every picture it has drawn.

    Args:
        layout: The window geometry; it sets the card size.
    """

    def __init__(self, layout: Layout) -> None:
        self._size: tuple[int, int] = layout.card_size
        self._unit: float = layout.scale * theme.SUPERSAMPLE
        """Pixels per design unit on the large surface a card is first drawn on."""
        self._rank_font: pygame.font.Font = load_font(BOLD, self._big(theme.CARD_RANK_SIZE))
        self._letter_font: pygame.font.Font = load_font(BOLD, self._big(theme.PICTURE_LETTER_SIZE))
        self._faces: dict[Card, pygame.Surface] = {}
        self._backs: dict[tuple[int, int], pygame.Surface] = {}

    def face(self, card: Card) -> pygame.Surface:
        """Return the face of a card, drawn on first use.

        Args:
            card: The card.

        Returns:
            A picture of the card's face at the layout's card size.
        """
        if card not in self._faces:
            self._faces[card] = self._shrink(self._draw_face(card), self._size)
        return self._faces[card]

    def back(self, size: tuple[int, int]) -> pygame.Surface:
        """Return the back of a card at any size, drawn on first use.

        Args:
            size: Width and height in pixels.

        Returns:
            A picture of a face-down card.
        """
        if size not in self._backs:
            self._backs[size] = self._shrink(self._draw_back(), size)
        return self._backs[size]

    def _big(self, length: float) -> int:
        """Convert design units to pixels on the large drawing surface."""
        return max(1, round(length * self._unit))

    def _blank(self, color: theme.Color) -> pygame.Surface:
        """Return a large transparent surface holding a rounded card body."""
        width, height = self._size
        surface: pygame.Surface = pygame.Surface(
            (width * theme.SUPERSAMPLE, height * theme.SUPERSAMPLE), pygame.SRCALPHA
        )
        pygame.draw.rect(
            surface, color, surface.get_rect(), border_radius=self._big(theme.CARD_RADIUS)
        )
        return surface

    def _draw_face(self, card: Card) -> pygame.Surface:
        """Draw a face: a thin inner frame, the middle, and the two corners."""
        surface: pygame.Surface = self._blank(theme.BONE)
        body: pygame.Rect = surface.get_rect()
        inner: pygame.Rect = body.inflate(
            -2 * self._big(theme.CARD_INSET), -2 * self._big(theme.CARD_INSET)
        )
        pygame.draw.rect(
            surface, theme.CARD_LINE, inner, self._big(1), self._big(theme.CARD_RADIUS - 3)
        )
        if card.rank in _PICTURE_RANKS:
            self._draw_letter(surface, card)
        else:
            draw_suit(surface, card.suit, body.center, self._big(theme.CENTRE_PIP))
        corner: pygame.Surface = self._draw_corner(card)
        padding: int = self._big(theme.CORNER_PADDING)
        surface.blit(corner, (padding, padding))
        turned: pygame.Surface = pygame.transform.rotate(corner, 180)
        surface.blit(
            turned, turned.get_rect(bottomright=(body.right - padding, body.bottom - padding))
        )
        return surface

    def _draw_letter(self, surface: pygame.Surface, card: Card) -> None:
        """Draw a jack, queen or king as its letter, large, over a small suit symbol."""
        letter: pygame.Surface = self._letter_font.render(
            str(card.rank), True, suit_color(card.suit)
        )
        pip: int = self._big(theme.PICTURE_PIP)
        body: pygame.Rect = surface.get_rect()
        top: int = body.centery - (letter.get_height() + pip) // 2
        surface.blit(letter, letter.get_rect(midtop=(body.centerx, top)))
        draw_suit(surface, card.suit, (body.centerx, top + letter.get_height() + pip / 2), pip)

    def _draw_corner(self, card: Card) -> pygame.Surface:
        """Draw the rank with a small suit under it, as printed in a card's corner."""
        rank: pygame.Surface = self._rank_font.render(str(card.rank), True, suit_color(card.suit))
        pip: int = self._big(theme.CORNER_PIP)
        corner: pygame.Surface = pygame.Surface(
            (max(rank.get_width(), pip), rank.get_height() + pip), pygame.SRCALPHA
        )
        corner.blit(rank, rank.get_rect(midtop=(corner.get_width() // 2, 0)))
        draw_suit(corner, card.suit, (corner.get_width() / 2, rank.get_height() + pip / 2), pip)
        return corner

    def _draw_back(self) -> pygame.Surface:
        """Draw a back: deep red with a brass inner line and a brass diamond."""
        surface: pygame.Surface = self._blank(theme.CARD_BACK)
        body: pygame.Rect = surface.get_rect()
        inner: pygame.Rect = body.inflate(
            -2 * self._big(theme.CARD_INSET), -2 * self._big(theme.CARD_INSET)
        )
        pygame.draw.rect(
            surface, theme.BRASS, inner, self._big(2), self._big(theme.CARD_RADIUS - 3)
        )
        half: float = self._big(theme.CENTRE_PIP) / 2
        x, y = body.center
        points: list[tuple[float, float]] = [
            (x, y - half),
            (x + 0.72 * half, y),
            (x, y + half),
            (x - 0.72 * half, y),
        ]
        pygame.draw.polygon(surface, theme.BRASS, points, self._big(2))
        return surface

    @staticmethod
    def _shrink(surface: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
        """Shrink a large drawing to its final size; smoothing averages the edges."""
        return pygame.transform.smoothscale(surface, size).convert_alpha()
