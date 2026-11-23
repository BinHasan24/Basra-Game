"""Capture rules: which table cards a played card takes, and whether it is a basra.

This module is the algorithmic heart of the game. The player only chooses a card;
``find_capture`` works out what it takes, following "Rules" and "Rule choices" in README.md:

- **Matching:** a card captures every table card of the same rank.
- **Adding up:** a number card (ace to 10) also captures groups of number cards
  that add up to its value.
- **Queen and king:** capture only cards of their own rank.
- **Jack:** captures every card on the table. Never a basra.
- **Seven of diamonds:** captures every card on the table. It is a basra only when
  every table card is a number card and they add up to 10 or less.
- A capture that clears the table is a **basra**.

The search for a number card
----------------------------
A number card must take **as many cards as it can**: the largest set of table cards
that splits into separate groups, each adding up to the card's value. A single matching
card is just a group of one, so matching needs no special case.

Ties are broken in this order (see "Rule choices" in README.md):

1. more cards;
2. more points (for example the 2♣ rather than another 2);
3. the oldest table cards: of the cards that only one of the two choices takes,
   the one that came to the table first decides.

The idea: look at the oldest remaining candidate card. Either it stays on the table,
or it is captured inside exactly one group that adds up to the value. Try both, solve
the rest of the table the same way, and keep the better result. The best result for
each set of remaining cards is remembered (memoisation), so no set is solved twice.

Complexity: with ``n`` candidate cards (number cards not above the played value)
there are at most ``2**n`` sets of remaining cards, and each lists at most ``2**(n-1)``
groups containing its oldest card, so the worst case is ``O(4**n)``. In practice
``n`` is small. Measured over 300 simulated games (about 130,000 searches), a search
took 0.005 ms on average and 1.5 ms at most. A contrived table of 14 small cards
takes about 50 ms.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from basra.core.cards import Card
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
        groups: The captured cards split the way the rules take them, so an interface
            can explain the capture. For a number card, each group matches the card or
            adds up to its value; for a queen or a king, each matching card is a group;
            for a jack or the 7♦, one group holds the whole table. Groups are ordered by
            their oldest card, and the cards in a group keep table order.
    """

    card: Card
    captured: tuple[Card, ...]
    is_basra: bool = False
    groups: tuple[tuple[Card, ...], ...] = ()

    @property
    def captures_anything(self) -> bool:
        """True if the played card takes at least one table card."""
        return bool(self.captured)


def find_capture(card: Card, table_cards: Sequence[Card]) -> Capture:
    """Find what playing ``card`` onto the table captures.

    Args:
        card: The card being played.
        table_cards: The cards lying face up on the table, oldest first.

    Returns:
        The capture. If ``captured`` is empty, the card stays on the table.
    """
    if not table_cards:
        return Capture(card, ())
    if card.is_jack:
        return _capture_with_jack(card, table_cards)
    if card.is_seven_of_diamonds:
        return _capture_with_seven_of_diamonds(card, table_cards)
    value: int | None = card.number_value
    if value is None:  # a queen or a king
        return _capture_by_rank(card, table_cards)
    return _capture_by_value(card, value, table_cards)


def _capture_with_jack(card: Card, table_cards: Sequence[Card]) -> Capture:
    """A jack sweeps the table but never makes a basra."""
    swept: tuple[Card, ...] = tuple(table_cards)
    return Capture(card, swept, is_basra=False, groups=(swept,))


def _capture_with_seven_of_diamonds(card: Card, table_cards: Sequence[Card]) -> Capture:
    """The 7♦ sweeps the table. Basra only if the table was small number cards."""
    has_only_numbers: bool = all(table_card.is_number for table_card in table_cards)
    total: int = sum(table_card.number_value or 0 for table_card in table_cards)
    is_basra: bool = has_only_numbers and total <= SEVEN_OF_DIAMONDS_BASRA_LIMIT
    swept: tuple[Card, ...] = tuple(table_cards)
    return Capture(card, swept, is_basra=is_basra, groups=(swept,))


def _capture_by_rank(card: Card, table_cards: Sequence[Card]) -> Capture:
    """A queen or a king captures only cards of its own rank."""
    captured: tuple[Card, ...] = tuple(
        table_card for table_card in table_cards if table_card.rank is card.rank
    )
    groups: tuple[tuple[Card, ...], ...] = tuple((matching,) for matching in captured)
    return Capture(card, captured, is_basra=_clears_table(captured, table_cards), groups=groups)


