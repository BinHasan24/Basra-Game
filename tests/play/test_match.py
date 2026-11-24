"""Tests for the flow of a match on one shared screen."""

from __future__ import annotations

import random

import pytest

from basra.bots.base import BasraBot
from basra.bots.factory import Level, make_bot
from basra.core.capture import Capture
from basra.core.cards import Card, full_deck
from basra.core.constants import CARDS_PER_DEAL, ROUNDS_PER_HAND
from basra.core.game import BasraGame, TurnResult
from basra.core.scoring import HandResult
from basra.core.view import PlayerView
from basra.play.match import Match, Stage
from helpers import new_match, play_until

DECK_SIZE: int = 52
TURNS_PER_HAND: int = 2 * CARDS_PER_DEAL * ROUNDS_PER_HAND
MAX_HANDS: int = 40
"""Far more hands than a game to 101 ever takes; reaching it means the flow is stuck."""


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


class RecordingBot(BasraBot):
    """Plays its first card and remembers what it was told."""

    def __init__(self) -> None:
        self.turns_seen: int = 0
        self.new_hands: int = 0

    def get_name(self) -> str:
        """Return a name for the logs."""
        return "Recorder"

    def choose_card(self, view: PlayerView) -> Card:
        """Play the first card."""
        return view.hand[0]

    def observe_turn(self, seat: int, capture: Capture) -> None:
        """Count the turns."""
        self.turns_seen += 1

    def observe_new_hand(self) -> None:
        """Count the hands."""
        self.new_hands += 1


class BrokenBot(RecordingBot):
    """Fails in one of two ways."""

    def __init__(self, raises: bool) -> None:
        super().__init__()
        self.raises: bool = raises

    def choose_card(self, view: PlayerView) -> Card:
        """Raise an error, or answer with a card it does not hold."""
        if self.raises:
            raise RuntimeError("broken")
        return next(card for card in full_deck() if card not in view.hand)


def person_against(bot: BasraBot, bot_seat: int = 1, seed: int = 1) -> Match:
    bots: list[BasraBot | None] = [None, None]
    bots[bot_seat] = bot
    return Match(BasraGame(("Hussein", "Computer"), rng=random.Random(seed)), bots)


def stage_of(match: Match) -> Stage:
    """The stage, read fresh after an action."""
    return match.stage


def test_against_a_bot_there_is_no_cover_and_the_turns_alternate() -> None:
    match: Match = person_against(RecordingBot(), bot_seat=0)  # seat 1 plays first
    assert stage_of(match) is Stage.TURN
    match.select(0)
    match.play_selected()
    assert stage_of(match) is Stage.BOT_TURN
    assert match.play_bot_turn() is not None
    assert stage_of(match) is Stage.TURN


def test_the_screen_always_shows_the_persons_hand() -> None:
    match: Match = person_against(RecordingBot(), bot_seat=1)
    assert match.screen_seat == 0
    assert match.screen_view.seat == 0
    assert match.is_bot(1)
    assert not match.is_bot(0)


def test_a_bot_turn_cannot_be_forced_on_a_person() -> None:
    match: Match = person_against(RecordingBot(), bot_seat=0)
    assert match.play_bot_turn() is None


def test_bots_hear_every_turn_and_every_new_hand() -> None:
    bot: RecordingBot = RecordingBot()
    match: Match = person_against(bot)
    play_until(match, Stage.HAND_OVER, random.Random(2))
    assert bot.turns_seen == TURNS_PER_HAND
    match.confirm()
    assert bot.new_hands == 1


@pytest.mark.parametrize("raises", [True, False])
def test_a_broken_bot_plays_its_first_card_and_the_game_goes_on(
    raises: bool, caplog: pytest.LogCaptureFixture
) -> None:
    match: Match = person_against(BrokenBot(raises), bot_seat=0)
    match.select(0)
    match.play_selected()
    first: Card = match.view.hand[0]
    result: TurnResult | None = match.play_bot_turn()
    assert result is not None
    assert result.capture.card == first
    assert "plays its first card" in caplog.text


def test_two_bots_play_a_whole_game_through_the_match() -> None:
    rng: random.Random = random.Random(9)
    bots: list[BasraBot | None] = [make_bot(Level.HARD, rng), make_bot(Level.EASY, rng)]
    match: Match = Match(BasraGame(("Hard", "Easy"), rng=random.Random(9)), bots)
    assert match.screen_seat == 0
    for _ in range(5000):
        if match.stage is Stage.GAME_OVER:
            break
        if match.stage is Stage.BOT_TURN:
            match.play_bot_turn()
        else:
            match.confirm()
    assert match.winner_name in ("Hard", "Easy")


def test_a_match_needs_one_entry_per_seat() -> None:
    with pytest.raises(ValueError, match="each of the two seats"):
        Match(BasraGame(), [None])


def test_a_bot_choice_changes_nothing_until_it_is_played() -> None:
    match: Match = person_against(RecordingBot(), bot_seat=0)
    assert match.bot_choice() is None  # the person's turn
    match.select(0)
    match.play_selected()
    hand: tuple[Card, ...] = match.view.hand
    choice: Card | None = match.bot_choice()
    assert choice == hand[0]
    assert stage_of(match) is Stage.BOT_TURN
    assert match.view.hand == hand
    result: TurnResult | None = match.play_bot_card(hand[0])
    assert result is not None
    assert stage_of(match) is Stage.TURN


def test_a_bot_card_no_longer_in_the_hand_plays_the_first_card(
    caplog: pytest.LogCaptureFixture,
) -> None:
    match: Match = person_against(RecordingBot(), bot_seat=0)
    assert match.play_bot_card(match.view.hand[0]) is None  # the person's turn
    match.select(0)
    match.play_selected()
    first: Card = match.view.hand[0]
    stranger: Card = next(card for card in full_deck() if card not in match.view.hand)
    result: TurnResult | None = match.play_bot_card(stranger)
    assert result is not None
    assert result.capture.card == first
    assert "not in the bot's hand" in caplog.text
