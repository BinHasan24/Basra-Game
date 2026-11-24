"""Drawing the screens between turns: the cover, the hand's scores and the winner.

They share one look: the tray in the background, darkened, and a panel in the middle. The
cover shows no card at all, so the next player can take the computer without seeing the
other hand. Every sentence comes from ``play.messages``; this module only places it.
"""

from __future__ import annotations

from collections.abc import Sequence

import pygame

from basra.core.game import TurnResult
from basra.core.scoring import HandResult
from basra.gui import theme
from basra.gui.assets import Fonts
from basra.gui.layout import Layout
from basra.gui.text import TextCache, wrap
from basra.gui.tray import TrayBackground
from basra.play.match import Match
from basra.play.messages import (
    SCORE_HEADINGS,
    carried_bonus_line,
    handover_line,
    leftover_line,
    score_cells,
    turn_title,
    winner_line,
)

COVER_HINT: str = "Press Space or click when you are ready."
NEXT_HAND_HINT: str = "Press Space or click to deal the next hand."
WINNER_HINT: str = "Press Space or click to see the winner."
NEW_GAME_HINT: str = "Press Space or click for a new game, or close the window to stop."
TOTAL_HEADING: str = "Game total"


def scores_line(names: Sequence[str], scores: Sequence[int]) -> str:
    """Both players' game totals in one line, e.g. ``"Hussein 23, Sara 41"``."""
    return ", ".join(f"{name} {score}" for name, score in zip(names, scores, strict=True))


