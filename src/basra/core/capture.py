"""Capture rules: which table cards a played card takes, and whether it is a basra.

The rules (see README):

- **Matching:** a card captures every table card of the same rank.
- **Adding up:** a number card (ace to 10) also captures groups of number cards
  that add up to its value.
- **Queen and king:** capture only cards of their own rank.
- **Jack:** captures every card on the table. Never a basra.
- **Seven of diamonds:** captures every card on the table. It is a basra only when
  the table held number cards adding up to 10 or less.
- A capturing card always takes **as many cards as it can**.

A basra means the capture cleared the whole table.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache

from basra.core.cards import Card, Rank
from basra.core.constants import SEVEN_OF_DIAMONDS_BASRA_LIMIT
from basra.core.scoring import card_points


@dataclass(frozen=True, slots=True)
class Capture:
    """The outcome of playing one card onto the table.

    Attributes:
        card: The card that was played.
        captured: The table cards it takes, in table order. Empty if it takes nothing,
            in which case the played card stays on the table.
        is_basra: True if the capture counts as a basra (worth 10 points).
    """

    card: Card
    captured: tuple[Card, ...]
    is_basra: bool = False

    @property
    def captures_anything(self) -> bool:
        """True if the played card takes at least one table card."""
        return bool(self.captured)


class CaptureRules:
    """Works out the capture for a card played onto a table.

    The class holds no state. It is a class so that a different rule variant can
    replace it by subclassing and overriding single methods.
    """

    def resolve(self, card: Card, table: Sequence[Card]) -> Capture:
        """Return the capture made by playing ``card`` onto ``table``.

        Args:
            card: The card being played.
            table: The cards lying face up on the table.

        Returns:
            The capture. If ``captured`` is empty, the card stays on the table.
        """
        if not table:
            return Capture(card, ())
        if card.is_jack:
            return self._resolve_jack(card, table)
        if card.is_seven_of_diamonds:
            return self._resolve_seven_of_diamonds(card, table)
        if card.rank in (Rank.QUEEN, Rank.KING):
            return self._resolve_face_card(card, table)
        return self._resolve_number_card(card, table)

    def _resolve_jack(self, card: Card, table: Sequence[Card]) -> Capture:
        """A jack sweeps the table but never makes a basra."""
        return Capture(card, tuple(table), is_basra=False)

    def _resolve_seven_of_diamonds(self, card: Card, table: Sequence[Card]) -> Capture:
        """The 7♦ sweeps the table. Basra only if the table was small number cards."""
        only_numbers: bool = all(table_card.is_number for table_card in table)
        total: int = sum(table_card.number_value or 0 for table_card in table)
        is_basra: bool = only_numbers and total <= SEVEN_OF_DIAMONDS_BASRA_LIMIT
        return Capture(card, tuple(table), is_basra=is_basra)

    def _resolve_face_card(self, card: Card, table: Sequence[Card]) -> Capture:
        """A queen or a king captures only cards of its own rank."""
        captured: tuple[Card, ...] = tuple(t for t in table if t.rank is card.rank)
        return Capture(card, captured, is_basra=self._clears(captured, table))

    def _resolve_number_card(self, card: Card, table: Sequence[Card]) -> Capture:
        """A number card captures the most cards it can by matching and adding up."""
        target: int = card.number_value or 0
        candidates: list[int] = [
            index
            for index, table_card in enumerate(table)
            if table_card.is_number and (table_card.number_value or 0) <= target
        ]
        values: tuple[int, ...] = tuple(table[i].number_value or 0 for i in candidates)
        weights: tuple[int, ...] = tuple(card_points(table[i]) for i in candidates)
        chosen: frozenset[int] = best_sum_groups(values, weights, target)
        taken: set[int] = {candidates[position] for position in chosen}
        captured: tuple[Card, ...] = tuple(t for i, t in enumerate(table) if i in taken)
        return Capture(card, captured, is_basra=self._clears(captured, table))

    @staticmethod
    def _clears(captured: Sequence[Card], table: Sequence[Card]) -> bool:
        """True if the capture took every card on a non-empty table."""
        return bool(captured) and len(captured) == len(table)


def best_sum_groups(
    values: tuple[int, ...],
    weights: tuple[int, ...],
    target: int,
) -> frozenset[int]:
    """Choose separate groups of values, each adding up to ``target``, covering the most items.

    A single value equal to ``target`` is a group of one, so matching cards are
    handled here too. When several choices cover the same number of items, the one
    with the higher total weight (card points) wins.

    Args:
        values: Positive values of the candidate cards.
        weights: Tie-break weight of each candidate (same length as ``values``).
        target: The value every group must add up to.

    Returns:
        The positions (indices into ``values``) of the chosen items.
    """
    if len(values) != len(weights):
        raise ValueError("values and weights must have the same length")
    count: int = len(values)

    def groups_with(first: int, available: int) -> list[int]:
        """All groups (as bit masks) that contain ``first`` plus items from ``available``."""
        found: list[int] = []

        def extend(start: int, remaining: int, mask: int) -> None:
            if remaining == 0:
                found.append(mask)
                return
            for index in range(start, count):
                bit: int = 1 << index
                if available & bit and values[index] <= remaining:
                    extend(index + 1, remaining - values[index], mask | bit)

        extend(first + 1, target - values[first], 1 << first)
        return found

    @cache
    def best(mask: int) -> tuple[int, int, int]:
        """Best (items, weight, chosen mask) using only the items in ``mask``."""
        if mask == 0:
            return (0, 0, 0)
        lowest: int = mask & -mask
        first: int = lowest.bit_length() - 1
        rest: int = mask & ~lowest
        result: tuple[int, int, int] = best(rest)
        for group in groups_with(first, rest):
            sub_items, sub_weight, sub_mask = best(mask & ~group)
            group_items: int = group.bit_count()
            group_weight: int = sum(weights[i] for i in range(count) if group >> i & 1)
            candidate: tuple[int, int, int] = (
                sub_items + group_items,
                sub_weight + group_weight,
                sub_mask | group,
            )
            if candidate[:2] > result[:2]:
                result = candidate
        return result

    chosen_mask: int = best((1 << count) - 1)[2]
    return frozenset(i for i in range(count) if chosen_mask >> i & 1)
