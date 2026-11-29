"""The hand-over between turns: the two hands change places, then the next hand turns over.

The table stays in view the whole time, because both players may see it. Only the hands
move, and they move face down: the hand just played goes up to the opponent's place, around
the left of the tray, while the next player's hand comes down around the right. The new hand
turns face up only after its player clicks, card by card in a wave.
"""

from __future__ import annotations

import math

import pygame

from basra.core.cards import Card
from basra.gui import theme
from basra.gui.cards import CardRenderer
from basra.gui.layout import Layout
from basra.gui.motion import Point, clamp, curve, ease_in_out, lerp

SWAP_SECONDS: float = 0.7
"""How long the hands take to change places."""
SWAP_STAGGER: float = 0.05
"""Each card leaves this much later than the one before it."""
FLIP_SECONDS: float = 0.24
"""How long one card takes to turn over."""
FLIP_STAGGER: float = 0.09
"""Each card starts turning this much later than the one on its left."""
FLIP_LIFT: int = 26
"""How high a card rises, in design units, halfway through turning."""
EDGE_ON: float = 0.5
"""The moment a turning card shows its edge: before it the back is seen, after it the face."""
BEND_REACH: int = 880
"""How far left or right of the tray's centre the paths bend, in design units. A bent path
only goes half as far out as its bend point, so the cards pass just outside the tray and
never over the table."""


def swap_duration(card_count: int) -> float:
    """How long the swap lasts for the larger of the two hands.

    Args:
        card_count: The number of cards in the larger hand.

    Returns:
        Seconds, including the stagger of the last card.
    """
    return SWAP_SECONDS + SWAP_STAGGER * max(card_count - 1, 0)


def flip_duration(card_count: int) -> float:
    """How long the wave of turning cards lasts.

    Args:
        card_count: The number of cards in the hand.

    Returns:
        Seconds, including the stagger of the last card.
    """
    return FLIP_SECONDS + FLIP_STAGGER * max(card_count - 1, 0)


class HandoverPainter:
    """Draws the moving hands of the hand-over for one window size.

    Args:
        layout: The window geometry.
        cards: The card pictures, shared with the playing screen.
    """

    def __init__(self, layout: Layout, cards: CardRenderer) -> None:
        self._layout: Layout = layout
        self._cards: CardRenderer = cards

    def draw_swap(self, surface: pygame.Surface, seconds: float, counts: tuple[int, int]) -> None:
        """Draw the two face-down hands on their way to each other's places.

        Args:
            surface: The window surface, with the table already drawn.
            seconds: Time since the swap began.
            counts: Cards in the hand that leaves (it goes up) and in the hand that
                arrives (it comes down).
        """
        leaving, arriving = counts
        layout: Layout = self._layout
        centre: Point = layout.point(*theme.TRAY_CENTRE)
        reach: float = layout.px(BEND_REACH)
        paths: list[tuple[list[pygame.Rect], list[pygame.Rect], Point]] = [
            (
                layout.hand_rects(leaving),
                layout.opponent_rects(leaving),
                (centre[0] - reach, centre[1]),
            ),
            (
                layout.opponent_rects(arriving),
                layout.hand_rects(arriving),
                (centre[0] + reach, centre[1]),
            ),
        ]
        for starts, ends, bend in paths:
            for index, (start, end) in enumerate(zip(starts, ends, strict=True)):
                share: float = ease_in_out((seconds - index * SWAP_STAGGER) / SWAP_SECONDS)
                self._draw_back(surface, _between(start, end, bend, share))

    def draw_flip(self, surface: pygame.Surface, seconds: float, hand: tuple[Card, ...]) -> None:
        """Draw the next player's hand turning face up, left to right.

        Args:
            surface: The window surface, with the table already drawn.
            seconds: Time since the flip began.
            hand: The player's cards, in hand order.
        """
        lift: int = self._layout.px(FLIP_LIFT)
        for index, rect in enumerate(self._layout.hand_rects(len(hand))):
            share: float = clamp((seconds - index * FLIP_STAGGER) / FLIP_SECONDS)
            # The first half shows the back narrowing, the second the face widening.
            picture: pygame.Surface = (
                self._cards.back(rect.size) if share < EDGE_ON else self._cards.face(hand[index])
            )
            width: int = max(1, round(rect.width * abs(share - EDGE_ON) / EDGE_ON))
            narrowed: pygame.Surface = pygame.transform.smoothscale(picture, (width, rect.height))
            rise: int = round(lift * math.sin(math.pi * share))
            surface.blit(narrowed, narrowed.get_rect(midbottom=(rect.centerx, rect.bottom - rise)))

    def _draw_back(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        """Draw one card face down in a rectangle."""
        surface.blit(self._cards.back(rect.size), rect)


def _between(start: pygame.Rect, end: pygame.Rect, bend: Point, share: float) -> pygame.Rect:
    """A card's rectangle part of the way along a bent path, growing or shrinking."""
    centre: Point = curve(start.center, bend, end.center, share)
    width: float = lerp(start.width, end.width, share)
    height: float = lerp(start.height, end.height, share)
    moving: pygame.Rect = pygame.Rect(0, 0, round(width), round(height))
    moving.center = (round(centre[0]), round(centre[1]))
    return moving
