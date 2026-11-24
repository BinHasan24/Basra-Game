"""Tests for a bot's choice made on a worker thread."""

from __future__ import annotations

import threading

import pytest

from basra.core.cards import Card
from basra.play.thinking import BotThinking

KING: Card = Card.parse("KS")
TEN: Card = Card.parse("10H")
LONG_WAIT: float = 2.0
"""Far longer than any test needs; only reached if the worker hangs."""


def test_the_chosen_card_arrives() -> None:
    thinking: BotThinking = BotThinking(lambda: TEN, fallback=KING)
    assert thinking.result(LONG_WAIT) == TEN


def test_nothing_arrives_while_the_bot_is_still_choosing() -> None:
    answer: threading.Event = threading.Event()

    def slow_choice() -> Card:
        answer.wait(LONG_WAIT)
        return TEN

    thinking: BotThinking = BotThinking(slow_choice, fallback=KING)
    assert thinking.result() is None
    assert thinking.result(0.01) is None
    answer.set()
    assert thinking.result(LONG_WAIT) == TEN


def test_a_failed_choice_gives_the_fallback_card(caplog: pytest.LogCaptureFixture) -> None:
    def broken_choice() -> Card:
        raise RuntimeError("broken")

    assert BotThinking(broken_choice, fallback=KING).result(LONG_WAIT) == KING
    assert "plays its first card" in caplog.text


def test_no_card_at_all_gives_the_fallback_card() -> None:
    assert BotThinking(lambda: None, fallback=KING).result(LONG_WAIT) == KING