class ScreenPainter:
    """Draws the screens between turns for one window size.

    Args:
        layout: The window geometry.
        tray: The background, shared with the playing screen.
        fonts: The fonts of this layout.
    """

    def __init__(self, layout: Layout, tray: TrayBackground, fonts: Fonts) -> None:
        self._layout: Layout = layout
        self._tray: TrayBackground = tray
        self._fonts: Fonts = fonts
        self._text: TextCache = TextCache()
        self._shade: pygame.Surface = pygame.Surface((layout.width, layout.height))
        self._shade.fill(theme.SHADOW)
        self._shade.set_alpha(theme.SHADE_ALPHA)
        self._box: pygame.Rect = layout.rect(theme.SCREEN_PANEL)
        self._padding: int = layout.px(theme.SCREEN_PADDING)
        self._left: int = self._box.left + self._padding
        self._top: int = self._box.top
        """Where the next line goes; each piece below moves it down."""

    def draw_cover(self, surface: pygame.Surface, match: Match) -> None:
        """The cover: whose turn it is, and nothing of any hand.

        Args:
            surface: The window surface.
            match: The match; only names, scores and the last move are read.
        """
        self._panel(surface)
        name: str = match.current_name
        self._title(surface, turn_title(name))
        self._paragraph(surface, handover_line(name), theme.TEXT)
        if match.last_move is not None:
            self._paragraph(surface, f"Last move: {match.last_move}", theme.TEXT_QUIET)
        self._paragraph(surface, scores_line(match.names, match.scores), theme.BRASS)
        self._hint(surface, COVER_HINT)

    def draw_hand_over(self, surface: pygame.Surface, match: Match) -> None:
        """The scores of the hand that just ended, and the game totals.

        Args:
            surface: The window surface.
            match: The match, in its ``HAND_OVER`` stage.
        """
        self._panel(surface)
        self._title(surface, f"End of hand {match.hand_number}")
        result: HandResult | None = match.last_hand
        if result is not None:
            self._score_table(surface, match, result)
            if result.carried_bonus:
                self._paragraph(surface, carried_bonus_line(result.carried_bonus), theme.TEXT_QUIET)
        turn: TurnResult | None = match.last_turn
        if turn is not None and turn.leftover_seat is not None:
            line: str = leftover_line(match.names[turn.leftover_seat], len(turn.leftover))
            self._paragraph(surface, line, theme.TEXT_QUIET)
        self._hint(surface, WINNER_HINT if match.winner_name else NEXT_HAND_HINT)

    def draw_game_over(self, surface: pygame.Surface, match: Match) -> None:
        """The winner and the final scores.

        Args:
            surface: The window surface.
            match: The match, in its ``GAME_OVER`` stage.
        """
        self._panel(surface)
        self._title(surface, winner_line(match.winner_name or ""))
        line: str = f"Final scores: {scores_line(match.names, match.scores)}"
        self._paragraph(surface, line, theme.BRASS)
        self._hint(surface, NEW_GAME_HINT)

    # --- Pieces: each one writes below the last and moves ``_top`` down ------

    def _panel(self, surface: pygame.Surface) -> None:
        """Draw the darkened tray and the empty panel, and start at the top of its content."""
        surface.blit(self._tray.surface(), (0, 0))
        surface.blit(self._shade, (0, 0))
        radius: int = self._layout.px(theme.PANEL_RADIUS)
        pygame.draw.rect(surface, theme.PANEL, self._box, border_radius=radius)
        pygame.draw.rect(surface, theme.BRASS, self._box, self._layout.px(2), radius)
        self._top = self._box.top + self._padding

    def _title(self, surface: pygame.Surface, text: str) -> None:
        """Write a heading."""
        words: pygame.Surface = self._text.render(self._fonts.title, text, theme.BRASS)
        surface.blit(words, (self._left, self._top))
        self._top += words.get_height() + self._layout.px(theme.SCREEN_SECTION_GAP)

    def _paragraph(self, surface: pygame.Surface, text: str, color: theme.Color) -> None:
        """Write text wrapped to the panel's width."""
        width: int = self._box.width - 2 * self._padding
        for line in wrap(text, self._fonts.body, width):
            words: pygame.Surface = self._text.render(self._fonts.body, line, color)
            surface.blit(words, (self._left, self._top))
            self._top += words.get_height()
        self._top += self._layout.px(theme.SCREEN_LINE_GAP)

    def _score_table(self, surface: pygame.Surface, match: Match, result: HandResult) -> None:
        """Write the hand's score table: a heading row, then one row per player."""
        headings: tuple[str, ...] = ("", *SCORE_HEADINGS, TOTAL_HEADING)
        self._row(surface, headings, (self._fonts.small, theme.TEXT_QUIET))
        for name, score, total in zip(match.names, result.scores, match.scores, strict=True):
            cells: tuple[str, ...] = (name, *score_cells(score), str(total))
            self._row(surface, cells, (self._fonts.body, theme.TEXT))
        self._top += self._layout.px(theme.SCREEN_SECTION_GAP)

    def _row(
        self,
        surface: pygame.Surface,
        cells: Sequence[str],
        style: tuple[pygame.font.Font, theme.Color],
    ) -> None:
        """Write one table row: the name on the left, each number centred in its column."""
        font, color = style
        name_width: int = self._layout.px(theme.SCREEN_NAME_COLUMN)
        column: int = self._layout.px(theme.SCREEN_NUMBER_COLUMN)
        height: int = 0
        for index, text in enumerate(cells):
            words: pygame.Surface = self._text.render(font, text, color)
            if index == 0:
                surface.blit(words, (self._left, self._top))
            else:
                centre: int = self._left + name_width + (index - 1) * column + column // 2
                surface.blit(words, words.get_rect(midtop=(centre, self._top)))
            height = max(height, words.get_height())
        self._top += height + self._layout.px(theme.SCREEN_LINE_GAP)

    def _hint(self, surface: pygame.Surface, text: str) -> None:
        """Say how to go on, at the bottom of the panel."""
        words: pygame.Surface = self._text.render(self._fonts.small, text, theme.TEXT_QUIET)
        bottom: int = self._box.bottom - self._padding
        surface.blit(words, words.get_rect(bottomleft=(self._left, bottom)))
