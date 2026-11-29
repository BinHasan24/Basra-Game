"""Entry point: ``python -m basra`` opens the game window on its start screen.

The options fill in the start screen. ``--console`` plays in the terminal instead, the
developer tool from phase 1.
"""

from __future__ import annotations

import argparse
import logging
import random
from dataclasses import replace

import pygame

from basra.console import ConsoleApp
from basra.core.constants import WINNING_SCORE
from basra.core.game import BasraGame
from basra.gui.app import GuiApp
from basra.play.settings import Settings
from basra.play.setup import GameSetup

# Ctrl+C or the end of the input stops the game without a traceback.
STOP_EXCEPTIONS: tuple[type[BaseException], ...] = (KeyboardInterrupt, EOFError)


def parse_arguments() -> argparse.Namespace:
    """Read the command line.

    Returns:
        The parsed options.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description="Play Basra: two players on one computer."
    )
    parser.add_argument("--names", nargs=2, default=None, metavar="NAME", help="both names")
    parser.add_argument(
        "--points", type=int, default=WINNING_SCORE, help="points to win (default 101)"
    )
    parser.add_argument("--seed", type=int, default=None, help="seed for reproducible deals")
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


def setup_from(args: argparse.Namespace) -> GameSetup:
    """Fill in the start screen from the command line.

    Args:
        args: The parsed options.

    Returns:
        The choices the start screen opens with.
    """
    setup: GameSetup = GameSetup().with_winning_score(args.points)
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
    try:
        GuiApp(lambda chosen: chosen.make_match(rng), setup_from(args)).run()
    except KeyboardInterrupt:
        print("\nGame stopped.")
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
