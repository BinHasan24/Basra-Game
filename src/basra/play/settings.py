"""The players' choices for how the game looks and helps them, without any drawing.

The command line fills them in today; the start screen will in step 3. Keeping them in one
frozen value means the window reads them in one place and a change makes a new value.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    """How the game is shown.

    Attributes:
        capture_hints: Pointing at a card shows what it would take and colours those cards.
            Off, only the card's name is shown, which makes the game harder.
        card_names: Every hand card shows its English name, not only the one pointed at.
        full_screen: The game fills the screen; F11 switches.
    """

    capture_hints: bool = True
    card_names: bool = False
    full_screen: bool = True
