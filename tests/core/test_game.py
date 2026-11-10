"""Tests for the game engine."""

from __future__ import annotations

import random

import pytest

from basra.core.cards import Card
from basra.core.game import BasraGame, IllegalMoveError, Phase, TurnResult, find_winner, other_seat
from basra.core.view import PlayerView
from helpers import StackedRandom, cards


def play_first_card(game: BasraGame) -> TurnResult:
    """Play the first card in the hand of the player whose turn it is."""
    return game.play_card(game.current_view().hand[0])


def play_hand(game: BasraGame) -> TurnResult:
    """Play the first card in hand until the hand ends. Return the last turn."""
    while True:
        result: TurnResult = play_first_card(game)
        if result.ended_hand:
            return result


def cards_taken(result: TurnResult) -> int:
    """How many cards a turn added to the player's pile: the captured cards and the card played."""
    if not result.capture.captures_anything:
        return 0
    return len(result.capture.captured) + 1


SEAT_1_CARDS: list[Card] = cards("2h 3h 4h 5h")
SEAT_0_CARDS: list[Card] = cards("2s 3s 4s 5s")
TABLE_CARDS: list[Card] = cards("9c 8c 6c KC")


def stacked_first_deal() -> BasraGame:
    """A game whose table deal meets a jack and the 7♦ before the four table cards."""
    order: list[Card] = (
        SEAT_1_CARDS + SEAT_0_CARDS + cards("JS") + TABLE_CARDS[:2] + cards("7d") + TABLE_CARDS[2:]
    )
    return BasraGame(rng=StackedRandom(order), first_dealer=0)


def test_first_deal_gives_four_cards_each_and_the_player_after_the_dealer_starts() -> None:
    game: BasraGame = stacked_first_deal()
    assert game.view_for(1).hand == tuple(SEAT_1_CARDS)
    assert game.view_for(0).hand == tuple(SEAT_0_CARDS)
    assert game.current_seat == 1
    assert game.round_number == 1
    assert game.phase is Phase.PLAYING


def test_first_deal_puts_jacks_and_the_seven_of_diamonds_back_into_the_deck() -> None:
    game: BasraGame = stacked_first_deal()
    assert game.table_cards == tuple(TABLE_CARDS)
    assert game.deck_size == 40  # 52 - 8 in hands - 4 on the table: the J and 7♦ are back


def test_turns_alternate_and_captured_cards_leave_the_table() -> None:
    order: list[Card] = cards("9h 3h 4h 5h  2s 3s 4s 5s  9c 8c 6c KC")
    game: BasraGame = BasraGame(rng=StackedRandom(order), first_dealer=0)

    result: TurnResult = game.play_card(Card.parse("9h"))
    assert result.capture.captured == tuple(cards("9c"))
    assert game.table_cards == tuple(cards("8c 6c KC"))
    assert game.current_seat == 0

    game.play_card(Card.parse("2s"))
    assert game.table_cards == tuple(cards("8c 6c KC 2s"))
    assert game.current_seat == 1


def test_cannot_play_a_card_you_do_not_hold() -> None:
    game: BasraGame = BasraGame(rng=random.Random(1))
    other_hand: tuple[Card, ...] = game.view_for(other_seat(game.current_seat)).hand
    with pytest.raises(IllegalMoveError):
        game.play_card(other_hand[0])


def test_four_new_cards_each_once_both_hands_are_empty() -> None:
    game: BasraGame = BasraGame(rng=random.Random(2))
    results: list[TurnResult] = [play_first_card(game) for _ in range(8)]
    assert [r.new_round_dealt for r in results] == [False] * 7 + [True]
    assert game.round_number == 2
    assert len(game.view_for(0).hand) == 4
    assert len(game.view_for(1).hand) == 4
    assert game.deck_size == 32


@pytest.mark.parametrize("seed", range(20))
def test_hand_ends_after_six_rounds_and_last_capturer_takes_the_table(seed: int) -> None:
    game: BasraGame = BasraGame(rng=random.Random(seed))
    last_capturer: int | None = None
    pile_sizes: list[int] = [0, 0]
    while True:
        result: TurnResult = play_first_card(game)
        pile_sizes[result.seat] += cards_taken(result)
        if result.capture.captures_anything:
            last_capturer = result.seat
        if result.ended_hand:
            break

    assert game.round_number == 6
    assert game.deck_size == 0
    assert game.table_cards == ()
    assert result.leftover_seat == (last_capturer if result.leftover else None)
    if result.leftover_seat is not None:
        pile_sizes[result.leftover_seat] += len(result.leftover)
    assert result.hand_result is not None
    assert [score.card_count for score in result.hand_result.scores] == pile_sizes
    assert sum(pile_sizes) == 52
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


@pytest.mark.parametrize(
    ("scores", "winner"),
    [
        ((0, 0), None),
        ((100, 99), None),
        ((101, 50), 0),
        ((60, 120), 1),
        ((110, 105), 0),
        ((101, 101), None),
    ],
)
def test_winner_needs_101_points_and_the_higher_score(
    scores: tuple[int, int], winner: int | None
) -> None:
    assert find_winner(scores) == winner


def test_no_moves_after_game_over() -> None:
    game: BasraGame = BasraGame(rng=random.Random(6))
    while game.phase is not Phase.GAME_OVER:
        if game.phase is Phase.HAND_OVER:
            game.start_next_hand()
        play_first_card(game)
    assert game.current_view().hand == ()
    with pytest.raises(IllegalMoveError):
        game.play_card(Card.parse("2c"))


@pytest.mark.parametrize("seed", range(30))
def test_random_games_reach_101_and_never_lose_a_card(seed: int) -> None:
    rng: random.Random = random.Random(seed)
    game: BasraGame = BasraGame(rng=random.Random(seed))
    captured_count: int = 0
    while game.phase is not Phase.GAME_OVER:
        if game.phase is Phase.HAND_OVER:
            game.start_next_hand()
            captured_count = 0
        view: PlayerView = game.current_view()
        in_hands: int = len(view.hand) + view.opponent_card_count
        assert len(view.table_cards) + view.deck_size + in_hands + captured_count == 52
        captured_count += cards_taken(game.play_card(rng.choice(view.hand)))
    assert max(game.scores) >= 101
    assert game.winner_seat is not None
    assert game.scores[game.winner_seat] == max(game.scores)


def test_view_shows_own_hand_and_only_the_opponent_card_count() -> None:
    game: BasraGame = BasraGame(rng=random.Random(8))
    play_first_card(game)  # the first player now holds 3 cards, the other 4
    view: PlayerView = game.current_view()
    other_view: PlayerView = game.view_for(other_seat(view.seat))
    assert view.seat == game.current_seat
    assert len(view.hand) == 4
    assert view.opponent_card_count == len(other_view.hand) == 3
    assert not set(view.hand) & set(other_view.hand)
    assert view.table_cards == game.table_cards