def _capture_by_value(card: Card, value: int, table_cards: Sequence[Card]) -> Capture:
    """A number card takes the best set of groups adding up to its value."""
    best: _Selection = _GroupSearch(table_cards, value).best_selection()
    captured: tuple[Card, ...] = tuple(
        table_card for position, table_card in enumerate(table_cards) if position in best.positions
    )
    groups: tuple[tuple[Card, ...], ...] = tuple(
        tuple(table_cards[position] for position in sorted(group))
        for group in sorted(best.groups, key=min)
    )
    return Capture(card, captured, is_basra=_clears_table(captured, table_cards), groups=groups)


def _clears_table(captured: Sequence[Card], table_cards: Sequence[Card]) -> bool:
    """True if the capture took every card on a non-empty table."""
    return bool(captured) and len(captured) == len(table_cards)


@dataclass(frozen=True, slots=True)
class _Selection:
    """Some table cards chosen for a capture, given by their positions on the table.

    Attributes:
        positions: Positions in the table, where a lower position is an older card.
        points: The card points of the chosen cards, used to break ties.
        groups: The same positions, split into the groups that were chosen.
    """

    positions: frozenset[int]
    points: int
    groups: tuple[frozenset[int], ...] = ()

    def with_group(self, group: frozenset[int], group_points: int) -> _Selection:
        """Return this selection with one more group added.

        Args:
            group: Table positions of the group, none of them already in this selection.
            group_points: The card points of the group.

        Returns:
            A new selection; this one is not changed.
        """
        return _Selection(self.positions | group, self.points + group_points, (*self.groups, group))

    def is_better_than(self, other: _Selection) -> bool:
        """Compare two selections using the tie-break order in the module docstring.

        Args:
            other: The selection to compare with.

        Returns:
            True if this selection should be captured rather than ``other``.
        """
        if len(self.positions) != len(other.positions):
            return len(self.positions) > len(other.positions)
        if self.points != other.points:
            return self.points > other.points
        taken_by_only_one: frozenset[int] = self.positions ^ other.positions
        if not taken_by_only_one:
            return False
        return min(taken_by_only_one) in self.positions


_NOTHING: _Selection = _Selection(frozenset(), 0)


class _GroupSearch:
    """Finds the best separate groups of table cards that each add up to one value.

    See the module docstring for the idea and its complexity.

    Args:
        table_cards: The cards on the table, oldest first.
        value: The value every group must add up to.
    """

    def __init__(self, table_cards: Sequence[Card], value: int) -> None:
        self._value: int = value
        self._values: dict[int, int] = {}
        self._points: dict[int, int] = {}
        for position, table_card in enumerate(table_cards):
            card_value: int | None = table_card.number_value
            if card_value is not None and card_value <= value:
                self._values[position] = card_value
                self._points[position] = card_points(table_card)
        self._best_by_remaining: dict[frozenset[int], _Selection] = {}

    def best_selection(self) -> _Selection:
        """Search all candidate cards.

        Returns:
            The best selection, or an empty one if no group adds up to the value.
        """
        return self._best_from(frozenset(self._values))

    def _best_from(self, remaining: frozenset[int]) -> _Selection:
        """Return the best selection that uses only the positions in ``remaining``."""
        if not remaining:
            return _NOTHING
        if remaining in self._best_by_remaining:
            return self._best_by_remaining[remaining]

        oldest: int = min(remaining)
        others: frozenset[int] = remaining - {oldest}
        # Either the oldest card stays on the table...
        best: _Selection = self._best_from(others)
        # ...or it is captured inside one group that adds up to the value.
        for group in self._groups_with(oldest, others):
            group_points: int = sum(self._points[position] for position in group)
            candidate: _Selection = self._best_from(others - group).with_group(group, group_points)
            if candidate.is_better_than(best):
                best = candidate

        self._best_by_remaining[remaining] = best
        return best

    def _groups_with(self, first: int, others: frozenset[int]) -> list[frozenset[int]]:
        """Return every group that contains ``first`` and adds up to the value."""
        still_needed: int = self._value - self._values[first]
        return [
            subset | {first} for subset in self._subsets_adding_up_to(sorted(others), still_needed)
        ]

    def _subsets_adding_up_to(self, positions: list[int], total: int) -> list[frozenset[int]]:
        """Return every subset of ``positions`` whose values add up exactly to ``total``."""
        if total == 0:
            return [frozenset()]
        subsets: list[frozenset[int]] = []
        for index, position in enumerate(positions):
            card_value: int = self._values[position]
            if card_value > total:
                continue
            for rest in self._subsets_adding_up_to(positions[index + 1 :], total - card_value):
                subsets.append(rest | {position})
        return subsets
