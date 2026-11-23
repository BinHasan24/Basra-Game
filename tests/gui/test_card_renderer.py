"""Tests for drawing cards and suit symbols."""

from __future__ import annotations

import pygame
import pytest

from basra.core.cards import Card, Suit, full_deck
from basra.gui import theme
from basra.gui.cards import CardRenderer
from basra.gui.layout import Layout
from basra.gui.suits import draw_suit, suit_color
from helpers import SCREEN_SIZES


def rgb(surface: pygame.Surface, point: tuple[int, int]) -> tuple[int, int, int]:
    """Return a pixel's colour without its opacity."""
    red, green, blue, _ = surface.get_at(point)
    return red, green, blue


@pytest.mark.parametrize(
    ("suit", "color"),
    [
        (Suit.HEARTS, theme.TEA_RED),
        (Suit.DIAMONDS, theme.TEA_RED),
        (Suit.SPADES, theme.INK),
        (Suit.CLUBS, theme.INK),
    ],
)
def test_hearts_and_diamonds_are_red_and_the_others_ink(suit: Suit, color: theme.Color) -> None:
    assert suit_color(suit) == color


@pytest.mark.parametrize("suit", list(Suit))
def test_a_suit_symbol_fills_its_centre(suit: Suit) -> None:
    surface: pygame.Surface = pygame.Surface((100, 100))
    surface.fill(theme.BONE)
    draw_suit(surface, suit, (50, 50), 60)
    assert rgb(surface, (50, 50)) == suit_color(suit)


@pytest.mark.parametrize("size", SCREEN_SIZES)
def test_every_face_has_the_card_size(size: tuple[int, int]) -> None:
    layout: Layout = Layout(*size)
    renderer: CardRenderer = CardRenderer(layout)
    for card in full_deck():
        assert renderer.face(card).get_size() == layout.card_size


def test_a_face_is_drawn_once_and_kept() -> None:
    renderer: CardRenderer = CardRenderer(Layout(1600, 900))
    card: Card = Card.parse("8d")
    assert renderer.face(card) is renderer.face(card)


@pytest.mark.parametrize("text", ["5h", "5s"])
def test_a_number_card_shows_its_suit_in_the_middle(text: str) -> None:
    card: Card = Card.parse(text)
    face: pygame.Surface = CardRenderer(Layout(1600, 900)).face(card)
    assert rgb(face, face.get_rect().center) == suit_color(card.suit)


def test_the_corners_of_a_face_are_transparent() -> None:
    face: pygame.Surface = CardRenderer(Layout(1600, 900)).face(Card.parse("Qh"))
    assert face.get_at((0, 0)).a == 0


def test_a_back_has_the_size_asked_for_and_is_kept() -> None:
    renderer: CardRenderer = CardRenderer(Layout(1600, 900))
    back: pygame.Surface = renderer.back((60, 90))
    assert back.get_size() == (60, 90)
    assert renderer.back((60, 90)) is back
