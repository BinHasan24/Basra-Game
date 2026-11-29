"""Tests for the computer players: legal cards, their strategies, and their strength."""

from __future__ import annotations

import random

import pytest

from basra.bots.base import BasraBot
from basra.bots.easy import EasyBot
from basra.bots.factory import LEVEL_NOTES, Level, make_bot
from basra.bots.hard import HardBot
from basra.bots.medium import MediumBot
from basra.core.capture import find_capture
from basra.core.cards import Card
from basra.core.game import BasraGame, Phase
from basra.core.view import PlayerView
from helpers import cards


def view(hand: str, table: str, opponent_cards: int = 4) -> PlayerView:
    """A view with a chosen hand and table."""
    return PlayerView(
        seat=0,
        hand=tuple(cards(hand)),
        table_cards=tuple(cards(table)),
        scores=(0, 0),
        deck_size=20,
        opponent_card_count=opponent_cards,
        round_number=3,
        hand_number=1,
    )


def play_game(bots: list[BasraBot], seed: int) -> int:
    """Play a whole game between two bots; return the winning seat."""
    game: BasraGame = BasraGame(("A", "B"), rng=random.Random(seed))
    while game.phase is not Phase.GAME_OVER:
        if game.phase is Phase.HAND_OVER:
            game.start_next_hand()
            for bot in bots:
                bot.observe_new_hand()
        seat: int = game.current_seat
        card: Card = bots[seat].choose_card(game.current_view())
        result = game.play_card(card)
        for bot in bots:
            bot.observe_turn(seat, result.capture)
    winner: int | None = game.winner_seat
    assert winner is not None
    return winner


@pytest.mark.parametrize("level", list(Level))
def test_every_bot_always_plays_a_card_from_its_hand(level: Level) -> None:
    game: BasraGame = BasraGame(rng=random.Random(4))
    bot: BasraBot = make_bot(level, random.Random(4))
    for _ in range(3 * 48):  # three hands
        if game.phase is Phase.HAND_OVER:
            game.start_next_hand()
        if game.phase is Phase.GAME_OVER:
            break
        current: PlayerView = game.current_view()
        card: Card = bot.choose_card(current)
        assert card in current.hand
        game.play_card(card)


def test_the_factory_makes_each_level_and_names_it() -> None:
    assert isinstance(make_bot(Level.EASY, random.Random(1)), EasyBot)
    assert isinstance(make_bot(Level.MEDIUM, random.Random(1)), MediumBot)
    assert isinstance(make_bot(Level.HARD, random.Random(1)), HardBot)
    for level in Level:
        assert make_bot(level, random.Random(1)).get_name().startswith(level.value)
        assert LEVEL_NOTES[level].startswith(level.value)


@pytest.mark.parametrize("seed", range(30))
def test_easy_never_leaves_a_basra_when_a_safe_card_exists(seed: int) -> None:
    # 5 on the 2 leaves 2 + 5: any 7 would clear it. 9 on the 2 leaves nothing to clear.
    assert EasyBot(random.Random(seed)).choose_card(view("5c 9h", "2d")) == Card.parse("9h")


def test_easy_still_plays_when_no_card_is_safe() -> None:
    played: Card = EasyBot(random.Random(1)).choose_card(view("5c 4h", "2d"))
    assert played in cards("5c 4h")


def test_medium_takes_the_capture_worth_most() -> None:
    # 10 takes the 10♦ (3 points); 8 takes 3 + 5 (no points).
    assert MediumBot().choose_card(view("8c 10s", "10d 3h 5d")) == Card.parse("10s")


def test_medium_avoids_leaving_a_basra() -> None:
    # Neither card takes anything; the 5 would leave 2 + 5 for any 7.
    assert MediumBot().choose_card(view("5c Ks", "2d")) == Card.parse("Ks")


def test_medium_keeps_its_valuable_cards_when_nothing_else_differs() -> None:
    # Nothing is taken and nothing is risked either way: lay down the card worth less.
    assert MediumBot().choose_card(view("As 9h", "Qd Kc", opponent_cards=0)) == Card.parse("9h")


def test_hard_remembers_the_hand_and_forgets_it_at_the_next() -> None:
    bot: HardBot = HardBot()
    bot.observe_turn(1, find_capture(Card.parse("8d"), cards("3h 5c")))
    assert bot.remembered == frozenset(cards("8d 3h 5c"))
    bot.observe_new_hand()
    assert bot.remembered == frozenset()


def test_hard_avoids_leaving_a_basra_too() -> None:
    assert HardBot().choose_card(view("5c Ks", "2d")) == Card.parse("Ks")


GAMES: int = 40


@pytest.mark.parametrize(
    ("stronger", "weaker", "least_wins"),
    [(Level.MEDIUM, Level.EASY, 26), (Level.HARD, Level.MEDIUM, 24)],
)
def test_a_stronger_level_wins_most_games(stronger: Level, weaker: Level, least_wins: int) -> None:
    # 40 whole games, seats swapped every game; over 200 games the rates were 80 % and 70 %.
    wins: int = 0
    for seed in range(GAMES):
        rng: random.Random = random.Random(seed)
        if seed % 2 == 0:
            wins += play_game([make_bot(stronger, rng), make_bot(weaker, rng)], seed) == 0
        else:
            wins += play_game([make_bot(weaker, rng), make_bot(stronger, rng)], seed) == 1
    assert wins >= least_wins
