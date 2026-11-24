"""Tests for the card pictures at the layout's card size."""

from __future__ import annotations

import pygame
import pytest

from basra.core.cards import Card, full_deck
from basra.gui import theme
from basra.gui.cards import CardRenderer
from basra.gui.layout import Layout
from helpers import SCREEN_SIZES


@pytest.mark.parametrize("size", SCREEN_SIZES)
def test_every_face_has_the_card_size(size: tuple[int, int]) -> None:
    layout: Layout = Layout(*size)
    renderer: CardRenderer = CardRenderer(layout)
    for card in full_deck():
        assert renderer.face(card).get_size() == layout.card_size


def test_a_face_is_loaded_once_and_kept() -> None:
    renderer: CardRenderer = CardRenderer(Layout(1600, 900))
    card: Card = Card.parse("8d")
    assert renderer.face(card) is renderer.face(card)


@pytest.mark.parametrize("size", SCREEN_SIZES)
def test_every_face_is_rounded_like_the_ring_and_the_veil(size: tuple[int, int]) -> None:
    layout: Layout = Layout(*size)
    radius: int = layout.px(theme.CARD_RADIUS)
    renderer: CardRenderer = CardRenderer(layout)
    for card in full_deck():
        face: pygame.Surface = renderer.face(card)
        right, bottom = face.get_width() - 1, face.get_height() - 1
        for corner in [(0, 0), (right, 0), (0, bottom), (right, bottom)]:
            assert face.get_at(corner).a == 0, card
        # Just inside the curve the card is solid.
        assert face.get_at((radius, radius)).a > 240, card


def test_hearts_are_red_and_spades_dark_in_the_middle_of_an_ace() -> None:
    renderer: CardRenderer = CardRenderer(Layout(1600, 900))
    heart: pygame.Surface = renderer.face(Card.parse("Ah"))
    spade: pygame.Surface = renderer.face(Card.parse("As"))
    red, green, _, _ = heart.get_at(heart.get_rect().center)
    assert red > 150 > green
    assert max(spade.get_at(spade.get_rect().center)[:3]) < 80


def test_a_back_has_the_size_asked_for_and_is_kept() -> None:
    renderer: CardRenderer = CardRenderer(Layout(1600, 900))
    back: pygame.Surface = renderer.back((60, 90))
    assert back.get_size() == (60, 90)
    assert renderer.back((60, 90)) is back
