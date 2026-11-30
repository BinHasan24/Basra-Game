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
LAMP_LIGHT: Color = (78, 53, 34)
"""The warm pool of light on the table under the lamp."""
COPPER_LIGHT: Color = (167, 100, 58)
"""The copper and the lamp were made 15 % darker on 24 Nov 2026, so the ivory cards stand
out: card against tray went from 3.45:1 to 4.36:1 (docs/DECISIONS.md, decision 16)."""
COPPER_DARK: Color = (95, 49, 27)
COPPER_LINE: Color = (128, 70, 37)
SILVER_LIGHT: Color = (161, 169, 172)
SILVER_DARK: Color = (63, 72, 77)
"""The silver tray's gradient, in place of the copper's (Options, "Tray")."""
BRASS: Color = (226, 178, 98)
TEXT: Color = (240, 220, 190)
TEXT_QUIET: Color = (170, 140, 110)
PANEL: Color = (32, 22, 16)
PANEL_EDGE: Color = (120, 80, 50)
FIELD: Color = (46, 33, 25)
"""Text boxes, chips and switches that are not chosen."""

# --- Cards ------------------------------------------------------------------

CARD_WIDTH: int = 110
CARD_HEIGHT: int = 154
CARD_RADIUS: int = 10
"""Corner radius of the cards; tools/render_cards.py cuts the card pictures to it."""
CARD_GAP: int = 14
"""Space between two cards in a row."""
SELECTED_LIFT: int = 24
"""How far a selected or previewed card rises."""
RING_WIDTH: int = 3
"""Width of the brass ring around a selected or previewed card."""
RING_GAP: int = 5
DIM_ALPHA: int = 90
"""How strongly cards that stay on the table are dimmed during a preview (0-255)."""
GROUP_COLOURS: tuple[Color, ...] = (
    (226, 178, 98),
    (96, 190, 176),
    (214, 120, 132),
    (150, 140, 220),
)
"""Brass, teal, rose, lavender: one per group of a capture, so "3 + 5" and "8" differ."""
GLOW_ALPHA: int = 150
"""Opacity of the coloured glow behind a card the preview takes (0-255)."""
GLOW_SPREAD: int = 22
"""How far the glow reaches beyond the card's edge."""
GLOW_BLUR: int = 10
OPPONENT_CARD_SCALE: float = 0.62
"""Opponent's face-down cards are drawn smaller than one's own."""
LABEL_PADDING: int = 10
"""Padding inside the small dark labels drawn on the tray."""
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
ENGRAVED_STARS: int = 32
"""Stars engraved around the edge of the "Engraved" tray."""
ENGRAVED_RING: float = 0.92
"""Where the stars sit, as a share of the tray's radius."""
STAR_TIPS: int = 8
STAR_OUTER: int = 7
STAR_INNER: int = 4
"""Each star's tips and the corners between them lie at these distances from its centre."""

# --- Places on the canvas ---------------------------------------------------

MARGIN: int = 40
OPPONENT_TOP: int = 22
TABLE_TOP_ONE_ROW: int = 300
TABLE_TOP_TWO_ROWS: int = 220
TABLE_ROW_STEP: int = 166
PREVIEW_TOP: int = 592
BANNER_CENTRE: int = 615
"""Middle of the plate that asks the next player to turn their cards over."""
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
HINT_TOP: int = 172
"""How to play, under the status line, during a turn."""
HINT_WIDTH: int = 300

# --- Screens between turns: the cover, the hand scores, the winner ----------

SCREEN_PANEL: tuple[int, int, int, int] = (320, 170, 960, 470)
"""The panel in the middle of these screens: left, top, width, height."""
SCREEN_PADDING: int = 44
SCREEN_LINE_GAP: int = 12
SCREEN_SECTION_GAP: int = 28
SCREEN_NAME_COLUMN: int = 190
"""Width of the names column in the hand-score table."""
SCREEN_NUMBER_COLUMN: int = 110
"""Width of each number column in the hand-score table."""
SHADE_ALPHA: int = 165
"""How strongly the tray is darkened behind these screens (0-255)."""

# --- The start screen --------------------------------------------------------

