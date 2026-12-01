"""Entry point: ``python -m basra`` opens the game window on its start screen.

The options fill in the start screen. ``--console`` plays in the terminal instead, the
developer tool from phase 1. ``--bot-file`` loads someone else's bot as an opponent.
"""

from __future__ import annotations

import argparse
import logging
import os
import random
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import pygame

from basra.bots.ai_client import AiConfig, AiSetupError, ai_config_from
from basra.bots.base import BasraBot
from basra.bots.external import ExternalBotError, load_bot_from_file
from basra.console import ConsoleApp
from basra.core.constants import WINNING_SCORE
from basra.core.game import BasraGame
from basra.gui.app import GuiApp
from basra.play.history import MatchHistory, default_history_path
from basra.play.settings import Settings
from basra.play.setup import GameSetup

logger: logging.Logger = logging.getLogger(__name__)

# Ctrl+C or the end of the input stops the game without a traceback.
STOP_EXCEPTIONS: tuple[type[BaseException], ...] = (KeyboardInterrupt, EOFError)


def parse_arguments() -> argparse.Namespace:
    """Read the command line.

    Returns:
        The parsed options.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description="Play Basra on one computer, against a person, the computer or an AI."
    )
    parser.add_argument("--names", nargs=2, default=None, metavar="NAME", help="both names")
    parser.add_argument(
        "--points", type=int, default=WINNING_SCORE, help="points to win (default 101)"
    )
    parser.add_argument("--seed", type=int, default=None, help="seed for reproducible deals")
    parser.add_argument(
        "--bot-file",
        type=Path,
        default=None,
        help="a trusted .py file with a BasraBot subclass, offered as External on the start screen",
    )
    parser.add_argument("--console", action="store_true", help="play in the terminal instead")
    parser.add_argument(
        "--card-names",
        action="store_true",
        help="write the English names under all your cards (the N key turns this on and off)",
    )
    parser.add_argument(
        "--no-hints",
        action="store_true",
        help="pointing at a card shows only its name, not what it would take (harder)",
    )
    parser.add_argument("--windowed", action="store_true", help="start in a window (F11 switches)")
    parser.add_argument("--log", default="WARNING", help="logging level, e.g. INFO or DEBUG")
    return parser.parse_args()


def read_ai_settings(env: Mapping[str, str]) -> AiConfig | None:
    """Read the AI player's settings, and say in the log what is wrong with them.

    Args:
        env: The environment variables.

    Returns:
        The settings, or ``None`` if they are missing or incomplete.
    """
    try:
        return ai_config_from(env)
    except AiSetupError as error:
        logger.warning("The AI player is not set up: %s", error)
        return None


def read_bot_file(path: Path | None) -> type[BasraBot] | None:
    """Load the bot file named on the command line, or stop with a message saying why not.

    Args:
        path: The file given with ``--bot-file``, or ``None``.

    Returns:
        The bot class, or ``None`` if no file was given.

    Raises:
        SystemExit: If the file cannot be used as a bot; the game does not start.
    """
    if path is None:
        return None
    try:
        return load_bot_from_file(path)
    except ExternalBotError as error:
        raise SystemExit(f"Could not load the bot: {error}") from None


def setup_from(args: argparse.Namespace, env: Mapping[str, str]) -> GameSetup:
    """Fill in the start screen from the command line and the environment.

    Args:
        args: The parsed options.
        env: The environment variables, where the AI settings are.

    Returns:
        The choices the start screen opens with.
    """
    setup: GameSetup = replace(
        GameSetup(), ai=read_ai_settings(env), external=read_bot_file(args.bot_file)
    ).with_winning_score(args.points)
    if args.names:
        for seat, name in enumerate(args.names):
            setup = setup.with_seat(seat, replace(setup.seats[seat], name=name))
    settings: Settings = Settings(
        capture_hints=not args.no_hints,
        card_names=args.card_names,
        full_screen=not args.windowed,
    )
    return replace(setup, settings=settings)


def main() -> None:
    """Parse the command line and start the game."""
    args: argparse.Namespace = parse_arguments()
    logging.basicConfig(level=args.log.upper(), format="%(levelname)s %(name)s: %(message)s")
    # One generator for the whole session: with --seed, every game after the first is
    # reproducible too, and still different from the one before.
    rng: random.Random = random.Random(args.seed)
    if args.console:
        names: list[str] = args.names or ["Player 1", "Player 2"]
        game: BasraGame = BasraGame(names, rng=rng, winning_score=args.points)
        try:
            ConsoleApp(game, read=input, write=print).run()
        except STOP_EXCEPTIONS:
            print("\nGame stopped.")
        return
    history: MatchHistory = MatchHistory(default_history_path(os.environ, Path.home()))
    try:
        GuiApp(
            lambda chosen: chosen.make_match(rng),
            setup_from(args, os.environ),
            history=history,
        ).run()
    except KeyboardInterrupt:
        print("\nGame stopped.")
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
