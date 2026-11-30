# Design decisions

One short entry per decision: what we chose, the alternatives, and why.
Newest decisions are added at the end.

## Phase 1: core game logic

### 1. The player chooses a card; the engine computes the capture

- **Chosen:** `play_card(card)` takes only a card. `find_capture()` decides what it takes.
- **Alternative:** let the player pick which groups to capture.
- **Why:** "Rule choices" in the README say a capturing card always takes as many cards
  as it can and the game finds the capture. It also keeps the GUI and the bots simple:
  they never deal with capture rules.

### 2. The largest capture is found by a memoised search on the oldest card

- **Chosen:** `_GroupSearch` in `capture.py`. For the oldest remaining candidate card it
  tries both options, leaving it on the table or capturing it inside one group that adds
  up to the value, solves the rest the same way, and remembers each result.
- **Alternatives:** a greedy choice (take the first group found), or listing every
  combination of groups.
- **Why:** greedy is wrong. A 6 played on `A 2 3 3 4 2` can take five cards (A+2+3 and
  2+4), but taking 3+3 first leaves only four. Listing every combination is correct but
  much slower; the tests use it as a slow, obvious reference to check the search.
  The search is correct, short enough to explain, and fast: 0.005 ms on average and
  1.5 ms at most over about 130,000 searches in simulated games.

### 3. Equal captures: more points first, then the oldest table cards

- **Chosen:** among captures with the same number of cards, take the one worth more
  points; if still equal, the one that contains the oldest card that only one of them takes.
- **Alternatives:** let the player choose; or keep whichever the search happens to find first.
- **Why:** agreed with Hussein and written into the README. Letting the player choose
  contradicts "the game finds this capture for you". Leaving it to the search order gave
  a result nobody could explain or test. Example: a 7♠ on `A♥ 2♠ 3♣ 3♦ 4♠` takes
  `A♥ 2♠ 4♠`, because the 2♠ is older than the 3s.

### 4. When the 7♦ makes a basra

- **Chosen:** only when every table card is a number card and they add up to 10 or less.
- **Alternative:** count only the number cards and ignore jacks, queens and kings.
- **Why:** the plainest reading of "the table held number cards adding up to 10 or less".
  Agreed and written into the README.

### 5. The carried most-cards bonus keeps growing

- **Chosen:** each 26–26 tie adds another 30: 60 after one tie, 90 after two.
- **Alternative:** stop at 60.
- **Why:** the plainest reading of "they carry over". Agreed and written into the README.

### 6. No rule for a hand without any capture

- **Chosen:** no rule in the README; a comment in `BasraGame._give_table_to_last_capturer`.
- **Why:** it cannot happen. Jacks never stay on the first table, so all four reach the
  players' hands. The table cannot become empty before a capture, so the first jack played
  lands on cards and captures them.

### 7. Rules are functions, not stateless classes

- **Chosen:** `find_capture()`, `score_hand()` and `find_winner()` are plain functions.
- **Alternative:** classes such as `CaptureRules` and `HandScorer` that a rule variant
  could replace (the Strategy pattern). The first version of the MVP did this.
- **Why:** there is no second variant, and those classes held no state. The coding standards rule
  out abstractions "for later". The Strategy pattern will be used where it solves a real
  problem: the bot difficulty levels in phase 3.

### 8. Interfaces only see a `PlayerView`

- **Chosen:** `BasraGame.view_for(seat)` and `current_view()` return a frozen `PlayerView`
  with the player's own hand and only the opponent's card count. The `Player` objects stay
  inside `core/`.
- **Alternative:** give interfaces the `Player` objects, as the first version of the MVP did.
- **Why:** with the `Player` objects an interface could read the opponent's hand or change
  the game. A frozen snapshot (a *value object*) makes both impossible, and it is exactly
  what a bot will need in phase 3.

### 9. Every rule number lives in `core/constants.py`

- **Why:** a rule number is written once, with a name, and can be checked against the
  README in one place. No magic numbers in the code.

### 10. The random generator is passed in

