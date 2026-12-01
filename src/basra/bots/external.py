"""Load a computer opponent that someone else wrote, from a Python file.

The course asks that the game can play against bots written by other people. Such a bot is a
Python file with one concrete subclass of ``BasraBot``, the interface the built-in levels
use, so ``Match`` checks its cards and survives its errors like any other bot. The loader
works like ``load_bot_from_file`` in the course's ``durak_bot/runner.py``, with stricter
checks, so a wrong file gives a clear message before the game starts instead of an error
in the middle of a match.

Importing a file runs its code. The game therefore loads a file only when the player names
it with ``--bot-file``, never by itself.
"""

from __future__ import annotations

import importlib.util
import inspect
import sys
from pathlib import Path
from types import ModuleType

from basra.bots.base import BasraBot

MODULE_NAME: str = "basra_external_bot"
"""The name the bot file is imported under."""


class ExternalBotError(Exception):
    """The file cannot be used as a bot; the message says why, for the player to read."""


def load_bot_from_file(path: Path) -> type[BasraBot]:
    """Import a Python file and return the one bot class it defines.

    A class is returned rather than a bot, because every match needs a fresh bot: bots
    remember the cards they have seen.

    Args:
        path: The ``.py`` file to load.

    Returns:
        The file's concrete ``BasraBot`` subclass, checked to be creatable without arguments.

    Raises:
        ExternalBotError: If the path is not a Python file, importing it fails, it does not
            define exactly one concrete ``BasraBot`` subclass, or that class needs arguments.
    """
    if path.suffix != ".py" or not path.is_file():
        raise ExternalBotError(f"{path} is not a Python file")
    bot_classes: list[type[BasraBot]] = _bot_classes_in(_import(path))
    if len(bot_classes) != 1:
        raise ExternalBotError(
            f"{path.name} must define one concrete BasraBot subclass; it defines {len(bot_classes)}"
        )
    bot_class: type[BasraBot] = bot_classes[0]
    try:
        inspect.signature(bot_class).bind()  # can it be called with no arguments?
    except TypeError:
        raise ExternalBotError(
            f"{bot_class.__name__} must be creatable without arguments"
        ) from None
    return bot_class


def _import(path: Path) -> ModuleType:
    """Run the file as a module, registered in ``sys.modules`` while it runs.

    The registration is needed because some code looks its own module up there while it is
    imported; ``@dataclass`` does, for example.
    """
    spec = importlib.util.spec_from_file_location(MODULE_NAME, path)
    if spec is None or spec.loader is None:
        raise ExternalBotError(f"{path.name} cannot be imported")
    module: ModuleType = importlib.util.module_from_spec(spec)
    sys.modules[MODULE_NAME] = module
    try:
        spec.loader.exec_module(module)
    except Exception as error:  # the file's own code may raise anything
        del sys.modules[MODULE_NAME]
        raise ExternalBotError(f"{path.name} failed while importing: {error!r}") from error
    return module


def _bot_classes_in(module: ModuleType) -> list[type[BasraBot]]:
    """The concrete ``BasraBot`` subclasses defined in the module itself, not imported."""
    return [
        member
        for _, member in inspect.getmembers(module, inspect.isclass)
        if member.__module__ == module.__name__
        and issubclass(member, BasraBot)
        and not inspect.isabstract(member)
    ]
