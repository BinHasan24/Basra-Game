"""Tests for the cards moving on the table: the flight of a played card and the deal."""

from __future__ import annotations

import random

import pygame
import pytest

from basra.core.capture import Capture, find_capture
from basra.core.cards import Card
from basra.core.game import TurnResult
from basra.core.view import PlayerView
from basra.gui import theme
from basra.gui.cards import CardRenderer
from basra.gui.effects import (
    DEAL_SECONDS,
    FLIGHT_SECONDS,
    PlayedCard,
    TableEffect,
)
from basra.gui.layout import Layout
from basra.play.match import Match, Stage
from helpers import new_match, play_until

SIZE: tuple[int, int] = (1600, 900)
LAYOUT: Layout = Layout(*SIZE)


def first_play(taking: bool) -> PlayedCard:
    """The first card of a match that takes something, or that takes nothing."""
    for seed in range(200):
        match: Match = new_match(seed)
        play_until(match, Stage.TURN, random.Random(seed))
        before: PlayerView = match.view
        for position, card in enumerate(before.hand):
            if bool(_captures(match, card)) is taking:
                match.select(position)
                result: TurnResult | None = match.play_selected()
                assert result is not None
                return PlayedCard(result, before, from_top=False)
    raise AssertionError("no such play found")


def _captures(match: Match, card: Card) -> tuple[Card, ...]:
    return find_capture(card, match.view.table_cards).captured


def faces_drawn(
    monkeypatch: pytest.MonkeyPatch, effect: TableEffect, times: list[float]
) -> set[Card]:
    seen: set[Card] = set()
    real_face = CardRenderer.face

    def recording(renderer: CardRenderer, card: Card) -> pygame.Surface:
        seen.add(card)
        return real_face(renderer, card)

    monkeypatch.setattr(CardRenderer, "face", recording)
    cards: CardRenderer = CardRenderer(LAYOUT)
    for now in times:
        effect.draw(pygame.Surface(SIZE), cards, LAYOUT, now)
    return seen


STEPS: list[float] = [step * 0.05 for step in range(30)]


def test_a_deal_alone_lasts_the_deal_time() -> None:
    deal: TableEffect = TableEffect(10.0)
    assert deal.duration == DEAL_SECONDS
    assert not deal.is_flying(10.1)
    assert not deal.is_over(10.0 + DEAL_SECONDS - 0.01)
    assert deal.is_over(10.0 + DEAL_SECONDS)


def test_a_play_flies_and_a_last_card_of_the_round_also_deals() -> None:
    played: PlayedCard = first_play(taking=True)
    effect: TableEffect = TableEffect.after_play(0.0, played)
    assert effect.deals is played.result.new_round_dealt is False
    assert effect.duration == FLIGHT_SECONDS
    assert effect.is_flying(FLIGHT_SECONDS - 0.01)
    assert not effect.is_flying(FLIGHT_SECONDS)
    with_deal: TableEffect = TableEffect(0.0, played, deals=True)
    assert with_deal.duration == FLIGHT_SECONDS + DEAL_SECONDS


@pytest.mark.parametrize("taking", [True, False])
def test_a_flight_draws_only_public_cards(monkeypatch: pytest.MonkeyPatch, taking: bool) -> None:
    played: PlayedCard = first_play(taking)
    seen: set[Card] = faces_drawn(monkeypatch, TableEffect.after_play(0.0, played), STEPS)
    public: set[Card] = set(played.before.table_cards) | {played.result.capture.card}
    assert played.result.capture.card in seen
    assert seen <= public, "a card still in a hand was drawn face up"


def test_a_deal_draws_no_face_at_all(monkeypatch: pytest.MonkeyPatch) -> None:
    assert not faces_drawn(monkeypatch, TableEffect(0.0), STEPS)


def test_a_deal_draws_small_backs_between_the_deck_and_the_hands() -> None:
    surface: pygame.Surface = pygame.Surface(SIZE)
    surface.fill((255, 0, 255))
    TableEffect(0.0).draw(surface, CardRenderer(LAYOUT), LAYOUT, DEAL_SECONDS / 4)
    changed: int = pygame.mask.from_threshold(surface, (255, 0, 255), (1, 1, 1, 255)).count()
    assert changed < SIZE[0] * SIZE[1]  # some backs are in flight


def test_a_basra_spreads_a_brass_ring_from_the_middle() -> None:
    played: PlayedCard = first_play(taking=True)
    capture = played.result.capture
    basra: PlayedCard = PlayedCard(
        TurnResult(played.result.seat, Capture(capture.card, capture.captured, is_basra=True)),
        played.before,
        from_top=True,
    )
    surface: pygame.Surface = pygame.Surface(SIZE)
    TableEffect.after_play(0.0, basra).draw(surface, CardRenderer(LAYOUT), LAYOUT, 0.6)
    centre: tuple[int, int] = LAYOUT.point(*theme.TRAY_CENTRE)
    ring_radius: int = LAYOUT.px(theme.RIPPLE_START + theme.RIPPLE_GROWTH * (0.6 / 0.78 - 0.5) * 2)
    ring: tuple[int, int] = (centre[0], centre[1] - ring_radius + 1)
    assert surface.get_at(ring)[:3] == theme.BRASS


def played_card_centre(monkeypatch: pytest.MonkeyPatch, played: PlayedCard) -> tuple[int, int]:
    """Where the played card is drawn as its flight begins.

    Every face is drawn as a plain block, the played card's in green.
    """
    green: tuple[int, int, int] = (0, 255, 0)

    def block(renderer: CardRenderer, card: Card) -> pygame.Surface:
        face: pygame.Surface = pygame.Surface(LAYOUT.card_size)
        face.fill(green if card == played.result.capture.card else (0, 0, 255))
        return face

    monkeypatch.setattr(CardRenderer, "face", block)
    surface: pygame.Surface = pygame.Surface(SIZE)
    TableEffect.after_play(0.0, played).draw(surface, CardRenderer(LAYOUT), LAYOUT, 0.0)
    drawn: list[pygame.Rect] = pygame.mask.from_threshold(
        surface, green, (1, 1, 1, 255)
    ).get_bounding_rects()
    return drawn[0].center


def test_a_card_leaves_from_the_hand_that_played_it(monkeypatch: pytest.MonkeyPatch) -> None:
    played: PlayedCard = first_play(taking=False)
    position: int = played.before.hand.index(played.result.capture.card)
    count: int = len(played.before.hand)
    assert played_card_centre(monkeypatch, played) == LAYOUT.hand_rects(count)[position].center
    from_top: PlayedCard = PlayedCard(played.result, played.before, from_top=True)
    top: tuple[int, int] = LAYOUT.opponent_rects(count)[position].center
    x, y = played_card_centre(monkeypatch, from_top)
    assert x == top[0]
    assert abs(y - top[1]) < LAYOUT.px(theme.CARD_HEIGHT) / 8  # cut a little by the screen's top
