"""A text interface for two players at one terminal, kept as a developer tool.

It lets us play a whole game before the GUI exists and check the engine by hand.
It only reads the game's state and calls its public methods. It never prints
itself: the entry point passes in the functions that read and write a line.
"""

from __future__ import annotations

from collections.abc import Callable

from basra.core.capture import Capture, find_capture
from basra.core.cards import Card
from basra.core.constants import ROUNDS_PER_HAND
from basra.core.game import BasraGame, Phase, TurnResult
from basra.core.scoring import HandResult
from basra.core.view import PlayerView


class ConsoleApp:
    """Plays a game of Basra in the terminal.

    Args:
        game: The game to play.
        read: Function that shows a prompt and returns one line of input.
        write: Function that shows one line of output.
    """

    def __init__(
        self,
        game: BasraGame,
        read: Callable[[str], str],
        write: Callable[[str], None],
    ) -> None:
        self._game: BasraGame = game
        self._read: Callable[[str], str] = read
        self._write: Callable[[str], None] = write

    def run(self) -> None:
        """Play until the game is over."""
        while self._game.phase is not Phase.GAME_OVER:
            if self._game.phase is Phase.HAND_OVER:
                self._read("Press Enter to deal the next hand. ")
                self._game.start_next_hand()
            view: PlayerView = self._game.current_view()
            self._show_view(view)
            card: Card = self._ask_card(view)
            result: TurnResult = self._game.play_card(card)
            self._show_turn(result)
        winner_seat: int | None = self._game.winner_seat
        if winner_seat is not None:
            winner_name: str = self._game.player_names[winner_seat]
            self._write(f"\n{winner_name} wins the game, {self._scores_text()}.")

    def _show_view(self, view: PlayerView) -> None:
        """Show the table and the hand of the player whose turn it is."""
        self._write("")
        self._write(
            f"Hand {view.hand_number}, round {view.round_number}/{ROUNDS_PER_HAND}"
            f" | deck {view.deck_size} | {self._scores_text()}"
        )
        self._write(f"Table: {self._cards_text(view.table_cards) or '(empty)'}")
        self._write(f"{self._game.player_names[view.seat]}, your hand:")
        for number, card in enumerate(view.hand, start=1):
            preview: Capture = find_capture(card, view.table_cards)
            hint: str = ""
            if preview.captures_anything:
                hint = f"  -> takes {self._cards_text(preview.captured)}"
                if preview.is_basra:
                    hint += "  BASRA!"
            self._write(f"  {number}. {card}{hint}")

    def _ask_card(self, view: PlayerView) -> Card:
        """Ask the player for a card until they give a valid number."""
        cards: tuple[Card, ...] = view.hand
        while True:
            answer: str = self._read(f"Play which card (1-{len(cards)})? ").strip()
            if answer.isdigit() and 1 <= int(answer) <= len(cards):
                return cards[int(answer) - 1]
            self._write("Please type the number of a card in your hand.")

    def _show_turn(self, result: TurnResult) -> None:
        """Print what the last card did."""
        name: str = self._game.player_names[result.seat]
        capture: Capture = result.capture
        if capture.captures_anything:
            line: str = (
                f"{name} plays {capture.card} and takes {self._cards_text(capture.captured)}"
            )
            if capture.is_basra:
                line += " - BASRA!"
        else:
            line = f"{name} plays {capture.card} to the table"
        self._write(line)
        if result.new_round_dealt:
            self._write("New cards are dealt.")
        if result.hand_result is not None:
            if result.leftover_seat is not None:
                receiver: str = self._game.player_names[result.leftover_seat]
                self._write(f"{receiver} gets the last cards: {self._cards_text(result.leftover)}")
            self._show_hand_result(result.hand_result)

    def _show_hand_result(self, result: HandResult) -> None:
        """Print the score breakdown of a finished hand."""
        self._write("\n--- End of the hand ---")
        for name, score in zip(self._game.player_names, result.scores, strict=True):
            self._write(
                f"{name}: {score.card_count} cards, card points {score.card_points},"
                f" basras {score.basra_count} ({score.basra_points}),"
                f" most cards {score.most_cards_points} -> {score.total} this hand"
            )
        if result.carried_bonus:
            self._write(
                f"Tied on cards: {result.carried_bonus} points carry over to the next hand."
            )
        self._write(f"Game score: {self._scores_text()}")

    def _scores_text(self) -> str:
        """Both players' scores as one short line."""
        return ", ".join(
            f"{name} {score}"
            for name, score in zip(self._game.player_names, self._game.scores, strict=True)
        )

    @staticmethod
    def _cards_text(cards: tuple[Card, ...]) -> str:
        """Cards separated by spaces."""
        return " ".join(str(card) for card in cards)
