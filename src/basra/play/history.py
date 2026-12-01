"""The scorebook: every finished match, kept on this computer from one game to the next.

A match is saved once, when the engine decides the winner. A match that is left or
restarted is never saved, so the scorebook only holds real results. The records live in a
small SQLite database in the player's data folder, outside the installed game, so a new
version of the game keeps them.

This module stores and reads ``MatchRecord`` values and nothing else: the sentences on the
History panel are built in ``play.messages``, and the window decides when to save.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from basra.play.match import Match
from basra.play.setup import GameSetup, SeatChoice, SeatKind

HISTORY_PAGE_SIZE: int = 6
"""Matches shown on one page of the History panel."""
FOLDER_NAME: str = "Basra"
DATABASE_NAME: str = "matches.sqlite3"
NO_AI_LABEL: str = "Hard fallback"
"""How an AI seat is described when no AI was set up, so the hard computer played it."""

_CREATE_TABLE: str = """CREATE TABLE IF NOT EXISTS matches (
    id TEXT PRIMARY KEY, played TEXT, first TEXT, second TEXT, left_kind TEXT,
    right_kind TEXT, left_score INTEGER, right_score INTEGER, winner TEXT, target INTEGER)"""
"""One row per match. ``first``/``second`` are the names and ``left_kind``/``right_kind``
who played each seat; the column names are kept so older scorebooks stay readable."""
_INSERT: str = "INSERT OR IGNORE INTO matches VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
_SELECT_PAGE: str = """SELECT played, first, second, left_kind, right_kind, left_score,
    right_score, winner, target FROM matches ORDER BY rowid DESC LIMIT ? OFFSET ?"""


@dataclass(frozen=True, slots=True)
class MatchRecord:
    """One finished match.

    Attributes:
        played: When it ended, in the player's time zone.
        names: Both players' names, in seat order.
        kinds: Who played each seat: "Person", a computer level, an AI model or a bot class.
        scores: Both final scores, in seat order.
        winner: The winner's name.
        winning_score: The points that were needed to win.
    """

    played: datetime
    names: tuple[str, str]
    kinds: tuple[str, str]
    scores: tuple[int, int]
    winner: str
    winning_score: int


def default_history_path(env: Mapping[str, str], home: Path) -> Path:
    """Where the scorebook is kept: the usual folder for program data of this system.

    Args:
        env: The environment variables.
        home: The player's home folder.

    Returns:
        ``%LOCALAPPDATA%`` on Windows, else ``$XDG_DATA_HOME`` or ``~/.local/share``, then
        ``Basra/matches.sqlite3``.
    """
    root: str | None = env.get("LOCALAPPDATA") or env.get("XDG_DATA_HOME")
    folder: Path = Path(root) if root else home / ".local" / "share"
    return folder / FOLDER_NAME / DATABASE_NAME


def seat_label(choice: SeatChoice, setup: GameSetup) -> str:
    """Who played a seat, in a word or two, for the History panel.

    Args:
        choice: The seat as chosen on the start screen.
        setup: The whole setup, for the AI model and the external bot.

    Returns:
        "Person", the computer's level, the AI model's short name, or the bot's class name.
    """
    if choice.kind is SeatKind.COMPUTER:
        return choice.level.value
    if choice.kind is SeatKind.AI:
        return setup.ai.model.split("/")[-1] if setup.ai is not None else NO_AI_LABEL
    if choice.kind is SeatKind.EXTERNAL and setup.external is not None:
        return setup.external.__name__
    word: str = choice.kind.value
    return word


def record_for(match: Match, setup: GameSetup, played: datetime) -> MatchRecord:
    """Describe a finished match.

    Args:
        match: A match whose winner is decided.
        setup: The choices it was started with.
        played: When it ended.

    Returns:
        The record to save.

    Raises:
        ValueError: If the match has no winner yet.
    """
    if match.winner_name is None:
        raise ValueError("only a finished match is recorded")
    first, second = match.names
    left, right = match.scores
    return MatchRecord(
        played=played,
        names=(first, second),
        kinds=(seat_label(setup.seats[0], setup), seat_label(setup.seats[1], setup)),
        scores=(left, right),
        winner=match.winner_name,
        winning_score=match.winning_score,
    )


class MatchHistory:
    """The scorebook in one SQLite file. Each call opens the file and closes it again.

    Args:
        path: The database file; it and its folder are made on the first save.
    """

    def __init__(self, path: Path) -> None:
        self._path: Path = path

    @property
    def path(self) -> Path:
        """The database file."""
        return self._path

    def save(self, match_id: str, record: MatchRecord) -> None:
        """Save a match, once: saving the same ``match_id`` again changes nothing.

        Args:
            match_id: A name unique to this match, made when it started.
            record: The finished match.

        Raises:
            OSError: If the folder cannot be made.
            sqlite3.Error: If the database cannot be written.
        """
        self._path.parent.mkdir(parents=True, exist_ok=True)
        row: tuple[str | int, ...] = (
            match_id,
            record.played.isoformat(timespec="seconds"),
            *record.names,
            *record.kinds,
            *record.scores,
            record.winner,
            record.winning_score,
        )
        with closing(sqlite3.connect(self._path)) as database, database:
            database.execute(_CREATE_TABLE)
            database.execute(_INSERT, row)

    def page(self, number: int) -> tuple[MatchRecord, ...]:
        """Read one page of matches, the newest first.

        Args:
            number: 0 for the newest page, 1 for the one before it, and so on.

        Returns:
            Up to ``HISTORY_PAGE_SIZE`` records; none past the oldest match, or before the
            first save.

        Raises:
            sqlite3.Error: If the database cannot be read.
        """
        if not self._path.exists():
            return ()
        with closing(sqlite3.connect(self._path)) as database:
            database.execute(_CREATE_TABLE)
            rows: list[tuple[str, str, str, str, str, int, int, str, int]] = database.execute(
                _SELECT_PAGE, (HISTORY_PAGE_SIZE, number * HISTORY_PAGE_SIZE)
            ).fetchall()
        return tuple(_record_from(row) for row in rows)


def _record_from(row: tuple[str, str, str, str, str, int, int, str, int]) -> MatchRecord:
    """Turn a database row back into a record."""
    played, first, second, left_kind, right_kind, left, right, winner, target = row
    return MatchRecord(
        played=datetime.fromisoformat(played),
        names=(first, second),
        kinds=(left_kind, right_kind),
        scores=(left, right),
        winner=winner,
        winning_score=target,
    )
