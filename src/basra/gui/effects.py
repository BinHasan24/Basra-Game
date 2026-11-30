"""Cards moving on the table: a played card flying in, a capture being taken, a deal.

These movements only show what both players may see. A played card is public once it is
played, the cards it takes were on the table, and dealt cards fly face down, so no effect
ever shows a card of either hand.

A played card's flight has two halves. In the first it flies from the hand to the table; in
the second it goes on to its player's pile, and the cards it took follow it there. A card
that takes nothing stops in the first free place on the table instead. If the play emptied
both hands, the next deal follows the flight.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from basra.core.cards import Card
from basra.core.constants import CARDS_PER_DEAL, PLAYER_COUNT
from basra.core.game import TurnResult
from basra.core.view import PlayerView
from basra.gui import theme
from basra.gui.cards import CardRenderer
from basra.gui.layout import Layout
from basra.gui.motion import Point, ease_in_out, lerp

FLIGHT_SECONDS: float = 0.78
"""How long a played card takes from the hand to its player's pile."""
ARRIVAL: float = 0.5
"""The share of the flight at which the card reaches the table and starts the capture."""
DEAL_SECONDS: float = 0.55
"""How long a deal takes."""
DEAL_TRIP: float = 0.5
"""The share of the deal one card takes to reach its place; the next leaves a little later."""
DEALT_CARDS: int = CARDS_PER_DEAL * PLAYER_COUNT


@dataclass(frozen=True, slots=True)
class PlayedCard:
    """A card on its way from a hand to the table.

    Attributes:
        result: What the card did.
        before: The view of the player who played it, as it was just before.
        from_top: True if it leaves the hand at the top of the screen (a bot's).
    """

    result: TurnResult
    before: PlayerView
    from_top: bool

    def draw(
        self, surface: pygame.Surface, cards: CardRenderer, layout: Layout, share: float
    ) -> None:
        """Draw the table as it was before the play, and the card at ``share`` of its flight.

        Args:
            surface: The window surface, with the playing screen drawn without its table.
            cards: The card pictures for this window size.
            layout: The window geometry.
            share: How far along the flight, from 0 to 1.
        """
        card: Card = self.result.capture.card
        taken: tuple[Card, ...] = self.result.capture.captured
        table: tuple[Card, ...] = self.before.table_cards
        places: dict[Card, pygame.Rect] = dict(
            zip(table, layout.table_rects(len(table)), strict=True)
        )
        for staying in (c for c in table if c not in taken):
            surface.blit(cards.face(staying), places[staying])
        landing: Point = (
            layout.point(*theme.TRAY_CENTRE)
            if taken
            else layout.table_rects(len(table) + 1)[-1].center  # the first free place
        )
        if share < ARRIVAL:
            for card_taken in taken:
                surface.blit(cards.face(card_taken), places[card_taken])
            position: Point = _eased(self._hand_place(layout), landing, share / ARRIVAL)
        else:
            gathered: float = (share - ARRIVAL) / (1 - ARRIVAL)
            pile: Point = layout.point(*(theme.PILE_TOP if self.from_top else theme.PILE_BOTTOM))
            position = _eased(landing, pile if taken else landing, gathered)
            for card_taken in taken:
                face: pygame.Surface = cards.face(card_taken)
                following: Point = _eased(places[card_taken].center, position, gathered)
                surface.blit(face, face.get_rect(center=following))
            if self.result.capture.is_basra:
                _draw_ripple(surface, layout, landing, gathered)
        face = cards.face(card)
        surface.blit(face, face.get_rect(center=position))

    def _hand_place(self, layout: Layout) -> Point:
        """Where the played card was in its hand: at the top for a bot, at the bottom otherwise."""
        hand: tuple[Card, ...] = self.before.hand
        rects: list[pygame.Rect] = (
            layout.opponent_rects(len(hand)) if self.from_top else layout.hand_rects(len(hand))
        )
        return rects[hand.index(self.result.capture.card)].center


