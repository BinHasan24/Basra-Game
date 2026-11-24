"""Drawing the playing screen from what the current player may see.

``TablePainter`` draws a ``TableState``: the player's ``PlayerView`` plus the names, the
selected card and the last move. It only draws. The capture preview comes from the
engine's ``find_capture``, never from rules written here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

import pygame

from basra.core.capture import Capture, find_capture
from basra.core.cards import Card
from basra.core.constants import ROUNDS_PER_HAND
from basra.core.view import PlayerView
from basra.gui import theme
from basra.gui.assets import Fonts
from basra.gui.cards import CardRenderer
from basra.gui.layout import Layout
from basra.gui.text import TextCache, wrap
from basra.gui.tray import TrayBackground
from basra.play.messages import card_name_lines, preview_parts

TITLE_ARABIC: str = "باصرة"


class HandShown(Enum):
    """How the current player's hand is drawn."""

    FACE_UP = auto()
    """Their turn: the cards are shown and can be chosen."""
    FACE_DOWN = auto()
    """Waiting for the player to click: the cards are shown as backs."""
    HIDDEN = auto()
    """Not drawn here: another painter is moving or turning them."""


@dataclass(frozen=True, slots=True)
class TableState:
    """Everything the playing screen shows.

    Attributes:
        view: What the current player may see.
        names: Both players' names, in seat order.
        selected: Position in the hand of the selected card, or ``None``.
        last_move: What the previous player did, in words, or ``None``.
        show_card_names: True to write every hand card's English name under it. The chosen
            card always shows its name.
        hint: How to play, shown under the status line, or ``None``.
        hints: True to show what the chosen card would take; False shows only its name,
            which makes the game harder.
        hand_shown: How the current player's hand is drawn.
        opponent_shown: False while the opponent's cards are being moved elsewhere.
        banner: A short message on a plate above the hand, or ``None``.
        turn_seat: Whose turn it is, when that is not the player whose view is drawn (a
            bot's turn, seen from the person's side). ``None`` means the view's own seat.
    """

    view: PlayerView
    names: tuple[str, ...]
    selected: int | None = None
    last_move: str | None = None
    show_card_names: bool = False
    hint: str | None = None
    hints: bool = True
    hand_shown: HandShown = HandShown.FACE_UP
    opponent_shown: bool = True
    banner: str | None = None
    turn_seat: int | None = None

    @property
    def seat_to_play(self) -> int:
        """The seat whose turn it is."""
        return self.view.seat if self.turn_seat is None else self.turn_seat

    @property
    def preview(self) -> Capture | None:
        """What the chosen card would take, from the engine, or ``None`` (also with hints off)."""
        if not self.hints or self.hand_shown is not HandShown.FACE_UP:
            return None
        if self.selected is None or not 0 <= self.selected < len(self.view.hand):
            return None
        return find_capture(self.view.hand[self.selected], self.view.table_cards)


