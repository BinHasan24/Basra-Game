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
- **The match flow** (`play/match.py`): the hand-over between turns, the turn, the hand scores
  and the winner, without pygame (DECISIONS.md, entry 17).
- **The window** (`gui/app.py`, `gui/screens.py`): `python -m basra` opens it, full screen
  (F11 switches). Pointing at a card lifts it and shows what it would take, each group in its
  own colour; one click plays it. Keys: 1 to 4, arrows, Enter, Escape, N for card names.
- **The hand-over** (`gui/handover.py`): the hands change places face down, then the next
  player turns theirs over (DECISIONS.md, entry 18). It replaced a covering panel.

### Checks

All four checks pass on Python 3.14.6 (24 Nov): 939 tests, 99 % coverage in total, 100 % for
`play/`. A soak test plays 1,000 random games to the end through `Match` (about 4 s) and checks
after every hand that all 52 cards reached the players' piles. Drawing a turn takes 1.4 ms
(p50) and 1.8 ms (p95) at 1920 x 1080; the first frame takes about 0.4 s while the tray, the
fonts and the cards are prepared.

### Known limitations

- At this milestone a played card jumped to its place; the release adds its movement.
- Run on Windows by hand (24 Nov); macOS only through CI, once the branch is pushed.

### Be ready to explain

- Why `Match` sits between the engine and the window, and how one click becomes
  `select` → `play_selected` → `BasraGame.play_card` (ARCHITECTURE.md, `play/`).
- How the cover keeps a hand private, and the test that proves it: two different deals give
  identical cover pictures.
- Why the painters are rebuilt only when the window size changes (they keep pictures made
  for one size), and why text is rendered at its real size instead of stretched.
- What the LGPL asks of us for the card pictures, and where each condition is met (ASSETS.md).

## Phase 3: computer players and the start screen

### What was done

- **Three bots** (`bots/`): Easy, Medium and Hard behind `BasraBot`, made by `make_bot`
  (DECISIONS.md, entries 20 and 21). Every card a bot returns is checked by `Match`.
- **The start screen** (`gui/menu.py`, `play/setup.py`): names, Person or Computer and its
  level, the points to win (51, 101, 151, 201 or any number from 1 to 1,000), and the
  settings. The game opens on it and comes back to it after the winner.
- **Points to win** are the players' choice, 101 by default (DECISIONS.md, entry 19).

### Checks

All four checks passed at the end of the phase (24 Nov): 1,077 tests, 99 % coverage. Over 200
games each, seats swapped: Medium beat Easy 80 %, Hard beat Medium 70 % and Easy 88 %.

### Be ready to explain

- The Strategy and Factory patterns in `bots/`, and why a level is a class, not a number.
- How `HardBot` estimates the opponent's best reply from the cards it has not seen.
- Why `Match` checks a bot's card, and what happens when a bot raises an error.

## Phase 4: AI opponent

### What was done

- **The AI player** (`bots/ai.py`, `bots/ai_prompt.py`, `bots/ai_client.py`): it sends the
  position to a language model and plays the card it names; the Hard computer stands in when
  that fails (DECISIONS.md, entries 22, 23 and 25). The settings and the key come from
  environment variables (README.md, "Player vs AI").
- **The start screen** has an AI choice for each seat and says which model it will ask.
- **The window keeps drawing while a bot chooses** (`play/thinking.py`, DECISIONS.md,
  entry 24).

### Checks

All four checks pass (24 Nov): 1,147 tests, 99 % coverage, 100 % for the three AI modules.
No test reaches the internet. An end-to-end run of the real window against a small fake
provider on this computer, which answered after 1.5 s each time: 4 requests, 4 AI moves,
297 frames drawn meanwhile, the longest 22 ms.

### Known limitations

- Tried afterwards on Windows with a real provider: GigaChat 3.5 on Cloud.ru, whose log
  showed five accepted AI moves (README.md, "Player vs AI", has the settings).
- The model's reason is only written to the log (`--log DEBUG`), not shown on screen.

### Be ready to explain

- Why the bot depends on `LlmClient` and not on a provider, and how the tests use that.
- Why the model is told each card's capture instead of working it out.
- Why the bot runs on a worker thread, and why no locks are needed.
- Where the key is read, and why it can never reach the log, the screen or Git.

## Release: external bots (phase 5) and polish (phase 6)

### What was done

- **External bots** (`bots/external.py`, `examples/first_card.py`): `--bot-file` loads someone
  else's `BasraBot`, offered as External on the start screen (DECISIONS.md, entry 26).
- **Pause** (`play/panels.py`, `play/clock.py`, `gui/controls.py`): Pause or P stops the game
  clock; Resume, Restart and Main menu (both asked first), How to play, Options, Quit
  (entries 27 and 28).
- **History** (`play/history.py`): finished matches saved once in a per-user SQLite file and
  paged on the start screen (entry 29).
- **Movement** (`gui/effects.py`): the deal, and each played card flying to the table and on to
  its player's pile with what it takes; a ring for a basra (entry 30).
- **Options**: three tray finishes (`gui/tray.py`) and optional sounds (`gui/audio.py`,
  entry 31).
- **AI log**: `--log DEBUG` also shows how long the model took for each card.
- `Setup-Windows.cmd` installs the game with one double-click.

### Checks

All four checks pass on Python 3.14.6 (30 Nov): 1,290 tests, 99 % coverage, 100 % for each new
module except `bots/external.py` (95 %). Every commit of the release passes them on its own.
The same scenes drawn by the first version of these features and by this one are identical,
pixel for pixel (36 pictures), and a scorebook written by the first version is read unchanged.

### Known limitations

- The Durak tournament bot is not written yet: it is the rest of phase 5.
- Options last until the game is closed; they are not saved.
- How to play is a short rules panel, not an interactive tutorial.
- Matches played in the terminal (`--console`) are not saved to the scorebook.

### Be ready to explain

- Why a loaded bot is a class and not an instance, and why only `--bot-file` loads one.
- How one `PausableClock` stops the thinking time and every movement together, and why an
  answer that arrives during a pause cannot play into a restarted match.
- Why panels and buttons are enums, and how one list of rectangles serves drawing and clicking.
- How a match is saved once (its id and `INSERT OR IGNORE`), and why the tests never touch the
  player's scorebook (the path is passed in).
- Why no movement can show a card of a hand, and the test that proves it.
