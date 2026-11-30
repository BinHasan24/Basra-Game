"""Short card sounds: the deal, a card played, a capture, and a basra. They are optional.

Sound is off until a player turns it on in Options. The game must still work on a computer
without a sound device, so a sound that cannot be played is logged as a warning and
reported to the window, which turns the setting off again; it never stops the game.
Each file is loaded the first time it is needed, so a player who keeps sound off loads none.
"""

from __future__ import annotations

import logging
from enum import Enum
from importlib.resources import files
from importlib.resources.abc import Traversable

import pygame

from basra.core.game import TurnResult

logger: logging.Logger = logging.getLogger(__name__)


class Sound(Enum):
    """One sound effect. The value is its file name in ``assets/sounds``, without ``.wav``."""

    DEAL = "deal"
    PLAY = "play"
    """A card laid on the table that takes nothing."""
    TAKE = "take"
    BASRA = "basra"


def sound_for(result: TurnResult) -> Sound:
    """The sound of a played card: a basra, a capture, or a card laid down.

    Args:
        result: What the card did.

    Returns:
        The sound to play.
    """
    if result.capture.is_basra:
        return Sound.BASRA
    if result.capture.captures_anything:
        return Sound.TAKE
    return Sound.PLAY


def sound_file(sound: Sound) -> Traversable:
    """Where a sound's file is, inside the installed package.

    Args:
        sound: The sound effect.

    Returns:
        The bundled ``.wav`` file.
    """
    return files("basra.assets").joinpath("sounds", f"{sound.value}.wav")


class CardSounds:
    """Plays the sound effects, loading each file once."""

    def __init__(self) -> None:
        self._loaded: dict[Sound, pygame.mixer.Sound] = {}

    def play(self, sound: Sound) -> bool:
        """Start a sound and return at once; it plays while the game goes on.

        Args:
            sound: The sound effect.

        Returns:
            True if it plays; False if this computer cannot play it, which is logged.
        """
        try:
            self._load(sound).play()
        except (pygame.error, OSError) as error:
            logger.warning("Sound is off: %s", error)
            return False
        return True

    def _load(self, sound: Sound) -> pygame.mixer.Sound:
        """The loaded sound, starting the mixer and reading the file the first time."""
        if pygame.mixer.get_init() is None:
            pygame.mixer.init()
        if sound not in self._loaded:
            with sound_file(sound).open("rb") as stream:
                self._loaded[sound] = pygame.mixer.Sound(file=stream)
        return self._loaded[sound]
