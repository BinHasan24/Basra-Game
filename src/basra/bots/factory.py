"""The one place that turns a difficulty level into a bot (Factory pattern)."""

from __future__ import annotations

import random
from enum import Enum

from basra.bots.base import BasraBot
from basra.bots.easy import EasyBot
from basra.bots.hard import HardBot
from basra.bots.medium import MediumBot


class Level(Enum):
    """How strong the computer plays. The value is the word shown to the players."""

    EASY = "Easy"
    MEDIUM = "Medium"
    HARD = "Hard"


LEVEL_NOTES: dict[Level, str] = {
    Level.EASY: "Easy: plays at random, but never leaves you an easy basra.",
    Level.MEDIUM: "Medium: takes the most points it can see, and avoids leaving a basra.",
    Level.HARD: "Hard: remembers every card played and thinks about your best reply.",
}
"""One line per level, for the start screen."""


def make_bot(level: Level, rng: random.Random) -> BasraBot:
    """Make a new bot of a level.

    Args:
        level: How strong it plays.
        rng: Random generator for the bots that need one, so games can be repeated.

    Returns:
        A fresh bot with no memory.
    """
    if level is Level.EASY:
        return EasyBot(rng)
    if level is Level.MEDIUM:
        return MediumBot()
    return HardBot()