@dataclass(frozen=True, slots=True)
class TableEffect:
    """Cards moving after a play, or a deal on its own.

    Attributes:
        start: When it began, on the game clock.
        played: The card played, or ``None`` for a deal on its own.
        deals: True if a deal follows: at the start of a hand, or after the last card of
            a round.
    """

    start: float
    played: PlayedCard | None = None
    deals: bool = True

    @classmethod
    def after_play(cls, start: float, played: PlayedCard) -> TableEffect:
        """The flight of a played card, and the deal if the play emptied both hands.

        Args:
            start: The time now, on the game clock.
            played: The card and where it comes from.

        Returns:
            The effect.
        """
        return cls(start, played, deals=played.result.new_round_dealt)

    @property
    def duration(self) -> float:
        """How long the whole effect lasts, in seconds."""
        flight: float = FLIGHT_SECONDS if self.played is not None else 0.0
        return flight + (DEAL_SECONDS if self.deals else 0.0)

    def is_flying(self, now: float) -> bool:
        """True while a played card is in the air; the table is then drawn by this effect.

        Args:
            now: The time on the game clock.
        """
        return self.played is not None and now - self.start < FLIGHT_SECONDS

    def is_over(self, now: float) -> bool:
        """True once everything has arrived.

        Args:
            now: The time on the game clock.
        """
        return now - self.start >= self.duration

    def draw(
        self, surface: pygame.Surface, cards: CardRenderer, layout: Layout, now: float
    ) -> None:
        """Draw the moving cards over the playing screen.

        While a card flies, the screen under it must be drawn without its table cards: this
        draws the table as it was before the play, with the taken cards moving.

        Args:
            surface: The window surface, with the playing screen already drawn.
            cards: The card pictures for this window size.
            layout: The window geometry.
            now: The time on the game clock.
        """
        elapsed: float = now - self.start
        if self.played is not None and elapsed < FLIGHT_SECONDS:
            self.played.draw(surface, cards, layout, elapsed / FLIGHT_SECONDS)
        elif self.deals:
            flown: float = FLIGHT_SECONDS if self.played is not None else 0.0
            _draw_deal(surface, cards, layout, (elapsed - flown) / DEAL_SECONDS)


def _draw_ripple(surface: pygame.Surface, layout: Layout, centre: Point, share: float) -> None:
    """The brass ring of a basra, spreading as the cards are gathered."""
    radius: int = layout.px(theme.RIPPLE_START + theme.RIPPLE_GROWTH * share)
    pygame.draw.circle(surface, theme.BRASS, centre, radius, layout.px(theme.RIPPLE_WIDTH))


def _draw_deal(surface: pygame.Surface, cards: CardRenderer, layout: Layout, share: float) -> None:
    """Small face-down cards flying from the deck, one at a time, up and down in turn."""
    width, height = layout.card_size
    back: pygame.Surface = cards.back(
        (max(1, int(width * theme.DEAL_CARD_SCALE)), max(1, int(height * theme.DEAL_CARD_SCALE)))
    )
    deck: Point = layout.point(*theme.DECK_POINT)
    for index in range(DEALT_CARDS):
        trip: float = share / DEAL_TRIP - index / DEALT_CARDS
        if 0 <= trip <= 1:
            place: Point = layout.point(
                theme.DEAL_LEFT + theme.DEAL_STEP * (index // PLAYER_COUNT),
                theme.DEAL_TOP if index % PLAYER_COUNT else theme.DEAL_BOTTOM,
            )
            position: Point = _eased(deck, place, trip)
            surface.blit(back, back.get_rect(center=position))


def _eased(start: Point, end: Point, share: float) -> tuple[int, int]:
    """The point ``share`` of the way from ``start`` to ``end``, slow at both ends."""
    eased: float = ease_in_out(share)
    return round(lerp(start[0], end[0], eased)), round(lerp(start[1], end[1], eased))
