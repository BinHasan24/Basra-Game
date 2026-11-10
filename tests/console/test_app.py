"""Tests for the terminal interface."""

from __future__ import annotations

import random

from basra.console.app import ConsoleApp
from basra.core.game import BasraGame, Phase


def test_console_plays_a_whole_game() -> None:
    output: list[str] = []
    game: BasraGame = BasraGame(rng=random.Random(7))
    ConsoleApp(game, read=lambda _prompt: "1", write=output.append).run()
    assert game.phase is Phase.GAME_OVER
    assert output[-1].endswith(".") and "wins the game" in output[-1]
