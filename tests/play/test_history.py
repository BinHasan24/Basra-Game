"""Tests for the scorebook of finished matches."""

from __future__ import annotations

import random
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from basra.bots.ai_client import AiConfig, Provider
from basra.bots.factory import Level
from basra.bots.medium import MediumBot
from basra.play.history import (
    HISTORY_PAGE_SIZE,
    NO_AI_LABEL,
    MatchHistory,
    MatchRecord,
    default_history_path,
    record_for,
    seat_label,
)
from basra.play.match import Match, Stage
from basra.play.messages import history_line
from basra.play.setup import GameSetup, SeatChoice, SeatKind
from helpers import play_until

WHEN: datetime = datetime(2026, 11, 30, 14, 5, 9, tzinfo=UTC)


def record(winner: str = "Ali", minutes: int = 0) -> MatchRecord:
    return MatchRecord(
        played=WHEN + timedelta(minutes=minutes),
        names=("Ali", "Sara"),
        kinds=("Person", "Hard"),
        scores=(101, 64),
        winner=winner,
        winning_score=101,
    )


def test_a_saved_match_is_read_back_unchanged(tmp_path: Path) -> None:
    history: MatchHistory = MatchHistory(tmp_path / "Basra" / "matches.sqlite3")
    history.save("one", record())
    assert history.page(0) == (record(),)


def test_saving_the_same_match_twice_keeps_one_record(tmp_path: Path) -> None:
    history: MatchHistory = MatchHistory(tmp_path / "matches.sqlite3")
    history.save("one", record())
    history.save("one", record(winner="Sara"))
    assert history.page(0) == (record(),)


def test_pages_show_the_newest_matches_first(tmp_path: Path) -> None:
    history: MatchHistory = MatchHistory(tmp_path / "matches.sqlite3")
    for minute in range(HISTORY_PAGE_SIZE + 2):
        history.save(str(minute), record(minutes=minute))
    newest: tuple[MatchRecord, ...] = history.page(0)
    older: tuple[MatchRecord, ...] = history.page(1)
    assert len(newest) == HISTORY_PAGE_SIZE
    assert newest[0].played == WHEN + timedelta(minutes=HISTORY_PAGE_SIZE + 1)
    assert [r.played for r in older] == [WHEN + timedelta(minutes=1), WHEN]
    assert history.page(2) == ()


def test_before_the_first_save_there_is_no_file_and_no_match(tmp_path: Path) -> None:
    history: MatchHistory = MatchHistory(tmp_path / "missing" / "matches.sqlite3")
    assert history.page(0) == ()
    assert not history.path.exists()


def test_a_scorebook_written_by_the_first_release_is_still_read(tmp_path: Path) -> None:
    path: Path = tmp_path / "matches.sqlite3"
    with closing(sqlite3.connect(path)) as database, database:
        database.execute(
            "CREATE TABLE IF NOT EXISTS matches (id TEXT PRIMARY KEY, played TEXT, first TEXT, "
            "second TEXT, left_kind TEXT, right_kind TEXT, left_score INTEGER, "
            "right_score INTEGER, winner TEXT, target INTEGER)"
        )
        database.execute(
            "INSERT OR IGNORE INTO matches VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                "abc",
                "2026-11-24T12:05:52+01:00",
                "Ali",
                "Sara",
                "Person",
                "Hard",
                101,
                64,
                "Ali",
                101,
            ),
        )
    (old,) = MatchHistory(path).page(0)
    assert history_line(old) == (
        "2026-11-24 12:05   Ali (Person)  101 - 64  Sara (Hard)   Winner: Ali"
    )


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"LOCALAPPDATA": "C:/Users/A/AppData/Local"}, Path("C:/Users/A/AppData/Local")),
        ({"XDG_DATA_HOME": "/data"}, Path("/data")),
        ({}, Path("/home/a/.local/share")),
    ],
)
def test_the_scorebook_lives_in_the_systems_folder_for_program_data(
    env: dict[str, str], expected: Path
) -> None:
    path: Path = default_history_path(env, Path("/home/a"))
    assert path == expected / "Basra" / "matches.sqlite3"


def test_each_seat_is_described_by_who_played_it() -> None:
    config: AiConfig = AiConfig(Provider.OPENAI, "ai-sage/GigaChat3.5", "", "http://x")
    with_all: GameSetup = GameSetup(ai=config, external=MediumBot)
    assert seat_label(SeatChoice(), with_all) == "Person"
    assert seat_label(SeatChoice(kind=SeatKind.COMPUTER, level=Level.HARD), with_all) == "Hard"
    assert seat_label(SeatChoice(kind=SeatKind.AI), with_all) == "GigaChat3.5"
    assert seat_label(SeatChoice(kind=SeatKind.AI), GameSetup()) == NO_AI_LABEL
    assert seat_label(SeatChoice(kind=SeatKind.EXTERNAL), with_all) == "MediumBot"
    assert seat_label(SeatChoice(kind=SeatKind.EXTERNAL), GameSetup()) == "External"


def test_a_finished_match_is_recorded_with_its_winner_and_points() -> None:
    setup: GameSetup = GameSetup(winning_score=1)
    match: Match = setup.make_match(random.Random(4))
    play_until(match, Stage.GAME_OVER, random.Random(4))
    finished: MatchRecord = record_for(match, setup, WHEN)
    assert finished.winner == match.winner_name
    assert finished.names == match.names
    assert finished.scores == match.scores
    assert finished.kinds == ("Person", "Medium")
    assert finished.winning_score == 1


def test_a_match_without_a_winner_is_not_recorded() -> None:
    setup: GameSetup = GameSetup()
    with pytest.raises(ValueError, match="only a finished match"):
        record_for(setup.make_match(random.Random(1)), setup, WHEN)
