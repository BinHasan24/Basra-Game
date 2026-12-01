# Architecture

This file describes every folder and module, what it is responsible for, and how the
main classes work together. It is updated in every phase.

## Folders

```
basra-game/
├── README.md            game description, rules, how to run
├── PROMPTS.md           how AI was used (required by the course)
├── pyproject.toml       dependencies and tool settings (ruff, mypy, pytest)
├── Setup-Windows.cmd    one double-click installation on Windows
├── docs/
│   ├── ARCHITECTURE.md  this file
│   ├── CODING_STANDARDS.md  how code is planned, written and checked
│   ├── DECISIONS.md     design decisions and why they were made
│   └── PROGRESS.md      what each phase delivered
├── src/basra/
│   ├── __main__.py      entry point: python -m basra
│   ├── core/            the game engine: rules, state, scoring
│   ├── bots/            computer players (Easy, Medium, Hard) and the AI player
│   ├── play/            match flow and words for players, without pygame
│   ├── gui/             drawing and input, with pygame-ce
│   ├── assets/          bundled fonts, card pictures and sounds (see docs/ASSETS.md)
│   └── console/         developer tool: play in the terminal
├── examples/
│   └── first_card.py    a complete external bot, for --bot-file
├── tools/
│   ├── render_cards.py  makes the card pictures from their SVG sources (run by hand)
│   └── card_sources/    those SVG sources and their licence
└── tests/               mirrors src/basra/
    ├── helpers.py       shared test helpers
    ├── core/
    └── console/
```

`play/` is new in
phase 2: it holds what the GUI, the bots and the console share and needs no screen.
`console/` is not in the original plan: it was kept as a developer tool (see DECISIONS.md).

## The rule that holds everything together

`core/` imports nothing from any other part of `basra`. It has no input, no output,
no network and no file access. Everything else depends on `core/`, never the other way.

```
__main__.py ──► gui/ ──► play/ ──► core/
                          play/ ──► bots/ ──► core/
__main__.py ──► console/ ──► core/
```

## `core/`: the game engine

| Module | Responsibility |
|---|---|
| `constants.py` | Every number from the rules, with a name: `CARDS_PER_DEAL`, `WINNING_SCORE`, `BASRA_POINTS`... |
| `cards.py` | `Suit` and `Rank` enums, the frozen `Card`, the `Deck` (draw from the top, put a card back into the middle), `cards_text()` |
| `capture.py` | `find_capture(card, table_cards)`: what a played card captures and whether it is a basra. Holds the search for the largest capture (`_GroupSearch`) |
| `scoring.py` | `card_points()`, `score_hand()`: the points of a finished hand and the carried most-cards bonus. `HandScore` and `HandResult` hold the results |
| `player.py` | `Player`: one player's hand, captured pile, basras and score. Used only inside `core/` |
| `view.py` | `PlayerView`: a frozen snapshot of what one player may see |
| `game.py` | `BasraGame`: deals, turns, rounds, hands and the end of the game. `TurnResult` says what a played card did. `find_winner()` applies the points-to-win rule (101 unless the players choose others) |

### How the classes work together

```
                 ┌───────────── BasraGame ─────────────┐
 interface ──►   │ play_card(card) ──► find_capture()  │ ──► TurnResult
 (console,       │        │                            │
  later GUI      │        ├─► Player (hand, pile)      │
  and bots)      │        └─► at the end of a hand:    │
                 │             score_hand(), find_winner()
 interface ◄──   │ view_for(seat) / current_view()     │ ──► PlayerView
                 └─────────────────────────────────────┘
```

1. The interface asks `BasraGame.current_view()` for a `PlayerView` and shows it.
2. The player chooses a card. The interface calls `BasraGame.play_card(card)`.
3. `BasraGame` asks `find_capture()` what the card takes, moves the cards between
   the table and the player's pile, and passes the turn.
4. When both hands are empty it deals 4 new cards each, or, if the deck is empty,
   gives the last table cards to the last capturer, scores the hand with
   `score_hand()` and checks `find_winner()`.
5. `play_card` returns a `TurnResult`, which the interface uses to show what happened.
6. When the phase is `HAND_OVER`, the interface calls `start_next_hand()`.

The engine is **passive**: it never asks anyone for a move and never waits.
Whoever drives it (a test, the console, later the GUI and the bots) reads its
state and calls `play_card`. The engine never gives out its `Player` objects, so an
interface cannot see the opponent's hand or change the game except by playing a card.

### The game's phases

```
PLAYING ──(last card of the hand)──► HAND_OVER ──(start_next_hand)──► PLAYING
                                         │
                             (a player has won)
                                         ▼
                                     GAME_OVER
```