- **Chosen:** `BasraGame` and `Deck` take a `random.Random` instance (*dependency
  injection*). Tests pass a seeded one, or `StackedRandom`, which puts the deck in a chosen
  order.
- **Alternatives:** the global `random` module; or a deck factory parameter just for tests.
- **Why:** games are reproducible with a seed, and tests can set up an exact deal without
  adding a parameter that only tests would use.

### 11. The terminal interface is kept as a developer tool

- **Chosen:** keep it in its own package, `console/`. It takes the functions that read and
  write a line as parameters, so `print` is only used in `__main__.py`.
- **Alternative:** remove it until the GUI exists.
- **Why:** decided with Hussein. It lets us play a whole game and check the engine by hand,
  and because it uses only the public API, it shows that API is enough for an interface.
  `console/` is not in the original plan; this entry records why it exists.

### 12. Test helpers live in `tests/helpers.py`

- **Alternative:** import them from `conftest.py`.
- **Why:** importing from `conftest.py` only works by accident of pytest's import mode.
  `pytest` now puts `tests/` on the path, so `from helpers import cards` always works.

## Phase 2: GUI and Player vs Player

### 13. pygame-ce for the graphical interface

- **Chosen:** `pygame-ce` 2.5.8 or newer, used through `import pygame`.
- **Alternatives:** tkinter, upstream `pygame`, PyQt, a web interface.
- **Why:** it has ready-made wheels for Python 3.14 on Windows, macOS and Linux, and its
  frame loop suits card animation. Upstream `pygame` has no 3.14 wheel and its source build
  fails. Both packages use the import name `pygame`, so only `pygame-ce` may be installed.

### 14. CI from phase 2, on three operating systems

- **Chosen:** a GitHub Actions workflow (`.github/workflows/checks.yml`) that runs the four
  checks on Windows, macOS and Linux with Python 3.14, on every pull request and every push
  to `main`.
- **Alternatives:** add CI in phase 6, or run it on Linux only.
- **Why:** it is the only real proof that the game installs and passes its tests on
  Windows and macOS with Python 3.14, and it guards every phase, not just the last one.

### 15. The capture says how it splits into groups

- **Chosen:** `Capture.groups` keeps the groups the search already finds, so the GUI can show
  "8 takes 8, and 3 + 5" before a card is played.
- **Alternative:** work the groups out again in the GUI.
- **Why:** the GUI must hold no rules. No rule and no existing result changed: every earlier
  test still passes, and a new test checks on 300 random tables that each group adds up to
  the card's value and that the groups split the capture exactly.

### 16. Card faces from Aguilar's deck, ivory and lightly aged

- **Chosen:** Chris Aguilar's Vectorized Playing Cards (LGPL-3.0) with a warm ivory body,
  corners at the game's radius and a light ageing of the paper only, rendered once to PNG by
  `tools/render_cards.py`; the copper tray made 15 % darker. Chosen by the project owner on
  24 Nov 2026 after samples in the game scene; it may change after the first play test.
- **Alternatives:** cards drawn in code (rejected as not professional); four other free decks
  scored by a rubric (Gate 1 report, section 12): Kennard's 1870 courts re-inked (CC0,
  scored first by our room), Bellot's French pattern, a jumbo-index deck; a second research
  chat also put Aguilar first.
- **Why:** the most familiar and finest court drawings; ivory and the darker tray tie them to
  the copper look; red against black stays at 3.12:1 after ageing and the cards stand out
  from the tray at 4.36:1. PNGs keep the game free of an SVG library; the LGPL's conditions
  are met as described in `docs/ASSETS.md`.

### 17. A match controller between the engine and the window

- **Chosen:** `play.match.Match`, a small controller without pygame. It adds what the engine
  does not know: two people share one screen, so a cover hides every hand between turns, and
  the scores wait after each hand. The window turns each event into one `Match` call and
  draws the current `Stage`.
- **Alternatives:** keep this flow inside the GUI class; or add it to `BasraGame`.
- **Why:** in the GUI it could only be tested with a window; in the engine it would mix screen
  matters into the rules. As its own class it is tested on its own (a soak of 1,000 games),
  and the bots of phase 3 plug into the same place, as docs/CODING_STANDARDS.md asks.

