"""The words the AI player sends to the language model, and the check of its answer.

The prompt text lives here, apart from the code that sends it, so it can be read and
improved on its own (docs/CODING_STANDARDS.md). The rules in ``SYSTEM_PROMPT`` repeat
"Rules" in README.md in short; every number in them comes from ``core.constants``.

The model is not asked to work out captures. For each card in its hand the prompt says
what ``core.find_capture`` returns, so the model only weighs the choices, and a rule can
never be applied differently from the game itself.

The answer must be one JSON object: ``{"card": "10D", "reason": "..."}``. ``parse_reply``
accepts it only if the card is in the hand; anything else raises ``ReplyError``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from basra.bots.judgement import table_after
from basra.core.capture import Capture, find_capture
from basra.core.cards import Card
from basra.core.constants import (
    ACE_POINTS,
    BASRA_POINTS,
    JACK_POINTS,
    MOST_CARDS_BONUS,
    ROUNDS_PER_HAND,
    SEVEN_OF_DIAMONDS_BASRA_LIMIT,
    TEN_OF_DIAMONDS_POINTS,
    TWO_OF_CLUBS_POINTS,
)
from basra.core.scoring import cards_points
from basra.core.view import PlayerView

REASON_LENGTH: int = 160
"""The longest reason kept from an answer; it is only written to the log."""

SYSTEM_PROMPT: str = f"""\
You are a player in Basra, a two-player Arab card game. Each turn you choose one card \
from your hand to play.

Rules:
- A card captures every table card of its rank. An ace to 10 (ace counts 1) also \
captures groups of number cards that add up to its value. A capturing card always takes \
as many cards as it can.
- A queen captures only queens, a king only kings.
- A jack captures the whole table. It is never a basra.
- The seven of diamonds captures the whole table. It is a basra only if every table card \
is a number card and they add up to {SEVEN_OF_DIAMONDS_BASRA_LIMIT} or less.
- A card that captures nothing stays on the table, where the opponent may capture it.
- Clearing the table is a basra, worth {BASRA_POINTS} points.
- When the hand ends, the cards left on the table go to the last player who captured.
- Points at the end of each hand: most cards {MOST_CARDS_BONUS}, each ace {ACE_POINTS}, \
each jack {JACK_POINTS}, two of clubs {TWO_OF_CLUBS_POINTS}, ten of diamonds \
{TEN_OF_DIAMONDS_POINTS}, each basra {BASRA_POINTS}.

Each turn you get the position and, for every card in your hand, what it would capture. \
Those captures are worked out by the game and are always right. Think about what the \
opponent can do with the table you leave.

Cards are written as rank and suit letter: A, 2-10, J, Q, K and S, H, D, C. \
For example 10D is the ten of diamonds and QS the queen of spades.

Answer with one JSON object and nothing else:
{{"card": "<a card from your hand>", "reason": "<one short sentence>"}}"""


class ReplyError(ValueError):
    """The model's answer does not name a card from the hand."""


@dataclass(frozen=True, slots=True)
class AiChoice:
    """A checked answer.

    Attributes:
        card: The card to play, from the hand.
        reason: The model's reason, shortened; for the log only.
    """

    card: Card
    reason: str


def card_code(card: Card) -> str:
    """Write a card as plain letters, e.g. ``"10D"``, which ``Card.parse`` reads back.

    Args:
        card: The card.

    Returns:
        The rank followed by the suit's first letter.
    """
    return f"{card.rank.value}{card.suit.name[0]}"


def _codes(cards: Iterable[Card]) -> str:
    """Cards as codes separated by spaces, or "none"."""
    return " ".join(card_code(card) for card in cards) or "none"


def describe_card(card: Card, table: Sequence[Card]) -> str:
    """Say what one card from the hand would do, as worked out by ``find_capture``.

    Args:
        card: A card from the hand.
        table: The table cards, oldest first.

    Returns:
        One line, e.g. ``"10H: captures 4S 6H. Your pile gains 3 cards worth 0 points.
        Table after: QD."``
    """
    capture: Capture = find_capture(card, table)
    after: str = _codes(table_after(capture, table))
    if not capture.captures_anything:
        return f"{card_code(card)}: captures nothing and stays on the table. Table after: {after}."
    taken: list[Card] = [card, *capture.captured]
    points: int = cards_points(taken) + (BASRA_POINTS if capture.is_basra else 0)
    basra: str = f" This is a basra ({BASRA_POINTS} points)." if capture.is_basra else ""
    worth: str = "1 point" if points == 1 else f"{points} points"
    return (
        f"{card_code(card)}: captures {_codes(capture.captured)}.{basra} Your pile gains "
        f"{len(taken)} cards worth {worth}. Table after: {after}."
    )


def describe_position(view: PlayerView, seen: Iterable[Card], winning_score: int) -> str:
    """Write this turn's question for the model.

    Args:
        view: What the AI player may see.
        seen: The cards already played or captured in this hand.
        winning_score: The points to win the game.

    Returns:
        The question: the scores, the table, what is known about the other cards, and
        what each card in the hand would capture.
    """
    mine: int = view.scores[view.seat]
    theirs: int = view.scores[1 - view.seat]
    lines: list[str] = [
        f"The game is played to {winning_score} points. Scores: you {mine}, opponent {theirs}.",
        f"Hand {view.hand_number}, round {view.round_number} of {ROUNDS_PER_HAND}.",
        f"Cards left in the deck: {view.deck_size}. "
        f"The opponent holds {view.opponent_card_count} cards.",
        f"Cards already played this hand: {_codes(sorted(seen, key=card_code))}.",
        f"Table, oldest first: {_codes(view.table_cards)}.",
        "Your hand, and what each card would do now:",
        *(f"- {describe_card(card, view.table_cards)}" for card in view.hand),
        "Which card do you play?",
    ]
    return "\n".join(lines)


_JSON_OBJECT: re.Pattern[str] = re.compile(r"\{.*\}", re.DOTALL)
"""From the first ``{`` to the last ``}``: models sometimes wrap the JSON in other text."""


def parse_reply(text: str, hand: Sequence[Card]) -> AiChoice:
    """Read the model's answer and check that it names a card from the hand.

    Args:
        text: The model's text.
        hand: The cards the AI player holds.

    Returns:
        The chosen card and the reason.

    Raises:
        ReplyError: If there is no JSON object, no ``"card"`` text, no such card, or the
            card is not in the hand.
    """
    found: re.Match[str] | None = _JSON_OBJECT.search(text)
    if found is None:
        raise ReplyError("the answer holds no JSON object")
    try:
        data: object = json.loads(found.group())
    except json.JSONDecodeError:
        raise ReplyError("the answer is not valid JSON") from None
    if not isinstance(data, dict) or not isinstance(data.get("card"), str):
        raise ReplyError('the answer has no "card" text')
    try:
        card: Card = Card.parse(data["card"])
    except ValueError:
        raise ReplyError(f"not a card: {data['card']!r}") from None
    if card not in hand:
        raise ReplyError(f"{card_code(card)} is not in the hand")
    reason: object = data.get("reason")
    return AiChoice(card, reason.strip()[:REASON_LENGTH] if isinstance(reason, str) else "")
