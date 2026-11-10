"""Entry point: ``python -m basra`` starts a two-player game in the terminal."""

from __future__ import annotations

import argparse
import logging
import random

from basra.console import ConsoleApp
from basra.core.game import BasraGame

# Ctrl+C or the end of the input stops the game without a traceback.
STOP_EXCEPTIONS: tuple[type[BaseException], ...] = (KeyboardInterrupt, EOFError)


def main() -> None:
    """Parse the command line and start the game."""
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description="Play Basra in the terminal."
    )
    parser.add_argument("--names", nargs=2, default=["Player 1", "Player 2"], metavar="NAME")
    parser.add_argument("--seed", type=int, default=None, help="seed for a reproducible deal")
    parser.add_argument("--log", default="WARNING", help="logging level, e.g. INFO or DEBUG")
    args: argparse.Namespace = parser.parse_args()

    logging.basicConfig(level=args.log.upper(), format="%(levelname)s %(name)s: %(message)s")
    game: BasraGame = BasraGame(player_names=args.names, rng=random.Random(args.seed))
    try:
        ConsoleApp(game, read=input, write=print).run()
    except STOP_EXCEPTIONS:
        print("\nGame stopped.")


if __name__ == "__main__":
    main()
