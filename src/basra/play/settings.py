"""The players' choices for how the game looks and helps them, without any drawing.

The command line fills them in today; the start screen will in step 3. Keeping them in one
frozen value means the window reads them in one place and a change makes a new value.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum


class TrayFinish(Enum):
    """The look of the tray the cards lie on. The value is the name shown to the players."""

    COPPER = "Copper"
    SILVER = "Silver"
    ENGRAVED = "Engraved"
    """Copper with a ring of engraved stars."""

    def following(self) -> TrayFinish:
        """The finish after this one, back to the first after the last.

        Returns:
            The next finish in the order above.
        """
        finishes: list[TrayFinish] = list(TrayFinish)
        return finishes[(finishes.index(self) + 1) % len(finishes)]


@dataclass(frozen=True, slots=True)
class Settings:
    """How the game is shown.

    Attributes:
        capture_hints: Pointing at a card shows what it would take and colours those cards.
            Off, only the card's name is shown, which makes the game harder.
        card_names: Every hand card shows its English name, not only the one pointed at.
        full_screen: The game fills the screen; F11 switches.
        tray: The look of the tray, chosen in Options.
        sound: Card sounds play; off until turned on in Options.
    """

    capture_hints: bool = True
    card_names: bool = False
    full_screen: bool = True
    tray: TrayFinish = TrayFinish.COPPER
    sound: bool = False

    def switched(self, name: str) -> Settings:
        """Return a copy with one on/off setting turned over.

        Args:
            name: ``"capture_hints"``, ``"card_names"``, ``"full_screen"`` or ``"sound"``.

        Returns:
            The new settings.

        Raises:
            ValueError: If ``name`` is not an on/off setting.
        """
        match name:
            case "capture_hints":
                return replace(self, capture_hints=not self.capture_hints)
            case "card_names":
                return replace(self, card_names=not self.card_names)
            case "full_screen":
                return replace(self, full_screen=not self.full_screen)
            case "sound":
                return replace(self, sound=not self.sound)
        raise ValueError(f"{name!r} is not an on/off setting")
