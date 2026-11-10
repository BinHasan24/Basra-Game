"""Tests for the game engine."""

from __future__ import annotations

import random
from collections.abc import Sequence

import pytest

from basra.core.cards import Card
from basra.console import ConsoleApp
from basra.core.game import BasraGame, IllegalMoveError, Phase, TurnResult
from basra.core.scoring import HandResult, HandScore, HandScorer
from conftest import StackedRandom, cards


def phase_of(game: BasraGame) -> Phase:
    """Read the phase through a call, so the type checker does not assume it is fixed."""
    return game.phase


def play_hand(game: BasraGame) -> TurnResult:
    """Play the first legal card until the hand ends. Return the last turn."""
    while True:
        result: TurnResult = game.play_card(game.legal_cards()[0])
        if result.ended_hand:
            return result


def test_first_deal() -> None:
    seat1: list[Card] = cards("2h 3h 4h 5h")
    seat0: list[Card] = cards("2s 3s 4s 5s")
    table: list[Card] = cards("9c 8c 6c KC")
    order: list[Card] = seat1 + seat0 + cards("JS") + table[:2] + cards("7d") + table[2:]
    game: BasraGame = BasraGame(rng=StackedRandom(order), first_dealer=0)

    assert game.players[1].hand == tuple(seat1)
    assert game.players[0].hand == tuple(seat0)
    assert game.table == tuple(table)
    assert game.deck_size == 40  # the jack and the 7♦ went back into the deck
    assert game.current_seat == 1  # the player after the dealer starts
    assert game.round_number == 1
    assert game.phase is Phase.PLAYING


def test_play_capture_and_alternate_turns() -> None:
    order: list[Card] = cards("9h 3h 4h 5h  2s 3s 4s 5s  9c 8c 6c KC")
    game: BasraGame = BasraGame(rng=StackedRandom(order), first_dealer=0)

    result: TurnResult = game.play_card(Card.parse("9h"))
    assert result.capture.captured == tuple(cards("9c"))
    assert game.players[1].pile == tuple(cards("9c 9h"))
    assert game.table == tuple(cards("8c 6c KC"))
    assert game.current_seat == 0

    game.play_card(Card.parse("2s"))
    assert game.table == tuple(cards("8c 6c KC 2s"))
    assert game.current_seat == 1


def test_cannot_play_a_card_you_do_not_hold() -> None:
    game: BasraGame = BasraGame(rng=random.Random(1))
    other_hand: tuple[Card, ...] = game.players[1 - game.current_seat].hand
    with pytest.raises(IllegalMoveError):
        game.play_card(other_hand[0])


def test_new_cards_after_both_hands_are_empty() -> None:
    game: BasraGame = BasraGame(rng=random.Random(2))
    results: list[TurnResult] = [game.play_card(game.legal_cards()[0]) for _ in range(8)]
    assert [r.new_round_dealt for r in results] == [False] * 7 + [True]
    assert game.round_number == 2
    assert all(len(p.hand) == 4 for p in game.players)
    assert game.deck_size == 32


@pytest.mark.parametrize("seed", range(20))
def test_end_of_hand(seed: int) -> None:
    game: BasraGame = BasraGame(rng=random.Random(seed))
    last_capturer: int | None = None
    while True:
        result: TurnResult = game.play_card(game.legal_cards()[0])
        if result.capture.captures_anything:
            last_capturer = result.seat
        if result.ended_hand:
            break

    assert game.round_number == 6
    assert game.deck_size == 0
    assert game.table == ()
    assert result.leftover_seat == (last_capturer if result.leftover else None)
    assert sum(len(p.pile) for p in game.players) == 52
    assert result.hand_result is not None
    assert game.scores == tuple(s.total for s in result.hand_result.scores)


def test_dealer_changes_every_hand() -> None:
    game: BasraGame = BasraGame(rng=random.Random(3), first_dealer=0)
    assert (game.dealer_seat, game.current_seat) == (0, 1)
    play_hand(game)
    assert game.phase is Phase.HAND_OVER
    game.start_next_hand()
    assert (game.dealer_seat, game.current_seat) == (1, 0)
    assert game.hand_number == 2


def test_cannot_start_next_hand_while_playing() -> None:
    game: BasraGame = BasraGame(rng=random.Random(4))
    with pytest.raises(IllegalMoveError):
        game.start_next_hand()


class FixedScorer(HandScorer):
    """A scorer that gives preset totals, to test the end of the game."""

    def __init__(self, totals: Sequence[tuple[int, int]]) -> None:
        self._totals: list[tuple[int, int]] = list(totals)

    def score(
        self,
        piles: Sequence[Sequence[Card]],
        basra_counts: Sequence[int],
        carried_bonus: int = 0,
    ) -> HandResult:
        """Return the next preset totals as card points."""
        first, second = self._totals.pop(0)
        return HandResult(
            scores=(HandScore(0, first, 0, 0), HandScore(0, second, 0, 0)),
            carried_bonus=0,
        )


def test_equal_scores_over_101_play_another_hand() -> None:
    game: BasraGame = BasraGame(rng=random.Random(5), scorer=FixedScorer([(101, 101), (5, 3)]))
    play_hand(game)
    assert game.phase is Phase.HAND_OVER
    assert game.winner is None

    game.start_next_hand()
    play_hand(game)
    assert phase_of(game) is Phase.GAME_OVER
    assert game.winner is game.players[0]
    assert game.scores == (106, 104)


def test_no_moves_after_game_over() -> None:
    game: BasraGame = BasraGame(rng=random.Random(6), scorer=FixedScorer([(0, 120)]))
    play_hand(game)
    assert game.winner is game.players[1]
    assert game.legal_cards() == ()
    with pytest.raises(IllegalMoveError):
        game.play_card(Card.parse("2c"))


@pytest.mark.parametrize("seed", range(30))
def test_random_games_finish(seed: int) -> None:
    rng: random.Random = random.Random(seed)
    game: BasraGame = BasraGame(rng=random.Random(seed))
    while game.phase is not Phase.GAME_OVER:
        if game.phase is Phase.HAND_OVER:
            game.start_next_hand()
        total: int = len(game.table) + game.deck_size + sum(len(p.hand) + len(p.pile) for p in game.players)
        assert total == 52
        game.play_card(rng.choice(game.legal_cards()))
    assert max(game.scores) >= 101
    assert game.winner is not None and game.winner.score == max(game.scores)


def test_console_plays_a_whole_game() -> None:
    output: list[str] = []
    game: BasraGame = BasraGame(rng=random.Random(7))
    ConsoleApp(game, read=lambda _prompt: "1", write=output.append).run()
    assert game.phase is Phase.GAME_OVER
    assert output[-1].endswith(".") and "wins the game" in output[-1]
