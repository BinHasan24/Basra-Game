"""Every number from the rules of Basra, in one place.

The values come from "Rules" in README.md. Keeping them here means a rule number is
written once, has a name that says what it is, and is easy to check against the README.
"""

PLAYER_COUNT: int = 2
"""Basra is played by two players in this version."""

CARDS_PER_DEAL: int = 4
"""Cards each player gets at every deal."""

TABLE_CARDS_AT_DEAL: int = 4
"""Cards dealt face up to the table at the start of a hand."""

ROUNDS_PER_HAND: int = 6
"""Deals per hand: (52 - 4 table cards) / (2 players x 4 cards) = 6."""

WINNING_SCORE: int = 101
"""The points to win unless the players choose others."""

MAX_WINNING_SCORE: int = 1000
"""The largest points to win the players may choose."""

BASRA_POINTS: int = 10
"""Points for each basra (a capture that clears the table)."""

MOST_CARDS_BONUS: int = 30
"""Points for capturing more cards than the other player in a hand."""

JACK_POINTS: int = 1
"""Points for each captured jack."""

ACE_POINTS: int = 1
"""Points for each captured ace."""

TWO_OF_CLUBS_POINTS: int = 2
"""Points for capturing the two of clubs."""

TEN_OF_DIAMONDS_POINTS: int = 3
"""Points for capturing the ten of diamonds."""

SEVEN_OF_DIAMONDS_BASRA_LIMIT: int = 10
"""The 7♦ makes a basra only if the table's number cards add up to this or less."""
