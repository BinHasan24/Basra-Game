# Coding standards

How code in this repository is planned, written, checked and documented. These standards
apply to every change, whoever or whatever tool writes it. Read this whole file before
working on the project.

## The project

**Basra** (باصرة), a two-player Arab card game, written in **Python 3.14**.
Course project for "Python Development Practice" at MIPT.
The course assignment is in the professor's repository: https://github.com/lajulienn/mipt-python-practice (`README.md`).

- **The game rules live in `README.md`, in "Rules" and "Rule choices in this version". They are the single source of truth.** Never invent or change a rule. If the code and the README disagree, or a rule is unclear, stop and ask the project owner.
- Game modes: Player vs Player on one computer (each player's cards are hidden while the other moves), Player vs Computer (3 difficulty levels), Player vs AI (a language model chooses the card).

## Goals

The project is judged on code quality, and on whether its author can explain any line of it, not only on whether the game works. **Readability always beats cleverness.**

Required by the course for any grade:

- Object-oriented design: meaningful classes, inheritance, encapsulation.
- Type hints for all functions, methods and variables.
- Docstrings for all public classes and methods.
- Clean architecture: logic, UI and data kept separate.
- A meaningful Git commit history.
- `README.md` with the game description, rules and launch instructions.
- `PROMPTS.md` documenting how AI was used.

For the higher grades: design patterns, a thoughtful module architecture, complete docstrings and logging; unit tests with pytest (coverage ≥ 50%); at least 3 bot strategies; CI with GitHub Actions and linters.

## Workflow (most important)

1. **Plan before code.** For every phase or feature, first propose the files to create or change, each class with a one-line responsibility, how they interact, and which tests will be written. Wait for the project owner's approval before writing code.
2. **One phase at a time.** Do not build anything from a later phase, and do not add features nobody asked for.
3. **Stay in scope.** Do not touch files unrelated to the current task. Do not rename or restructure existing code without explaining why first.
4. **Explain each step.** Write a short summary: what changed, why, and what the author should be ready to explain to the professor.
5. **Ask when unsure** instead of guessing.
6. **Keep `PROMPTS.md` current.** At the end of each phase, draft a short entry: a prompt from this phase that worked well or badly, and why. The project owner edits it.

## Roadmap

| # | Phase | Done when |
|---|---|---|
| 1 | Core game logic (MVP) | A full game to 101 points runs in code and tests, with no GUI: deal, captures, basra, end of hand, scoring |
| 2 | GUI and Player vs Player | Two people can play a full game in the GUI; hands are hidden between turns |
| 3 | Algorithmic bots | Player vs Computer with 3 difficulty levels; `PROMPTS.md` filled in |
| 4 | AI opponent | Player vs AI works; the player chooses between computer and AI |
| 5 | Durak bot and external bots | The Durak bot passes the course runner; Basra can load bots from other `.py` files |
| 6 | Polish | Sound, tray designs, tutorial, final docs, full review against this file (CI runs from phase 2) |

**Current phase: 5.** External bots are done; the Durak bot is next. Phases 1 to 4 and part
of phase 6 (sound, tray designs, movement, CI) are done. Final submission: December 10.

## Architecture

```
basra-game/
├── README.md, PROMPTS.md, pyproject.toml, .gitignore
├── docs/                  ARCHITECTURE.md, CODING_STANDARDS.md, DECISIONS.md, PROGRESS.md
├── src/basra/
│   ├── __main__.py        entry point: python -m basra
│   ├── core/              game logic only
│   ├── bots/              computer and AI opponents
│   ├── gui/               drawing and input only
│   └── assets/            card images and other static files
├── tests/                 mirrors src/basra/
└── (Durak bot folder)     course tournament bot, independent of basra; layout decided in phase 5
```

### `core/`: the game engine

- Imports nothing from `gui/` or `bots/`. No network, no file access, no `print`. Its tests run without a screen.
- Suggested modules: `cards.py` (`Suit` and `Rank` enums, frozen `Card`, `Deck`), `capture.py` (finds what a played card captures), `scoring.py` (end-of-hand points and the carry-over rule), `view.py` (`PlayerView`), `game.py` (`BasraGame`: deal, turns, rounds, hands, winner), `constants.py`.
- **`PlayerView`** is a frozen snapshot of what one player is allowed to see: their own hand, the table, scores, deck size and the opponent's card count, never the opponent's hand. Bots and the GUI only ever receive a `PlayerView`, never the internal game state.
- **The engine is passive.** It never calls players or waits for input. It exposes whose turn it is, the current `PlayerView`, and `play_card(card)`, which applies the move and returns a result (captured cards, whether it was a basra). A small controller drives the turns: it asks a bot for its card or waits for a click in the GUI. That way the GUI, the bots and the tests all use the same engine.
- **The player only chooses a card. The engine computes the capture**, always the largest one, as the README's "Rule choices" say. `capture.py` is the algorithmic heart of the project: explain the algorithm and its complexity in its docstring, and test every example from the README's rules.
- Every rule number is a named constant in `core/constants.py`: `CARDS_PER_DEAL = 4`, `WINNING_SCORE = 101`, `BASRA_POINTS = 10`, and so on.
- Never use the global `random` module. Pass in a `random.Random` instance, so tests can use a fixed seed and games are reproducible.

### `bots/`: opponents

- `bots/base.py` defines the abstract class `BasraBot`, in the style of the course's `DurakBot`: `get_name() -> str` and `choose_card(view: PlayerView) -> Card`.
- Each strategy is a subclass in its own file (Strategy pattern). One factory maps a difficulty level to a bot class, in one place.
- Bots use `core/capture.py` to evaluate their options. They never reimplement game rules.
- The controller checks every card a bot returns. An invalid card or an exception from a bot must not crash the game: log it and play a fallback card.
- AI opponent (phase 4): the API key comes from an environment variable and never appears in code or in Git. The prompt text lives in its own module. The reply is validated, and on an invalid reply, error or timeout the bot falls back to an algorithmic bot and logs a warning. The language-model client sits behind a small interface, so tests use a fake client and never the network.
- External bots (phase 5): a loader imports a `BasraBot` subclass from a `.py` file, like `load_bot_from_file` in the course's `durak_bot/runner.py`.

### `gui/`

- The framework is **pygame-ce** (chosen at the start of phase 2; see `docs/DECISIONS.md`).
  Never install `pygame` next to it: both use the import name `pygame`.
- The GUI reads a `PlayerView` and calls the controller. No game rules in GUI code.

### Durak tournament bot (phase 5)

- Inherits `DurakBot` from the course's `durak_bot` module and is tested with `python -m durak_bot.runner`. Never modify the course's code.
- Kept separate from `basra`: neither imports the other.
- The course template names the folder `durak_bot/`, which clashes with the course package of the same name. Agree on the layout with the project owner before creating it.

## Code style

### Naming

- PEP 8: `snake_case` for functions, variables and modules; `PascalCase` for classes; `UPPER_SNAKE_CASE` for constants. A leading underscore for internal methods and attributes.
- Names say what something is or does: `table_cards`, not `tc`; `find_capture()`, not `fc()`. No abbreviations; single letters only for short loop indexes.
- Booleans read as yes/no questions: `is_basra`, `has_cards_left`, `can_capture`.
- Use the game's own words from the README (hand, table, capture, basra, deal, round, pile), and always the same word for the same idea.

### Types

- Annotate every function signature, every attribute, every module constant, and every local variable whose type is not obvious from its value (e.g. `captured_cards: list[Card] = []`).
- Modern syntax: `list[Card]`, `Card | None`. Enums for fixed sets of values, frozen dataclasses for values such as `Card`, `PlayerView` and move results.
- The code passes `mypy --strict`.

### Functions and classes

- A function does one thing. Aim for under ~30 lines and at most 4 parameters. Prefer early returns over deep nesting.
- A class has one responsibility. Keep its data private and expose behaviour through methods.
- Prefer composition over inheritance. Use inheritance for real "is-a" relationships, such as every bot being a `BasraBot`.
- Use a design pattern only when it solves a real problem here, and record it by name in `docs/DECISIONS.md`. No abstractions "for later".
- No duplicated logic, no god classes, no clever one-liners.

### Docstrings and comments

- Every module starts with a docstring: what the module is responsible for and why it exists.
- Google style, as in the course code: a summary line, then `Args:`, `Returns:`, `Raises:` where they apply. Required for every public class, method and function; private ones get at least one line.
- Comments explain *why*, not *what*. Algorithms get a short explanation of the idea and its complexity.
- No commented-out code, no leftover `print`, no TODO without a reason.

### Logging

- One logger per module: `logger = logging.getLogger(__name__)`. Never `print` outside the entry point.
- INFO for game events (deal, capture, basra, hand score), DEBUG for bot reasoning, WARNING for fallbacks and recoverable errors.
- Logging is configured once, in `__main__.py`.

## Tooling: quality is checked by tools, not promised

- `pyproject.toml` lists every dependency (the course requires this) and configures ruff, mypy (strict) and pytest with pytest-cov.
- **A step is done only when all four checks pass:** `ruff format .`, `ruff check .`, `mypy src`, `pytest --cov=basra`. If a tool is missing, say so; never skip a check silently.
- Tests: every rule and example in the README has a test; bots always return a card from their hand; test names describe behaviour (`test_jack_on_empty_table_stays_on_table`); no test uses the network. Aim for at least 80% coverage on `core/` (the course minimum is 50% overall).
- In phase 6, GitHub Actions runs the same four commands on every push.

## Documentation (update in every phase)

- `README.md`: keep "How to run" accurate.
- `docs/ARCHITECTURE.md`: every folder and module, its role, and how the main classes interact.
- `docs/DECISIONS.md`: one short entry per design decision: what was chosen, the alternatives, and why.
- `docs/PROGRESS.md`: one section per phase: what was done, known limitations, possible improvements. Used to prepare each meeting with the professor.
- `PROMPTS.md`, with the sections the course asks for: tools used, 3–5 successful prompts and why they worked, 2–3 failed prompts and how they were fixed, conclusions, and roughly what share of the code AI wrote.

## Git

- Each phase is built on its own branch (`phase-2-gui`, ...) and merged into `main` through a
  pull request once CI passes (tried from phase 2; reviewed after the first merge).
- One commit per logical change, with an imperative English message: `Add capture finder for number cards`. Never mix unrelated changes in one commit.
- Commit messages contain no `Co-Authored-By` or other tool lines. How AI was used is documented in `PROMPTS.md` instead.
- Never commit secrets or `.env` files, `__pycache__`, virtual environments, IDE settings or coverage output. Keep `.gitignore` up to date.

## Checklist before a step is done

- [ ] `ruff format`, `ruff check`, `mypy src` and `pytest` all pass.
- [ ] Every new module has a docstring; every public class and function has a Google-style docstring; type hints are complete.
- [ ] Names are clear; no magic numbers; no duplicated logic; no `print`.
- [ ] `core/` imports nothing from `gui/` or `bots/`.
- [ ] README, ARCHITECTURE, DECISIONS and PROGRESS are updated where something changed.
- [ ] A short summary of the step is written, and at the end of a phase a `PROMPTS.md` entry is drafted.