## `bots/`: computer and AI players

Each strategy is its own class behind `BasraBot` (Strategy pattern); `make_bot` turns a level
into a bot in one place (Factory). Bots see only a `PlayerView` and use `core` for every rule.

| Module | Responsibility |
|---|---|
| `base.py` | `BasraBot`: `get_name`, `choose_card(view)`, and the hooks `observe_turn` and `observe_new_hand` for what both players see |
| `judgement.py` | A card's value: its gain now, whether it leaves a basra possible, the opponent's expected best reply |
| `easy.py` | `EasyBot`: a random card that leaves no basra possible, if it has one |
| `medium.py` | `MediumBot`: the most it can take now, minus a basra it would leave |
| `hard.py` | `HardBot`: remembers the hand's played cards; gain minus the opponent's expected best reply |
| `factory.py` | `Level` and `make_bot`; `LEVEL_NOTES` for the start screen |
| `ai_prompt.py` | The words sent to the language model: `SYSTEM_PROMPT` (the rules in short, numbers from `core.constants`) and `describe_position` (the position, with what each card would capture by `find_capture`); `parse_reply` accepts only a JSON answer naming a card from the hand |
| `ai_client.py` | `LlmClient`, the one-method interface to a language model, and its two web clients: `AnthropicClient` (Messages API) and `OpenAiClient` (chat completions, also used by many other providers). `AiConfig` comes from environment variables (`ai_config_from`); the key is never shown. Requests use `urllib` from the standard library |
| `ai.py` | `AiBot`: asks the model; on no answer, a timeout or an invalid card the Hard computer chooses and a warning is logged; after two failures in a row it stops asking for the rest of the game. `make_ai_bot` gives the Hard computer when no AI is set up |
| `external.py` | `load_bot_from_file`: imports a Python file named with `--bot-file` and returns its one concrete `BasraBot` subclass, checked to be creatable without arguments; anything else raises `ExternalBotError` with the reason. Modelled on `load_bot_from_file` in the course's `durak_bot/runner.py` |

How the AI player answers: `AiBot.choose_card(view)` → `describe_position` →
`LlmClient.complete(SYSTEM_PROMPT, prompt)` → `parse_reply` → a card from the hand, or the
fallback's card. Tests give `AiBot` a fake client and the web clients a fake `post`; the real
`post_json` is tested against a small server on 127.0.0.1, so no test reaches the internet.

Measured over 200 games each, seats swapped: Medium beats Easy 80 %, Hard beats Medium 70 %
and Easy 88 %.

## `play/`: words and match flow, without pygame

| Module | Responsibility |
|---|---|
| `messages.py` | Every sentence the players read: card names, the capture preview (from `Capture.groups`), the last move, the cover, the hand-score cells, the winner, the quick rules, the options and the lines of the History panel |
| `settings.py` | `Settings`: capture hints, card names, full screen, the tray finish (`TrayFinish`) and sound; one frozen value the window reads |
| `setup.py` | `GameSetup` and `SeatChoice`: names, Person, Computer (and level), External or AI, points to win, settings, the AI settings and the external bot class read at start-up; `make_match` builds the `Match` |
| `panels.py` | `Panel` and `Command`: the panels over the game (pause, the two questions, rules, options, history) and their buttons, as enums; which buttons each screen shows, and where Back leads |
| `clock.py` | `PausableClock`: real time that stands still while a panel is open, read by every timed thing in a match |
| `history.py` | The scorebook: `MatchRecord`, `record_for` (a finished match and who played each seat), `MatchHistory` (save once by match id, read a page, newest first) in a per-user SQLite file; `default_history_path` |
| `match.py` | `Match` and `Stage`: the controller of a game on one shared screen. Stages `COVER` → `TURN` → `COVER` ... → `HAND_OVER` → ... → `GAME_OVER`. Each seat is a person or a bot; a bot's turn is `BOT_TURN`, and every card a bot returns is checked (an error or a card it does not hold is logged and its first card is played). `bot_choice` asks the bot without changing the match and `play_bot_card` plays the answer, so the GUI can ask on another thread. It keeps the chosen card and the last move, and calls only `play_card` and `start_next_hand` on the engine |
| `thinking.py` | `BotThinking`: one bot choice on a daemon worker thread, so the window keeps drawing while an AI waits for the network; a failed choice gives the first card |

How a turn flows: the GUI turns a click into `Match.select(position)`; a second click on the
same card calls `Match.play_selected()`, which calls `BasraGame.play_card` and moves to the
cover (or to the hand scores after the last card). The GUI then draws whatever stage the match
is in. Nothing in `play/` imports pygame, so the whole flow is tested without a window,
including a soak test of 1,000 random games.

