"""Where things go on the screen, for any window size.

The design is drawn for a 1600 x 900 canvas. ``Layout`` scales that canvas by one factor so
it fits the window, and centres it, so the look is the same at every size and text is
always drawn at the real pixel size (never stretched afterwards, which would blur it).

Everything here is arithmetic on rectangles: nothing is drawn, and no window is needed,
so the geometry is tested on its own.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass

import pygame

from basra.gui import theme

type Point = tuple[int, int]
type Box = tuple[float, float, float, float]
"""A rectangle on the design canvas: left, top, width, height."""


@dataclass(frozen=True, slots=True)
class Layout:
    """The geometry of the playing screen for one window size.

    Attributes:
        width: Window width in pixels.
        height: Window height in pixels.
    """

    width: int
    height: int

    @property
    def scale(self) -> float:
        """How many pixels one design unit takes, so the canvas fits the window."""
        return min(self.width / theme.DESIGN_WIDTH, self.height / theme.DESIGN_HEIGHT)

    def px(self, length: float) -> int:
        """Convert a length in design units to whole pixels.

        Args:
            length: A length on the design canvas.

        Returns:
            The length in pixels, at least 1 for any positive length.
        """
        return max(1, round(length * self.scale)) if length > 0 else 0

    def point(self, x: float, y: float) -> Point:
        """Convert a point on the design canvas to a window position.

        Args:
            x: Distance from the canvas's left edge, in design units.
            y: Distance from the canvas's top edge, in design units.

        Returns:
            The window position in pixels, with the canvas centred in the window.
        """
        left: float = (self.width - theme.DESIGN_WIDTH * self.scale) / 2
        top: float = (self.height - theme.DESIGN_HEIGHT * self.scale) / 2
        return round(left + x * self.scale), round(top + y * self.scale)

    def rect(self, box: Box) -> pygame.Rect:
        """Convert a rectangle on the design canvas to a window rectangle.

        Args:
            box: Left, top, width and height in design units.

        Returns:
            The rectangle in window pixels.
        """
        left, top, box_width, box_height = box
        return pygame.Rect(self.point(left, top), (self.px(box_width), self.px(box_height)))

    @property
    def card_size(self) -> tuple[int, int]:
        """The size of a face-up card in pixels."""
        return self.px(theme.CARD_WIDTH), self.px(theme.CARD_HEIGHT)

    def centred_row(self, count: int, top: float, gap: float = theme.CARD_GAP) -> list[pygame.Rect]:
        """Place ``count`` cards side by side, centred on the canvas.

        Args:
            count: How many cards are in the row.
            top: The top of the row, in design units.
            gap: The space between two cards, in design units.

        Returns:
            One rectangle per card, left to right. Empty if ``count`` is 0.
        """
        row_width: float = count * theme.CARD_WIDTH + max(count - 1, 0) * gap
        left: float = (theme.DESIGN_WIDTH - row_width) / 2
        return [
            self.rect(
                (left + index * (theme.CARD_WIDTH + gap), top, theme.CARD_WIDTH, theme.CARD_HEIGHT)
            )
            for index in range(count)
        ]

    def table_rects(self, count: int, raised: Collection[int] = ()) -> list[pygame.Rect]:
        """Place the table cards in rows of six, oldest first, centred on the tray.

        Args:
            count: How many cards are on the table.
            raised: Positions of cards lifted by a preview.

        Returns:
            One rectangle per card, in table order.
        """
        row_count: int = -(-count // theme.TABLE_CARDS_PER_ROW)  # rounded up
        first_top: int = theme.TABLE_TOP_ONE_ROW if row_count <= 1 else theme.TABLE_TOP_TWO_ROWS
        rects: list[pygame.Rect] = []
        for row, start in enumerate(range(0, count, theme.TABLE_CARDS_PER_ROW)):
            in_row: int = min(theme.TABLE_CARDS_PER_ROW, count - start)
            rects.extend(self.centred_row(in_row, first_top + row * theme.TABLE_ROW_STEP))
        return _lift(rects, raised, self.px(theme.SELECTED_LIFT))

    def hand_rects(self, count: int, selected: int | None = None) -> list[pygame.Rect]:
        """Place the current player's hand along the bottom of the canvas.

        Args:
            count: How many cards the player holds.
            selected: The position of the selected card, which is lifted, or ``None``.

        Returns:
            One rectangle per card, in hand order.
        """
        rects: list[pygame.Rect] = self.centred_row(count, theme.HAND_TOP, theme.HAND_GAP)
        raised: tuple[int, ...] = () if selected is None else (selected,)
        return _lift(rects, raised, self.px(theme.SELECTED_LIFT))

    def hand_hit_rects(self, count: int) -> list[pygame.Rect]:
        """Return where the mouse counts as pointing at each hand card.

        Each area covers the card both resting and lifted, so a card that rises under the
        pointer stays pointed at instead of dropping back and flickering.

        Args:
            count: How many cards the player holds.

        Returns:
            One rectangle per card, in hand order.
        """
        lift: int = self.px(theme.SELECTED_LIFT)
        return [rect.union(rect.move(0, -lift)) for rect in self.hand_rects(count)]

    def opponent_rects(self, count: int) -> list[pygame.Rect]:
        """Place the opponent's face-down cards, smaller, at the top of the tray.

        Args:
            count: How many cards the opponent holds.

        Returns:
            One rectangle per card.
        """
        card_width: float = theme.CARD_WIDTH * theme.OPPONENT_CARD_SCALE
        card_height: float = theme.CARD_HEIGHT * theme.OPPONENT_CARD_SCALE
        step: float = card_width + theme.CARD_GAP / 2
        left: float = (theme.DESIGN_WIDTH - (count * step - theme.CARD_GAP / 2)) / 2
        return [
            self.rect((left + index * step, theme.OPPONENT_TOP, card_width, card_height))
            for index in range(count)
        ]

    def preview_rect(self, text_width: int) -> pygame.Rect:
        """Return the pill that holds the preview line, centred under the table.

        Args:
            text_width: The width of the preview text in pixels.

        Returns:
            The pill's rectangle, wide enough for the text plus padding.
        """
        pill: pygame.Rect = self.rect((0, theme.PREVIEW_TOP, 0, theme.PREVIEW_HEIGHT))
        pill.width = text_width + 2 * pill.height
        pill.centerx = self.point(theme.DESIGN_WIDTH / 2, 0)[0]
        return pill

    def score_rects(self) -> list[pygame.Rect]:
        """Return the two score plates at the bottom right, one per seat.

        Returns:
            Two rectangles, seat 0 above seat 1.
        """
        left: float = theme.DESIGN_WIDTH - theme.MARGIN - theme.SCORE_WIDTH
        bottom: float = theme.DESIGN_HEIGHT - theme.MARGIN
        tops: tuple[float, float] = (
            bottom - 2 * theme.SCORE_HEIGHT - theme.SCORE_GAP,
            bottom - theme.SCORE_HEIGHT,
        )
        return [self.rect((left, top, theme.SCORE_WIDTH, theme.SCORE_HEIGHT)) for top in tops]


def _lift(rects: list[pygame.Rect], raised: Collection[int], lift: int) -> list[pygame.Rect]:
    """Move the cards at the ``raised`` positions up by ``lift`` pixels."""
    for position in raised:
        if 0 <= position < len(rects):
            rects[position].move_ip(0, -lift)
    return rects


def card_index_at(rects: Sequence[pygame.Rect], point: Point) -> int | None:
    """Find which card a click landed on.

    Args:
        rects: The cards' rectangles, in drawing order.
        point: Where the mouse was clicked.

    Returns:
        The index of the card, or ``None``. If cards overlap, the one drawn last wins.
    """
    for index in reversed(range(len(rects))):
        if rects[index].collidepoint(point):
            return index
    return None