class TablePainter:
    """Draws the playing screen for one window size.

    Args:
        layout: The window geometry.
        tray: The background to share with other screens; a new one if ``None``.
        fonts: The fonts to share with other screens; loaded if ``None``.
    """

    def __init__(
        self, layout: Layout, tray: TrayBackground | None = None, fonts: Fonts | None = None
    ) -> None:
        self._layout: Layout = layout
        self._fonts: Fonts = fonts if fonts is not None else Fonts.for_layout(layout)
        self._cards: CardRenderer = CardRenderer(layout)
        self._tray: TrayBackground = tray if tray is not None else TrayBackground(layout)
        self._text: TextCache = TextCache()
        self._veil: pygame.Surface = self._draw_veil()
        self._glows: dict[theme.Color, pygame.Surface] = {}

    def draw(self, surface: pygame.Surface, state: TableState) -> None:
        """Draw the whole screen.

        Args:
            surface: The window surface.
            state: What to show.
        """
        surface.blit(self._tray.surface(), (0, 0))
        self._draw_header(surface, state)
        self._draw_hint(surface, state.hint)
        self._draw_opponent(surface, state)
        self._draw_table(surface, state)
        self._draw_preview(surface, state.preview)
        self._draw_hand(surface, state)
        self._draw_banner(surface, state)
        self._draw_last_move(surface, state.last_move)
        self._draw_scores(surface, state)

    def _draw_header(self, surface: pygame.Surface, state: TableState) -> None:
        """The Arabic title, whose turn it is, and the hand, round and deck size."""
        view: PlayerView = state.view
        layout: Layout = self._layout
        title: pygame.Surface = self._text.render(
            self._fonts.title_arabic, TITLE_ARABIC, theme.BRASS
        )
        right_edge: tuple[int, int] = layout.point(
            theme.DESIGN_WIDTH - theme.MARGIN, theme.HEADER_TOP
        )
        surface.blit(title, title.get_rect(topright=right_edge))
        turn: str = f"{state.names[state.seat_to_play]}'s turn"
        surface.blit(
            self._text.render(self._fonts.heading, turn, theme.TEXT),
            layout.point(theme.MARGIN, theme.TURN_TOP),
        )
        status: str = (
            f"Hand {view.hand_number}, round {view.round_number} of {ROUNDS_PER_HAND}. "
            f"Deck {view.deck_size}."
        )
        surface.blit(
            self._text.render(self._fonts.small, status, theme.TEXT_QUIET),
            layout.point(theme.MARGIN, theme.STATUS_TOP),
        )

    def _draw_hint(self, surface: pygame.Surface, hint: str | None) -> None:
        """How to play, in small quiet lines under the status."""
        if hint is None:
            return
        left, top = self._layout.point(theme.MARGIN, theme.HINT_TOP)
        for line in wrap(hint, self._fonts.small, self._layout.px(theme.HINT_WIDTH)):
            words: pygame.Surface = self._text.render(self._fonts.small, line, theme.TEXT_QUIET)
            surface.blit(words, (left, top))
            top += words.get_height()

    @property
    def cards(self) -> CardRenderer:
        """The card pictures of this layout, to share with other painters."""
        return self._cards

    def _draw_opponent(self, surface: pygame.Surface, state: TableState) -> None:
        """The opponent's cards face down, and how many there are."""
        if not state.opponent_shown:
            return
        rects: list[pygame.Rect] = self._layout.opponent_rects(state.view.opponent_card_count)
        for rect in rects:
            surface.blit(self._cards.back(rect.size), rect)
        if not rects:
            return
        opponent: str = state.names[1 - state.view.seat]
        count: str = "1 card" if len(rects) == 1 else f"{len(rects)} cards"
        words: pygame.Surface = self._text.render(
            self._fonts.small, f"{opponent}, {count}", theme.TEXT
        )
        padding: int = self._layout.px(theme.LABEL_PADDING)
        label: pygame.Rect = words.get_rect().inflate(2 * padding, padding)
        label.midleft = (rects[-1].right + self._layout.px(theme.CARD_GAP), rects[-1].centery)
        pygame.draw.rect(surface, theme.PANEL, label, border_radius=label.height // 2)
        surface.blit(words, words.get_rect(center=label.center))

    def _draw_table(self, surface: pygame.Surface, state: TableState) -> None:
        """The table cards; in a preview, taken cards rise and glow, the others dim.

        Each taken card glows in its group's colour, so "3 + 5" and "8" look different.
        """
        table: tuple[Card, ...] = state.view.table_cards
        preview: Capture | None = state.preview
        group_of: dict[Card, int] = {}
        if preview is not None:
            group_of = {
                card: number for number, group in enumerate(preview.groups) for card in group
            }
        taken: set[int] = {index for index, card in enumerate(table) if card in group_of}
        for index, rect in enumerate(self._layout.table_rects(len(table), raised=taken)):
            card: Card = table[index]
            if card in group_of:
                color: theme.Color = group_color(group_of[card])
                self._draw_glow(surface, rect, color)
                surface.blit(self._cards.face(card), rect)
                self._draw_ring(surface, rect, color)
            else:
                surface.blit(self._cards.face(card), rect)
                if preview is not None:
                    surface.blit(self._veil, rect)

    def _draw_preview(self, surface: pygame.Surface, preview: Capture | None) -> None:
        """The pill under the table that says what the chosen card would do.

        Each group's numbers have the colour of that group's cards.
        """
        if preview is None:
            return
        pieces: list[pygame.Surface] = [
            self._text.render(
                self._fonts.body, text, theme.TEXT if group is None else group_color(group)
            )
            for text, group in preview_parts(preview)
        ]
        width: int = sum(piece.get_width() for piece in pieces)
        pill: pygame.Rect = self._layout.preview_rect(width)
        radius: int = pill.height // 2
        pygame.draw.rect(surface, theme.PANEL, pill, border_radius=radius)
        pygame.draw.rect(surface, theme.BRASS, pill, self._layout.px(2), radius)
        left: int = pill.centerx - width // 2
        for piece in pieces:
            surface.blit(piece, piece.get_rect(midleft=(left, pill.centery)))
            left += piece.get_width()

    def _draw_hand(self, surface: pygame.Surface, state: TableState) -> None:
        """The current player's cards; the chosen one is lifted, ringed and named."""
        hand: tuple[Card, ...] = state.view.hand
        if state.hand_shown is HandShown.HIDDEN:
            return
        if state.hand_shown is HandShown.FACE_DOWN:
            for rect in self._layout.hand_rects(len(hand)):
                surface.blit(self._cards.back(rect.size), rect)
            return
        for index, rect in enumerate(self._layout.hand_rects(len(hand), state.selected)):
            surface.blit(self._cards.face(hand[index]), rect)
            if index == state.selected:
                self._draw_ring(surface, rect, theme.BRASS)
            if state.show_card_names or index == state.selected:
                self._draw_card_name(surface, hand[index], rect)

    def _draw_banner(self, surface: pygame.Surface, state: TableState) -> None:
        """A message on a brass-edged plate, centred above the hand."""
        if state.banner is None:
            return
        words: pygame.Surface = self._text.render(self._fonts.body, state.banner, theme.BRASS)
        padding: int = self._layout.px(theme.LABEL_PADDING)
        plate: pygame.Rect = words.get_rect().inflate(4 * padding, 2 * padding)
        plate.center = self._layout.point(theme.DESIGN_WIDTH / 2, theme.BANNER_CENTRE)
        radius: int = plate.height // 2
        pygame.draw.rect(surface, theme.PANEL, plate, border_radius=radius)
        pygame.draw.rect(surface, theme.BRASS, plate, self._layout.px(2), radius)
        surface.blit(words, words.get_rect(center=plate.center))

    def _draw_card_name(self, surface: pygame.Surface, card: Card, rect: pygame.Rect) -> None:
        """Write a card's English name on two lines under it."""
        top: int = rect.bottom + self._layout.px(theme.NAME_GAP)
        for line in card_name_lines(card):
            words: pygame.Surface = self._text.render(self._fonts.small, line, theme.TEXT_QUIET)
            surface.blit(words, words.get_rect(midtop=(rect.centerx, top)))
            top += words.get_height()

    def _draw_last_move(self, surface: pygame.Surface, last_move: str | None) -> None:
        """What the previous player did, wrapped, at the bottom left."""
        if last_move is None:
            return
        left, top = self._layout.point(theme.MARGIN, theme.LAST_MOVE_TOP)
        label: pygame.Surface = self._text.render(self._fonts.small, "Last move", theme.TEXT_QUIET)
        surface.blit(label, (left, top))
        top += label.get_height() + self._layout.px(theme.LINE_GAP)
        for line in wrap(last_move, self._fonts.body, self._layout.px(theme.LAST_MOVE_WIDTH)):
            words: pygame.Surface = self._text.render(self._fonts.body, line, theme.TEXT)
            surface.blit(words, (left, top))
            top += words.get_height()

    def _draw_scores(self, surface: pygame.Surface, state: TableState) -> None:
        """One plate per seat with the name and the score; the current seat in brass."""
        padding: int = self._layout.px(theme.PANEL_PADDING)
        radius: int = self._layout.px(theme.PANEL_RADIUS)
        for seat, plate in enumerate(self._layout.score_rects()):
            edge: theme.Color = theme.BRASS if seat == state.seat_to_play else theme.PANEL_EDGE
            pygame.draw.rect(surface, theme.PANEL, plate, border_radius=radius)
            pygame.draw.rect(surface, edge, plate, self._layout.px(1.5), radius)
            name: pygame.Surface = self._text.render(
                self._fonts.heading, state.names[seat], theme.TEXT
            )
            surface.blit(name, name.get_rect(midleft=(plate.left + padding, plate.centery)))
            score: pygame.Surface = self._text.render(
                self._fonts.heading, f"{state.view.scores[seat]} pts", theme.BRASS
            )
            surface.blit(score, score.get_rect(midright=(plate.right - padding, plate.centery)))

    def _draw_ring(self, surface: pygame.Surface, rect: pygame.Rect, color: theme.Color) -> None:
        """A ring just outside a card, marking it as chosen or taken."""
        gap: int = self._layout.px(theme.RING_GAP)
        ring: pygame.Rect = rect.inflate(2 * gap, 2 * gap)
        pygame.draw.rect(
            surface,
            color,
            ring,
            self._layout.px(theme.RING_WIDTH),
            self._layout.px(theme.CARD_RADIUS + theme.RING_GAP),
        )

    def _draw_glow(self, surface: pygame.Surface, rect: pygame.Rect, color: theme.Color) -> None:
        """A soft coloured light behind a card the preview takes; blurred once per colour."""
        spread: int = self._layout.px(theme.GLOW_SPREAD)
        if color not in self._glows:
            size: tuple[int, int] = rect.inflate(4 * spread, 4 * spread).size
            glow: pygame.Surface = pygame.Surface(size, pygame.SRCALPHA)
            body: pygame.Rect = glow.get_rect().inflate(-2 * spread, -2 * spread)
            radius: int = self._layout.px(theme.CARD_RADIUS) + spread
            pygame.draw.rect(glow, (*color, theme.GLOW_ALPHA), body, border_radius=radius)
            self._glows[color] = pygame.transform.gaussian_blur(
                glow, self._layout.px(theme.GLOW_BLUR)
            )
        surface.blit(self._glows[color], self._glows[color].get_rect(center=rect.center))

    def _draw_veil(self) -> pygame.Surface:
        """A translucent card-shaped shade that dims a card left on the table."""
        veil: pygame.Surface = pygame.Surface(self._layout.card_size, pygame.SRCALPHA)
        pygame.draw.rect(
            veil,
            (*theme.SHADOW, theme.DIM_ALPHA),
            veil.get_rect(),
            border_radius=self._layout.px(theme.CARD_RADIUS),
        )
        return veil


def group_color(group: int) -> theme.Color:
    """Return the colour of a capture group, repeating the palette if there are more groups.

    Args:
        group: The group's position in ``Capture.groups``.

    Returns:
        One of ``theme.GROUP_COLOURS``.
    """
    return theme.GROUP_COLOURS[group % len(theme.GROUP_COLOURS)]