MENU_SHADE_ALPHA: int = 185
"""How strongly the tray is darkened behind the start screen (0-255)."""
MENU_TITLE_TOP: int = 32
MENU_SEAT_BOXES: tuple[tuple[int, int, int, int], tuple[int, int, int, int]] = (
    (150, 140, 630, 330),
    (820, 140, 630, 330),
)
"""The two seats' panels: left, top, width, height."""
MENU_GAME_BOX: tuple[int, int, int, int] = (150, 500, 1300, 250)
"""The panel with the points to win and the settings."""
MENU_START: tuple[int, int, int, int] = (1110, 790, 340, 70)
MENU_PADDING: int = 28
MENU_LABEL_TOP: int = 22
"""Distances below are from the top of their panel."""
MENU_NAME_TOP: int = 56
MENU_FIELD_HEIGHT: int = 52
MENU_FIELD_RADIUS: int = 8
MENU_KIND_TOP: int = 130
MENU_LEVEL_TOP: int = 194
MENU_NOTE_TOP: int = 254
MENU_CHIP_HEIGHT: int = 46
MENU_CHIP_PADDING: int = 26
MENU_CHIP_GAP: int = 10
MENU_CHIPS_TOP: int = 68
MENU_POINTS_NOTE_TOP: int = 130
MENU_TOGGLES_LEFT: int = 700
MENU_TOGGLES_TOP: int = 28
MENU_TOGGLE_STEP: int = 70
MENU_TOGGLE_WIDTH: int = 64
MENU_TOGGLE_HEIGHT: int = 34

# --- Cards moving on the table (gui/effects.py) ------------------------------

DECK_POINT: tuple[int, int] = (1310, 390)
"""Where dealt cards come from: the deck, right of the tray."""
DEAL_LEFT: int = 590
DEAL_STEP: int = 130
DEAL_TOP: int = 115
DEAL_BOTTOM: int = 730
"""Where dealt cards go: pairs of places from ``DEAL_LEFT``, ``DEAL_STEP`` apart, each
pair one up to the opponent's side and one down to the hand."""
DEAL_CARD_SCALE: float = 0.5
"""Dealt cards fly at half size, face down."""
PILE_TOP: tuple[int, int] = (1330, 125)
PILE_BOTTOM: tuple[int, int] = (1330, 700)
"""Where a capture goes: the pile of the player at the top or at the bottom."""
RIPPLE_START: int = 90
RIPPLE_GROWTH: int = 200
RIPPLE_WIDTH: int = 3
"""The brass ring that spreads from the tray's centre after a basra."""

# --- Panels over the game and their buttons ----------------------------------

CONTROL_PANEL: tuple[int, int, int, int] = (120, 100, 1360, 660)
"""The panel that covers the game while it is paused: left, top, width, height."""
CONTROL_PANEL_RADIUS: int = 16
CONTROL_EDGE: int = 2
"""Width of the edge around the panel and its buttons."""
CONTROL_TEXT_LEFT: int = 170
CONTROL_TITLE_TOP: int = 144
CONTROL_LINES_TOP: int = 240
CONTROL_LINE_STEP: int = 51
CONTROL_TEXT_WIDTH: int = 1240
"""A longer line is shrunk to this width rather than cut."""
CONTROL_BUTTON_RADIUS: int = 8
PAUSE_BUTTON: tuple[int, int, int, int] = (36, 425, 142, 48)
"""The Pause button on the left of the table during a match."""
MENU_BUTTONS_LEFT: int = 150
MENU_BUTTONS_TOP: int = 805
MENU_BUTTON_STEP: int = 205
MENU_BUTTON_SIZE: tuple[int, int] = (190, 50)
"""The buttons along the bottom of the start screen, left to right."""
PAUSED_BUTTONS_LEFT: int = 610
PAUSED_BUTTONS_TOP: int = 245
PAUSED_BUTTON_STEP: int = 70
PAUSED_BUTTON_SIZE: tuple[int, int] = (380, 53)
"""The pause panel's buttons, one under another."""
PANEL_BUTTONS_CENTRE: int = 800
PANEL_BUTTONS_TOP: int = 640
PANEL_BUTTON_STEP: int = 230
PANEL_BUTTON_SIZE: tuple[int, int] = (210, 55)
"""The other panels' buttons, in a row centred under the text."""

# --- Type scale (design units) ----------------------------------------------

TITLE_SIZE: int = 50
SCREEN_TITLE_SIZE: int = 44
"""Headings of the screens between turns, in the bold face."""
HEADING_SIZE: int = 26
BODY_SIZE: int = 22
SMALL_SIZE: int = 18
CARD_NAME_SIZE: int = 16
