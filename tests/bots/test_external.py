"""Tests for loading a bot that someone else wrote, from a Python file."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from basra.bots.external import MODULE_NAME, ExternalBotError, load_bot_from_file
from basra.core.view import PlayerView
from helpers import new_match

EXAMPLE: Path = Path(__file__).parents[2] / "examples" / "first_card.py"

HEADER: str = (
    "from basra.bots.base import BasraBot\n"
    "from basra.core.cards import Card\n"
    "from basra.core.view import PlayerView\n"
)


def bot_source(class_name: str, extra: str = "") -> str:
    """The source of one simple bot class, with optional extra lines inside the class."""
    return (
        f"class {class_name}(BasraBot):\n"
        f"{extra}"
        "    def get_name(self) -> str:\n"
        f"        return '{class_name}'\n"
        "    def choose_card(self, view: PlayerView) -> Card:\n"
        "        return view.hand[0]\n"
    )


def any_view() -> PlayerView:
    """What the first player sees at the start of a match."""
    return new_match().view


def write(tmp_path: Path, source: str, name: str = "bot.py") -> Path:
    path: Path = tmp_path / name
    path.write_text(source, encoding="utf-8")
    return path


def test_the_example_bot_loads_and_plays_a_card_from_its_hand() -> None:
    bot_class = load_bot_from_file(EXAMPLE)
    bot = bot_class()
    view = any_view()
    assert bot.get_name() == "First card"
    assert bot.choose_card(view) in view.hand


def test_each_call_of_the_class_makes_a_fresh_bot() -> None:
    bot_class = load_bot_from_file(EXAMPLE)
    assert bot_class() is not bot_class()


def test_a_bot_written_as_a_dataclass_loads(tmp_path: Path) -> None:
    source: str = "from dataclasses import dataclass\n" + HEADER + "@dataclass\n"
    source += bot_source("Counter", "    turns: int = 0\n")
    assert load_bot_from_file(write(tmp_path, source))().get_name() == "Counter"


def test_bot_classes_imported_by_the_file_are_not_counted(tmp_path: Path) -> None:
    source: str = HEADER + "from basra.bots.easy import EasyBot\n" + bot_source("Mine")
    assert load_bot_from_file(write(tmp_path, source)).__name__ == "Mine"


def test_an_abstract_helper_class_is_not_counted(tmp_path: Path) -> None:
    source: str = HEADER + "class Helper(BasraBot):\n    pass\n" + bot_source("Mine")
    assert load_bot_from_file(write(tmp_path, source)).__name__ == "Mine"


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("x = 1\n", "defines 0"),
        (HEADER + bot_source("One") + bot_source("Two"), "defines 2"),
        (
            HEADER
            + bot_source("Picky", "    def __init__(self, level: int) -> None:\n        pass\n"),
            "creatable without arguments",
        ),
        ("def broken(:\n", "failed while importing"),
        ("raise RuntimeError('no network')\n", "no network"),
    ],
)
def test_a_file_that_is_not_one_usable_bot_is_refused_with_the_reason(
    tmp_path: Path, source: str, message: str
) -> None:
    with pytest.raises(ExternalBotError, match=message):
        load_bot_from_file(write(tmp_path, source))


def test_a_failed_import_leaves_no_module_behind(tmp_path: Path) -> None:
    with pytest.raises(ExternalBotError):
        load_bot_from_file(write(tmp_path, "raise ValueError('bad')\n"))
    assert MODULE_NAME not in sys.modules


@pytest.mark.parametrize("name", ["missing.py", "notes.txt"])
def test_a_path_that_is_not_a_python_file_is_refused(tmp_path: Path, name: str) -> None:
    if name.endswith(".txt"):
        write(tmp_path, "hello", name)
    with pytest.raises(ExternalBotError, match="not a Python file"):
        load_bot_from_file(tmp_path / name)
