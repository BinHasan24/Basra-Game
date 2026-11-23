"""Design tokens for the "Copper Tray" look: colours, sizes, type scale.

Every number used in drawing code comes from here, so the look can be checked and changed
in one place. Sizes are given for a design canvas of 1600 x 900 and are multiplied by the
layout's scale factor before drawing (see ``layout.py``).
"""

from __future__ import annotations

type Color = tuple[int, int, int]

# --- Design canvas ----------------------------------------------------------

DESIGN_WIDTH: int = 1600
DESIGN_HEIGHT: int = 900
"""Sizes below are in units of this canvas; the window may be any size."""

# --- Colours ----------------------------------------------------------------

SHADOW: Color = (20, 14, 11)
"""The dark room around the lamp's light."""
LAMP_LIGHT: Color = (92, 62, 40)
"""The warm pool of light on the table under the lamp."""
COPPER_LIGHT: Color = (196, 118, 68)
COPPER_DARK: Color = (112, 58, 32)
COPPER_LINE: Color = (150, 82, 44)
BRASS: Color = (226, 178, 98)
BONE: Color = (242, 233, 218)
"""Card faces."""
CARD_LINE: Color = (214, 200, 178)
INK: Color = (34, 26, 21)
TEA_RED: Color = (150, 40, 28)
"""Hearts and diamonds."""
CARD_BACK: Color = (96, 44, 30)
TEXT: Color = (240, 220, 190)
TEXT_QUIET: Color = (170, 140, 110)
PANEL: Color = (32, 22, 16)
PANEL_EDGE: Color = (120, 80, 50)

# --- Cards ------------------------------------------------------------------

CARD_WIDTH: int = 110
CARD_HEIGHT: int = 154
CARD_RADIUS: int = 10
CARD_GAP: int = 14
"""Space between two cards in a row."""
CARD_INSET: int = 7
"""Inset of the thin frame drawn inside a card's edge."""
PICTURE_LETTER_SIZE: int = 64
"""A jack, queen or king shows its letter large in the middle..."""
PICTURE_PIP: int = 24
"""...with a small suit symbol under it."""
CORNER_PADDING: int = 9
CENTRE_PIP: int = 52
"""Size of the big suit symbol in the middle of a card."""
CORNER_PIP: int = 16
SELECTED_LIFT: int = 24
"""How far a selected or previewed card rises."""
RING_WIDTH: int = 3
"""Width of the brass ring around a selected or previewed card."""
RING_GAP: int = 5
DIM_ALPHA: int = 90
"""How strongly cards that stay on the table are dimmed during a preview (0-255)."""
OPPONENT_CARD_SCALE: float = 0.62
LABEL_PADDING: int = 10
"""Padding inside the small dark labels drawn on the tray."""
"""Opponent's face-down cards are drawn smaller than one's own."""
TABLE_CARDS_PER_ROW: int = 6

# --- The tray ---------------------------------------------------------------

TRAY_CENTRE: tuple[int, int] = (800, 400)
TRAY_RADIUS: int = 380
TRAY_RIM: int = 9
TRAY_DOT_RING: int = 36
"""Distance of the engraved dot ring from the tray's edge."""
TRAY_DOTS: int = 72
TRAY_DIMPLES: int = 700
"""Hammer marks on the copper; drawn once, so the number costs nothing per frame."""
LIGHT_POOL_RADIUS: int = 820
TRAY_SHADOW_DROP: int = 18
"""How far below the tray its shadow falls."""
TRAY_SHADOW_BLUR: int = 14
TRAY_TEXTURE_SEED: int = 7
"""Seed for the hammer marks, so the tray looks the same every time."""
GRADIENT_STEPS: int = 96
"""Rings used to draw a smooth radial gradient."""

# --- Places on the canvas ---------------------------------------------------

MARGIN: int = 40
OPPONENT_TOP: int = 22
TABLE_TOP_ONE_ROW: int = 300
TABLE_TOP_TWO_ROWS: int = 220
TABLE_ROW_STEP: int = 166
PREVIEW_TOP: int = 592
PREVIEW_HEIGHT: int = 46
HAND_TOP: int = 680
HAND_GAP: int = 40
NAME_GAP: int = 6
"""Space between a card and its name underneath."""
HEADER_TOP: int = 18
TURN_TOP: int = 96
STATUS_TOP: int = 130
LAST_MOVE_TOP: int = 760
LAST_MOVE_WIDTH: int = 420
LINE_GAP: int = 4
PANEL_RADIUS: int = 10
PANEL_PADDING: int = 18
SCORE_WIDTH: int = 300
SCORE_HEIGHT: int = 48
SCORE_GAP: int = 12

# --- Type scale (design units) ----------------------------------------------

TITLE_SIZE: int = 50
HEADING_SIZE: int = 26
BODY_SIZE: int = 22
SMALL_SIZE: int = 18
CARD_RANK_SIZE: int = 30
CARD_NAME_SIZE: int = 16

# --- Drawing quality --------------------------------------------------------

SUPERSAMPLE: int = 2
"""Cards and the tray are drawn at this multiple and shrunk, which smooths their edges."""