## `gui/`: drawing and input

Sizes come from a 1600 x 900 design canvas. `Layout` scales it by one factor to fit the
window, so text is drawn at its real pixel size and stays sharp at every window size.

| Module | Responsibility |
|---|---|
| `theme.py` | Design tokens of the "Copper Tray" look: colours, sizes, type scale |
| `layout.py` | `Layout`: where every card, label and plate goes for one window size; `card_index_at` for clicks |
| `assets.py` | `load_font`, `load_arabic_font`, `Fonts`, `load_image`: bundled files through `importlib.resources` |
| `cards.py` | `CardRenderer`: the card pictures, each loaded once and scaled to the layout's card size; `card_file_name` |
| `tray.py` | `TrayBackground`: the room, the lamp light and the tray (copper, silver, or copper with engraved stars), drawn once per window size |
| `text.py` | `TextCache` for rendered strings; `wrap` for text in a width |
| `table_painter.py` | `TableState` (what the screen shows) and `TablePainter` (draws it); the preview comes from `find_capture` |
| `screens.py` | `ScreenPainter`: the hand scores and the winner, over the darkened tray |
| `menu.py` | `StartScreen`: edits a `GameSetup`; one list of controls with their rectangles serves drawing and clicking |
| `handover.py` | `HandoverPainter`: between turns the hands change places face down (around the tray, never over the table), then the next hand turns over in a wave |
| `controls.py` | `ControlsPainter`: the Pause button, the start screen's buttons and the open panel; one list of buttons with their rectangles serves drawing and clicking |
| `effects.py` | `TableEffect` and `PlayedCard`: the deal and a played card's flight to the table and on to its player's pile, with the cards it takes and a ring for a basra. Only public cards are drawn |
| `audio.py` | `CardSounds`: the four optional sounds, each loaded once; `sound_for` chooses a played card's sound; a computer without sound reports it instead of failing |
| `motion.py` | `Animation` (start and duration on the app's clock, progress from 0 to 1) and the easing curves; time-based, so speed does not depend on the frame rate |
| `app.py` | `GuiApp`: the window and the frame loop; pointing at a card chooses it, one click plays it, each key becomes one `Match` call, and each frame draws the match's stage; full screen by default, F11 switches; it starts the hand-over movements and lets a click skip them; on a bot's turn it starts a `BotThinking` and plays its card on the main thread once the thinking time is over and the card is ready; it reads time through a `PausableClock` from a clock it is given, so tests control time; a panel takes every event while it is open; after each card it starts the card's movement and sound and saves a won match; painters are remade only when the window size changes |

### Panels, the pause and the scorebook

```
click or key ──► GuiApp ──(a panel is open, or a button was hit)──► Command ──► GuiApp acts
                   │                                                    ▲
                   └──(otherwise)──► the start screen or the Match       │
                                                     play.panels: which buttons, where Back leads
```

- Opening a panel pauses the `PausableClock`; closing the last one resumes it. A bot's thinking
  time, the hand-over and the cards in flight all read that clock, so they wait together.
- A bot may finish choosing during a pause; its card is played only by the match that asked,
  after the pause. Restart makes a new match and forgets the old worker.
- When a card makes a winner, `GuiApp` saves the match once under a random id made when it
  started; a save that fails is logged and the game goes on.

## `console/`: developer tool

| Module | Responsibility |
|---|---|
| `app.py` | `ConsoleApp`: plays a game in the terminal using only `current_view()`, `play_card()` and the public game state. It never prints itself; the entry point passes in `input` and `print` |

## `__main__.py`

Reads the command line (`--names`, `--points`, `--seed`, `--bot-file`, `--console`,
`--card-names`, `--no-hints`, `--windowed`, `--log`) and the AI settings from the environment
(an incomplete setting is logged as a warning), loads the bot file if one is given (a file
that is not a usable bot stops the game with the reason), configures logging once, creates
one `random.Random(seed)` for the session, and opens the window (`GuiApp`) with the player's
scorebook or, with `--console`, the text version. It
is the only module that prints.

## `tests/`

The folders mirror `src/basra/`. `helpers.py` has `cards("10h 4d QS")` to write cards
as text, `StackedRandom`, which puts the deck in a chosen order so a test can set
up an exact deal, and `new_match` / `play_until` to play a match forward to a stage. No
test reaches the internet or needs a screen: the GUI tests run pygame with its dummy video
driver, and the AI tests use a fake model or a small web server on 127.0.0.1.
