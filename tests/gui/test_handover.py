"""Tests for the hand-over painter: the swap and the flip."""

from __future__ import annotations

import pygame
import pytest

from basra.core.cards import Card
from basra.gui.cards import CardRenderer
from basra.gui.handover import (
    FLIP_SECONDS,
    FLIP_STAGGER,
    SWAP_SECONDS,
    SWAP_STAGGER,
    HandoverPainter,
    flip_duration,
    swap_duration,
)
from basra.gui.layout import Layout
from helpers import cards

LAYOUT: Layout = Layout(1600, 900)
HAND: list[Card] = cards("Qh 10c Ad 5s")


def faces_drawn(monkeypatch: pytest.MonkeyPatch) -> set[Card]:
    """Record every face the card renderer is asked for from now on."""
    seen: set[Card] = set()
    real_face = CardRenderer.face

    def recording(renderer: CardRenderer, card: Card) -> pygame.Surface:
        seen.add(card)
        return real_face(renderer, card)

    monkeypatch.setattr(CardRenderer, "face", recording)
    return seen


def test_durations_include_the_stagger_of_the_last_card() -> None:
    assert swap_duration(4) == pytest.approx(SWAP_SECONDS + 3 * SWAP_STAGGER)
    assert flip_duration(1) == FLIP_SECONDS
    assert flip_duration(4) == pytest.approx(FLIP_SECONDS + 3 * FLIP_STAGGER)


@pytest.mark.parametrize("seconds", [0.0, 0.3, 0.6, 2.0])
def test_the_swap_shows_only_backs(monkeypatch: pytest.MonkeyPatch, seconds: float) -> None:
    seen: set[Card] = faces_drawn(monkeypatch)
    painter: HandoverPainter = HandoverPainter(LAYOUT, CardRenderer(LAYOUT))
    surface: pygame.Surface = pygame.Surface((1600, 900))
    painter.draw_swap(surface, seconds, (3, 4))
    assert not seen


def test_at_the_end_of_the_swap_the_new_hand_sits_in_the_hand_places() -> None:
    painter: HandoverPainter = HandoverPainter(LAYOUT, CardRenderer(LAYOUT))
    surface: pygame.Surface = pygame.Surface((1600, 900))
    surface.fill((255, 0, 255))
    painter.draw_swap(surface, swap_duration(4), (0, 4))
    for rect in LAYOUT.hand_rects(4):
        assert surface.get_at(rect.center)[:3] != (255, 0, 255)


def test_the_flip_shows_backs_first_and_faces_at_the_end(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: set[Card] = faces_drawn(monkeypatch)
    painter: HandoverPainter = HandoverPainter(LAYOUT, CardRenderer(LAYOUT))
    surface: pygame.Surface = pygame.Surface((1600, 900))
    painter.draw_flip(surface, 0.0, tuple(HAND))
    assert not seen
    painter.draw_flip(surface, flip_duration(len(HAND)), tuple(HAND))
    assert seen == set(HAND)