### 18. The hands change places between turns, instead of a covering panel

- **Chosen:** the table stays in view between turns. The hand just played goes up to the
  opponent's place and the next hand comes down, both face down, around the tray; the next
  player then clicks to turn their cards over. Chosen by the project owner on 24 Nov 2026 from
  three samples.
- **Alternatives:** a full-screen panel (the first version, rejected as heavy); turning the
  cards over in place without the swap; a carved mashrabiya screen sliding over the hand.
- **Why:** the table is public, so hiding it was never needed; only the hands are private.
  The swap shows plainly whose turn it is. A test draws the hand-over frame by frame and
  checks that no face of either hand is ever drawn.

### 19. The players may choose the points to win

- **Chosen:** `BasraGame(winning_score=...)`, from 1 to 1,000, default 101; the README's
  "Rule choices in this version" now says so. Approved by the project owner on 24 Nov 2026.
- **Alternatives:** keep 101 fixed; offer only 51, 101 and 151.
- **Why:** players agree on a shorter or longer game before starting, as at a real table. The
  rule is one number passed to `find_winner`; every other rule is unchanged, and the old tests
  still pass with the default.

## Phase 3: computer players

### 20. One class per bot, made by one factory

- **Chosen:** `BasraBot` with `EasyBot`, `MediumBot` and `HardBot` (Strategy pattern), and
  `make_bot(level, rng)` (Factory) as the only place that maps a level to a class. Shared
  judgement (a card's gain, a basra left behind, the expected reply) lives in `judgement.py`.
- **Alternatives:** one bot class with a difficulty number and `if` branches inside.
- **Why:** each level can be read, tested and explained on its own, and a new one is one class
  plus one line in the factory. The levels are checked by play, not by assumption: Medium
  beat Easy in 80 % of 200 games and Hard beat Medium in 70 %.

### 21. Bots hear what both players see, through two hooks

- **Chosen:** `observe_turn(seat, capture)` and `observe_new_hand()`, called by `Match` for every
  card played and every new hand; the default does nothing. Only `HardBot` uses them.
- **Alternative:** give bots the game's history, or let them diff successive views.
- **Why:** a card that captures never lands on the table, so a bot cannot see it in later
  views; but both players saw it played. The hooks pass only that public information, and the
  bot still never sees the opponent's hand.

## Phase 4: AI opponent

### 22. The AI asks a model through a one-method interface, in two web formats, without an SDK

- **Chosen:** `LlmClient.complete(system, prompt) -> str`, with two clients: `AnthropicClient`
  (Messages API) and `OpenAiClient` (chat completions, which OpenRouter, Groq, Ollama and
  LM Studio also accept). Environment variables choose the provider, the model and the key.
  Requests use `urllib` from the standard library.
- **Alternatives:** one provider only; the providers' official SDK packages.
- **Why:** the provider is not chosen yet, and these two formats reach most providers,
  including free models on the player's own computer. No new dependency to install, and the
  key is handled in one small place that never logs or shows it. The bot depends only on
  the interface, so the tests use a fake model and never the network.

### 23. The game works out the captures; the model only chooses

- **Chosen:** for every card in the AI's hand, the prompt says what `find_capture` returns:
  the cards taken, the points, a basra, the table left. The answer is one JSON object naming a
  card, and `parse_reply` accepts it only if the card is in the hand.
- **Alternative:** give the model the rules and the position, and let it work out captures.
- **Why:** the rules stay in `core/`, never copied into a prompt the model may misread, so a
  weak model can play a poor card but never a wrong capture. The check of the answer is short
  and fully tested.

### 24. A bot chooses on a worker thread

- **Chosen:** on a bot's turn the window starts a `BotThinking`, which runs
  `Match.bot_choice` on a daemon thread. Each frame looks whether the card is ready; the card
  is played on the main thread with `Match.play_bot_card`.
- **Alternatives:** wait for the bot inside the frame loop; rewrite the loop with `asyncio`.
- **Why:** an AI may wait up to 8 seconds for the network. Inside the frame loop the window
  would freeze, and Windows marks a window that stops answering for about 5 seconds as "Not
  Responding". Nothing changes the match or the bot while it chooses, so no locks are needed.
  `asyncio` would change the whole loop for one waiting call.

### 25. The Hard computer stands in for the AI

- **Chosen:** when the model gives no valid card, the Hard computer chooses that card and a
  warning is logged. After two failures in a row the model is not asked again in this game.
  With no AI settings at all, an AI seat is played by the Hard computer, and the start screen
  says so.
- **Alternative:** stop the game, or keep asking every turn.
- **Why:** docs/CODING_STANDARDS.md asks for an algorithmic fallback. Without the stop, a lost
  connection would cost an 8-second wait on each of the AI's 24 turns in a hand.

## Release: external bots and polish

### 26. External bots are loaded from a file the player names

- **Chosen:** `--bot-file` names one Python file; `load_bot_from_file` imports it and returns
  its one concrete `BasraBot` subclass, after checking it can be created without arguments.
  Every match makes a new bot from that class. A file that is not a usable bot stops the game
  before the window opens, with the reason.
- **Alternatives:** scan a folder for bots; return a bot instead of its class; load the file
  from the start screen.
- **Why:** importing a file runs its code, so the game loads only a file the player chose. A
  class gives each match a fresh bot, since bots remember the cards they saw. The loader follows
  `load_bot_from_file` in the course's `durak_bot/runner.py`, with stricter checks, so a wrong
  file fails with a message instead of in the middle of a match.

### 27. Panels and buttons are enums, kept apart from the window

- **Chosen:** `play/panels.py` lists the panels and buttons as enums, which buttons each
  screen shows and where Back leads. `gui/controls.py` only draws them, from one list of
  buttons with their rectangles that also serves clicking. `GuiApp` carries out the commands.
- **Alternative:** panels and buttons as strings inside `GuiApp`.
- **Why:** a misspelt string is a button that silently does nothing; a misspelt enum member
  is an error mypy finds. The rules of moving between panels are tested without a window.

### 28. A pause stops one clock

- **Chosen:** every timed thing in a match reads a `PausableClock`, which stands still while a
  panel is open.
- **Alternative:** stop and restart each movement and the bot's thinking time one by one.
- **Why:** one clock cannot forget a movement. After a pause, everything goes on from where it
  was, instead of jumping to its end. A bot that answers during the pause keeps its card until
  the game goes on; after Restart, only the new match can play, so an old answer never leaks in.

### 29. The scorebook is a small SQLite file outside the game

- **Chosen:** finished matches go into a per-user SQLite file (`%LOCALAPPDATA%\Basra` on
  Windows). Each match has a random id made when it starts, and is saved once, as soon as the
  engine decides the winner. `MatchHistory` stores and reads `MatchRecord` values; the words on
  the History panel come from `play/messages.py`.
- **Alternatives:** a JSON file; a file next to the game.
- **Why:** SQLite is in Python's standard library and writes a whole row or nothing, so a game
  closed at the wrong moment cannot leave a broken file. Outside the game folder, a new version
  keeps the results. Saving by id makes a second save of the same match change nothing. The
  path is passed in, so the tests use a temporary folder and never the player's scorebook.

### 30. Moving cards show only public cards

- **Chosen:** a played card flies from its hand to the table and on to its player's pile, the
  cards it takes follow it, and dealt cards fly face down. While a card flies, the table is
  drawn as it was before the play.
- **Alternative:** no movement: cards jump to their place, as before.
- **Why:** players can follow what happened, especially a computer's move. A played card is
  public once played, and the taken cards were on the table, so no movement shows a card of
  either hand; a test records every face drawn during a flight to prove it.

### 31. Sound is optional and off at first

- **Chosen:** four short sounds (deal, play, take, basra), off until turned on in Options. If
  the computer cannot play a sound, a warning is logged and the setting turns itself off.
- **Alternative:** sound on by default; stop the game on an audio error.
- **Why:** two players share one computer, often where sound is not welcome. A computer without
  a sound device must still play the game, and the Options panel shows the real state.
