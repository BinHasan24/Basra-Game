# Progress

One section per phase: what was done, known limitations and possible improvements.

## Phase 1: core game logic (MVP)

**Done when:** a full game to 101 points runs in code and tests, with no GUI: deal,
captures, basra, end of hand, scoring.

### What was done

- The game engine in `src/basra/core/`: cards and deck, capture rules, scoring, the
  game itself, and the `PlayerView` that interfaces receive. See `ARCHITECTURE.md`.
- All rule numbers named in `core/constants.py`.
- The search for the largest capture, with the tie-breaks agreed for equal captures,
  explained in the docstring of `capture.py` together with its complexity.
- Game events logged at INFO: deals, every card played, captures, basras, the last table
  cards, hand scores and the winner. `python -m basra --log INFO` shows them.
- A text version for two players (`python -m basra`), kept as a developer tool.
- 442 tests. Every rule and example in the README has a test. A brute-force reference
  checks the capture search on 300 random tables, and 30 random games are played to
  101 points while checking that no card is ever lost.
- Tools set up in `pyproject.toml`: ruff (strict rule set), mypy (strict), pytest and
  pytest-cov.
- Rule choices agreed during the review and written into the README: tie-breaks between
  equal captures, when the 7♦ makes a basra, and the growing carried bonus.

### Checks

All four checks pass on Python 3.14.6 (measured on 24 Nov): 442 tests, coverage 99% for
`core/`, 94% for `console/`, 95% in total.

### Known limitations

- `__main__.py` has no test (0% coverage).
- In the text version both players see the screen, so hands are not hidden between
  turns. Hidden hands come with the GUI in phase 2.

### Possible improvements

- The capture search is exponential in the worst case. Real tables take at most about
  1.5 ms, but a contrived table of 14 small cards takes about 50 ms.
- `__main__.py` could get a small test that runs it with fixed input.

### Be ready to explain

- How `find_capture` works for a number card: the oldest-card search, the memo, the
  tie-breaks, and why a greedy choice would be wrong (DECISIONS.md, entry 2).
- Why interfaces get a `PlayerView` and never the `Player` objects.
- Why the engine is passive, and how `play_card` → `TurnResult` drives a whole game.
- Why the rules are functions and not classes, and where the Strategy pattern will be used.
- How `StackedRandom` lets a test set up an exact deal.

## Phase 2: GUI and Player vs Player (in progress)

### What was done

- **The playing screen** (`gui/table_painter.py`): the copper tray, the table, the hand, the
  opponent's face-down cards, the capture preview ("Ten of Diamonds takes 2 + 8 and 10") with
  brass rings on the cards it takes, the last move and the scores. It scales to any window.
- **Real card pictures** (`gui/cards.py`, `tools/render_cards.py`): Chris Aguilar's deck with an
  ivory body, rounded corners and a light ageing, chosen on 24 Nov from samples
  (DECISIONS.md, entry 16). The tray was made 15 % darker so the cards stand out.
- **The match flow** (`play/match.py`): the cover between turns, the turn, the hand scores and
  the winner, without pygame (DECISIONS.md, entry 17).
- **The window** (`gui/app.py`, `gui/screens.py`): `python -m basra` now opens it. Mouse:
  click a card to preview, click again to play. Keys: 1 to 4, arrows, Enter, Escape, N for
  card names, Space to go on. A new game starts after the winner.

### Checks

All four checks pass on Python 3.14.6 (24 Nov): 937 tests, 97 % coverage in total, 100 % for
`play/`. A soak test plays 1,000 random games to the end through `Match` (about 4 s) and checks
after every hand that all 52 cards reached the players' piles. Drawing a turn takes 1.4 ms
(p50) and 1.8 ms (p95) at 1920 x 1080; the first frame takes about 0.4 s while the tray, the
fonts and the cards are prepared.

### Known limitations

- No animation yet: a played card jumps to its place (slice 3).
- No start menu: names and options come from the command line. The choice between human,
  computer and AI players comes with the bots in phase 3.
- Not yet run on Windows or macOS by hand; CI runs the tests there once the branch is pushed.
- `__main__.py` still has no test.

### Be ready to explain

- Why `Match` sits between the engine and the window, and how one click becomes
  `select` → `play_selected` → `BasraGame.play_card` (ARCHITECTURE.md, `play/`).
- How the cover keeps a hand private, and the test that proves it: two different deals give
  identical cover pictures.
- Why the painters are rebuilt only when the window size changes (they keep pictures made
  for one size), and why text is rendered at its real size instead of stretched.
- What the LGPL asks of us for the card pictures, and where each condition is met (ASSETS.md).
