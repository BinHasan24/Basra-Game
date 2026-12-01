"""Tests for the AI player with a fake language model."""

from __future__ import annotations

import logging
import random
import re

import pytest

from basra.bots.ai import MAX_FAILURES, AiBot, make_ai_bot
from basra.bots.ai_client import AiConfig, LlmError, Provider
from basra.bots.ai_prompt import SYSTEM_PROMPT
from basra.bots.base import BasraBot
from basra.bots.hard import HardBot
from basra.core.capture import Capture
from basra.core.cards import Card
from basra.core.game import BasraGame
from basra.core.view import PlayerView
from basra.play.match import Match, Stage
from helpers import cards


class FakeModel:
    """Answers with the given texts in turn; an ``LlmError`` in the list is raised."""

    def __init__(self, *answers: str | LlmError) -> None:
        self.answers: list[str | LlmError] = list(answers)
        self.questions: list[tuple[str, str]] = []

    def complete(self, system: str, prompt: str) -> str:
        """Record the question and give the next answer."""
        self.questions.append((system, prompt))
        answer: str | LlmError = self.answers.pop(0)
        if isinstance(answer, LlmError):
            raise answer
        return answer


class LastCardBot(BasraBot):
    """A fallback that plays its last card and counts what it hears."""

    def __init__(self) -> None:
        self.turns_heard: int = 0
        self.hands_heard: int = 0

    def get_name(self) -> str:
        """Return a name for the logs."""
        return "Last card"

    def choose_card(self, view: PlayerView) -> Card:
        """Play the last card."""
        return view.hand[-1]

    def observe_turn(self, seat: int, capture: Capture) -> None:
        """Count the turns."""
        self.turns_heard += 1

    def observe_new_hand(self) -> None:
        """Count the hands."""
        self.hands_heard += 1


def view_of(hand: str, table: str = "4S 6H QD") -> PlayerView:
    return PlayerView(
        seat=0,
        hand=tuple(cards(hand)),
        table_cards=tuple(cards(table)),
        scores=(0, 0),
        deck_size=20,
        opponent_card_count=4,
        round_number=1,
        hand_number=1,
    )


def test_it_plays_the_card_the_model_names() -> None:
    model: FakeModel = FakeModel('{"card": "10H", "reason": "Take ten."}')
    bot: AiBot = AiBot(model, winning_score=101, fallback=LastCardBot())
    assert bot.choose_card(view_of("10H KS")) == Card.parse("10H")
    system, prompt = model.questions[0]
    assert system == SYSTEM_PROMPT
    assert "- 10H: captures 4S 6H." in prompt
    assert "played to 101 points" in prompt


def test_the_debug_log_names_the_card_and_how_long_the_model_took(
    caplog: pytest.LogCaptureFixture,
) -> None:
    model: FakeModel = FakeModel('{"card": "10H", "reason": "Take ten."}')
    bot: AiBot = AiBot(model, winning_score=101, fallback=LastCardBot())
    with caplog.at_level(logging.DEBUG, logger="basra.bots.ai"):
        bot.choose_card(view_of("10H KS"))
    assert re.search(r"The AI plays 10♥ in \d+\.\d\d s: Take ten\.", caplog.text)


@pytest.mark.parametrize("answer", ['{"card": "QH"}', "no idea", LlmError("timed out")])
def test_without_a_valid_answer_the_fallback_chooses(
    answer: str | LlmError, caplog: pytest.LogCaptureFixture
) -> None:
    bot: AiBot = AiBot(FakeModel(answer), winning_score=101, fallback=LastCardBot())
    assert bot.choose_card(view_of("10H KS")) == Card.parse("KS")
    assert "the hard computer chooses" in caplog.text


def test_after_two_failures_in_a_row_the_model_is_not_asked_again(
    caplog: pytest.LogCaptureFixture,
) -> None:
    model: FakeModel = FakeModel(*[LlmError("offline")] * MAX_FAILURES)
    bot: AiBot = AiBot(model, winning_score=101, fallback=LastCardBot())
    for _ in range(MAX_FAILURES + 3):
        assert bot.choose_card(view_of("10H KS")) == Card.parse("KS")
    assert len(model.questions) == MAX_FAILURES
    assert not bot.is_asking
    assert f"failed {MAX_FAILURES} times" in caplog.text


def test_a_good_answer_resets_the_failures() -> None:
    model: FakeModel = FakeModel(
        LlmError("slow"), '{"card": "10H"}', LlmError("slow"), '{"card": "10H"}'
    )
    bot: AiBot = AiBot(model, winning_score=101, fallback=LastCardBot())
    for _ in range(4):
        bot.choose_card(view_of("10H KS"))
    assert bot.is_asking
    assert len(model.questions) == 4


def test_it_tells_the_model_and_the_fallback_what_was_played() -> None:
    fallback: LastCardBot = LastCardBot()
    model: FakeModel = FakeModel('{"card": "KS"}', '{"card": "KS"}')
    bot: AiBot = AiBot(model, winning_score=101, fallback=fallback)
    bot.observe_turn(1, Capture(Card.parse("9D"), (Card.parse("9C"),)))
    bot.choose_card(view_of("KS"))
    assert "Cards already played this hand: 9C 9D." in model.questions[0][1]
    bot.observe_new_hand()
    bot.choose_card(view_of("KS"))
    assert "Cards already played this hand: none." in model.questions[1][1]
    assert (fallback.turns_heard, fallback.hands_heard) == (1, 1)


def test_without_settings_the_seat_gets_the_hard_computer(
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert isinstance(make_ai_bot(None, 101), HardBot)
    assert "No AI is set up" in caplog.text
    config: AiConfig = AiConfig(Provider.OPENAI, "m", "key", "http://127.0.0.1:9/none")
    bot: BasraBot = make_ai_bot(config, 101)
    assert isinstance(bot, AiBot)
    assert bot.get_name() == "AI player"


def test_a_whole_game_against_a_model_that_always_names_its_first_card() -> None:
    class FirstCardModel:
        """Reads the hand from the prompt and names its first card."""

        def __init__(self) -> None:
            self.questions: int = 0

        def complete(self, system: str, prompt: str) -> str:
            """Name the first card listed under "Your hand"."""
            self.questions += 1
            first: str = prompt.split("\n- ", 1)[1].split(":", 1)[0]
            return f'{{"card": "{first}", "reason": "First card."}}'

    model: FirstCardModel = FirstCardModel()
    rng: random.Random = random.Random(4)
    bots: list[BasraBot | None] = [AiBot(model, 101), HardBot()]
    match: Match = Match(BasraGame(("AI", "Hard"), rng=rng), bots)
    for _ in range(5000):
        if match.stage is Stage.GAME_OVER:
            break
        if match.stage is Stage.BOT_TURN:
            match.play_bot_turn()
        else:
            match.confirm()
    assert match.winner_name in ("AI", "Hard")
    assert bots[0] is not None
    assert isinstance(bots[0], AiBot)
    assert bots[0].is_asking
    assert model.questions > 50
