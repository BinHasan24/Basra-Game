"""Tests for the game engine."""

from __future__ import annotations

import logging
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
    assert [result.new_round_dealt for result in results] == [False] * 7 + [True]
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
    assert game.scores == tuple(hand_score.total for hand_score in result.hand_result.scores)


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


def test_any_card_may_be_played_even_when_another_could_capture() -> None:
    game: BasraGame = stacked_first_deal()  # seat 1 holds 2h 3h 4h 5h, table 9c 8c 6c KC
    result: TurnResult = game.play_card(Card.parse("5h"))
    assert not result.capture.captures_anything
    assert game.table_cards == (*TABLE_CARDS, Card.parse("5h"))


def test_new_round_adds_no_cards_to_the_table() -> None:
    game: BasraGame = BasraGame(rng=random.Random(9))
    while True:
        table_before: tuple[Card, ...] = game.table_cards
        card: Card = game.current_view().hand[0]
        result: TurnResult = game.play_card(card)
        if result.new_round_dealt:
            break
    expected: list[Card] = [
        table_card for table_card in table_before if table_card not in result.capture.captured
    ]
    if not result.capture.captures_anything:
        expected.append(card)
    assert game.table_cards == tuple(expected)


@pytest.mark.parametrize("seed", range(20))
def test_last_table_cards_are_not_a_basra(seed: int) -> None:
    game: BasraGame = BasraGame(rng=random.Random(seed))
    basra_counts: list[int] = [0, 0]
    while True:
        result: TurnResult = play_first_card(game)
        if result.capture.is_basra:
            basra_counts[result.seat] += 1
        if result.ended_hand:
            break
    assert result.hand_result is not None
    assert [score.basra_count for score in result.hand_result.scores] == basra_counts


def test_basra_and_capture_are_logged_at_info(caplog: pytest.LogCaptureFixture) -> None:
    order: list[Card] = cards("9h Ah KH QH  2s 3s 4s 5s  4c 5c 3d 6d")
    game: BasraGame = BasraGame(player_names=("Ali", "Sara"), rng=StackedRandom(order))
    with caplog.at_level(logging.INFO, logger="basra.core.game"):
        game.play_card(Card.parse("9h"))  # 9 = 4+5 and 3+6: the whole table
    assert "Sara plays 9♥ and captures 4♣ 5♣ 3♦ 6♦" in caplog.messages
    assert "Sara makes a basra" in caplog.messages


def test_game_needs_two_player_names() -> None:
    with pytest.raises(ValueError, match="two players"):
        BasraGame(player_names=("Ali",))


def test_first_dealer_must_be_a_seat() -> None:
    with pytest.raises(ValueError, match="first_dealer"):
        BasraGame(first_dealer=2)


@pytest.mark.parametrize(
    ("scores", "winning_score", "winner"),
    [((50, 40), 51, None), ((51, 40), 51, 0), ((140, 152), 151, 1), ((160, 160), 151, None)],
)
def test_the_players_may_choose_other_points_to_win(
    scores: tuple[int, int], winning_score: int, winner: int | None
) -> None:
    assert find_winner(scores, winning_score) == winner


def test_a_game_to_fewer_points_ends_when_one_player_reaches_them() -> None:
    game: BasraGame = BasraGame(rng=random.Random(6), winning_score=31)
    assert game.winning_score == 31
    while game.phase is not Phase.GAME_OVER:
        if game.phase is Phase.HAND_OVER:
            game.start_next_hand()
        play_first_card(game)
    winner: int | None = game.winner_seat
    assert winner is not None
    assert game.scores[winner] >= 31


def test_the_default_points_to_win_are_101() -> None:
    assert BasraGame().winning_score == 101


@pytest.mark.parametrize("winning_score", [0, -5, 1001])
def test_points_to_win_outside_1_to_1000_are_refused(winning_score: int) -> None:
    with pytest.raises(ValueError, match="winning_score"):
        BasraGame(winning_score=winning_score)
