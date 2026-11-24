"""Tests for the flow of a match on one shared screen."""

from __future__ import annotations

import random

import pytest

from basra.core.constants import CARDS_PER_DEAL, ROUNDS_PER_HAND
from basra.core.game import BasraGame, TurnResult
from basra.core.scoring import HandResult
from basra.play.match import Match, Stage

DECK_SIZE: int = 52
TURNS_PER_HAND: int = 2 * CARDS_PER_DEAL * ROUNDS_PER_HAND
MAX_HANDS: int = 40
"""Far more hands than a game to 101 ever takes; reaching it means the flow is stuck."""


def new_match(seed: int = 1) -> Match:
    return Match(BasraGame(("Hussein", "Sara"), rng=random.Random(seed)))


def play_one(match: Match, rng: random.Random) -> TurnResult | None:
    """Uncover the next player and play a random card of theirs."""
    match.confirm()
    match.select(rng.randrange(len(match.view.hand)))
    return match.play_selected()


def play_hand(match: Match, rng: random.Random) -> None:
    """Play until the hand is scored."""
    while match.stage is not Stage.HAND_OVER:
        play_one(match, rng)


def test_a_match_starts_with_the_hands_covered() -> None:
    match: Match = new_match()
    assert match.stage is Stage.COVER
    assert match.last_move is None


def test_confirming_the_cover_shows_the_current_players_turn() -> None:
    match: Match = new_match()
    match.confirm()
    assert match.stage is Stage.TURN
    assert len(match.view.hand) == CARDS_PER_DEAL


def test_a_card_cannot_be_chosen_while_the_hands_are_covered() -> None:
    match: Match = new_match()
    match.select(0)
    assert match.selected is None


@pytest.mark.parametrize("position", [-1, CARDS_PER_DEAL])
def test_a_position_outside_the_hand_is_ignored(position: int) -> None:
    match: Match = new_match()
    match.confirm()
    match.select(position)
    assert match.selected is None


def test_nothing_is_played_without_a_chosen_card() -> None:
    match: Match = new_match()
    match.confirm()
    assert match.play_selected() is None
    assert match.stage is Stage.TURN


def test_the_choice_can_be_cleared() -> None:
    match: Match = new_match()
    match.confirm()
    match.select(2)
    match.select(None)
    assert match.selected is None


def test_playing_a_card_covers_the_screen_for_the_other_player() -> None:
    match: Match = new_match()
    first: str = match.current_name
    match.confirm()
    match.select(0)
    card_played = match.view.hand[0]
    result: TurnResult | None = match.play_selected()
    assert result is not None
    assert result.capture.card == card_played
    assert match.stage is Stage.COVER
    assert match.selected is None
    assert match.current_name != first
    assert match.last_move is not None
    assert match.last_move.startswith(f"{first} played")


def test_the_last_card_of_a_hand_shows_the_hand_scores() -> None:
    match: Match = new_match()
    rng: random.Random = random.Random(5)
    turns: int = 0
    while match.stage is not Stage.HAND_OVER:
        play_one(match, rng)
        turns += 1
    assert turns == TURNS_PER_HAND
    result: HandResult | None = match.last_hand
    assert result is not None
    assert sum(score.card_count for score in result.scores) == DECK_SIZE


def test_confirming_the_scores_deals_the_next_hand_covered() -> None:
    match: Match = new_match()
    play_hand(match, random.Random(5))
    match.confirm()
    assert match.stage is Stage.COVER
    assert match.hand_number == 2
    assert match.last_move is None


def test_nothing_can_be_played_on_the_score_screen() -> None:
    match: Match = new_match()
    play_hand(match, random.Random(5))
    match.select(0)
    assert match.play_selected() is None
    assert match.stage is Stage.HAND_OVER


def play_game(match: Match, rng: random.Random) -> int:
    """Play a whole game with random cards; return how many hands it took.

    Checks after every hand that all 52 cards ended in the players' piles.
    """
    for hands in range(1, MAX_HANDS + 1):
        play_hand(match, rng)
        result: HandResult | None = match.last_hand
        assert result is not None
        assert sum(score.card_count for score in result.scores) == DECK_SIZE
        match.confirm()
        if match.stage is Stage.GAME_OVER:
            return hands
    pytest.fail(f"no winner after {MAX_HANDS} hands")


def test_a_whole_game_ends_on_the_winner_screen() -> None:
    match: Match = new_match(seed=3)
    play_game(match, random.Random(3))
    assert match.stage is Stage.GAME_OVER
    assert match.winner_name in match.names
    assert max(match.scores) >= 101


def test_the_winner_screen_stays_put() -> None:
    match: Match = new_match(seed=3)
    play_game(match, random.Random(3))
    match.confirm()
    match.select(0)
    assert match.play_selected() is None
    assert match.stage is Stage.GAME_OVER


SOAK_GAMES: int = 1000


def test_a_thousand_random_games_all_end_with_every_card_accounted_for() -> None:
    # The soak test of the Phase 2 plan: about 5 seconds for 1,000 whole games.
    for seed in range(SOAK_GAMES):
        match: Match = new_match(seed)
        play_game(match, random.Random(seed))
        assert match.winner_name is not None, seed
