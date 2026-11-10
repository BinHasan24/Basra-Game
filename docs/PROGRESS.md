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

In Claude's environment: `ruff format .`, `ruff check .`, `mypy src` and `pytest` all pass.

### Known limitations

- Claude's environment has Python 3.13, not 3.14, so the checks above ran on 3.13.
  The code uses nothing that differs between the two, but the checks should be run
  once on 3.14.
- pytest-cov is not installed in Claude's environment, so `pytest --cov=basra` could not
  run there. Coverage was measured roughly with Python's built-in line monitoring instead:
  about 98% for `core/` and 94% for the whole package (`__main__.py` has no test).
  Run `pytest --cov=basra` locally for the real figure.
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
