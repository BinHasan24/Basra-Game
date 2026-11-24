# Architecture

This file describes every folder and module, what it is responsible for, and how the
main classes work together. It is updated in every phase.

## Folders

```
basra-game/
├── README.md            game description, rules, how to run
├── PROMPTS.md           how AI was used (required by the course)
├── pyproject.toml       dependencies and tool settings (ruff, mypy, pytest)
├── docs/
│   ├── ARCHITECTURE.md  this file
│   ├── CODING_STANDARDS.md  how code is planned, written and checked
│   ├── DECISIONS.md     design decisions and why they were made
│   └── PROGRESS.md      what each phase delivered
├── src/basra/
│   ├── __main__.py      entry point: python -m basra
│   ├── core/            the game engine: rules, state, scoring
│   ├── play/            match flow and words for players, without pygame
│   ├── gui/             drawing and input, with pygame-ce
│   ├── assets/          bundled fonts and card pictures (see docs/ASSETS.md)
│   └── console/         developer tool: play in the terminal
├── tools/
│   ├── render_cards.py  makes the card pictures from their SVG sources (run by hand)
│   └── card_sources/    those SVG sources and their licence
└── tests/               mirrors src/basra/
    ├── helpers.py       shared test helpers
    ├── core/
    └── console/
```

The folder `bots/` from docs/CODING_STANDARDS.md comes in phase 3. `play/` is new in
phase 2: it holds what the GUI, the bots and the console share and needs no screen.
`console/` is not in the original plan: it was kept as a developer tool (see DECISIONS.md).

## The rule that holds everything together

`core/` imports nothing from any other part of `basra`. It has no input, no output,
no network and no file access. Everything else depends on `core/`, never the other way.

```
__main__.py ──► console/ ──► core/
gui/ ──► play/ ──► core/          (later)  bots/ ──► core/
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
| `game.py` | `BasraGame`: deals, turns, rounds, hands and the end of the game. `TurnResult` says what a played card did. `find_winner()` applies the 101-point rule |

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

## `play/`: words and match flow, without pygame

| Module | Responsibility |
|---|---|
| `messages.py` | Card names in English (`card_name`, `card_name_lines`) and the capture preview sentence (`preview_line`), built from `Capture.groups` |

## `gui/`: drawing and input

Sizes come from a 1600 x 900 design canvas. `Layout` scales it by one factor to fit the
window, so text is drawn at its real pixel size and stays sharp at every window size.

| Module | Responsibility |
|---|---|
| `theme.py` | Design tokens of the "Copper Tray" look: colours, sizes, type scale |
| `layout.py` | `Layout`: where every card, label and plate goes for one window size; `card_index_at` for clicks |
| `assets.py` | `load_font`, `load_arabic_font`, `Fonts`, `load_image`: bundled files through `importlib.resources` |
| `cards.py` | `CardRenderer`: the card pictures, each loaded once and scaled to the layout's card size; `card_file_name` |
| `tray.py` | `TrayBackground`: the room, the lamp light and the copper tray, drawn once per window size |
| `text.py` | `TextCache` for rendered strings; `wrap` for text in a width |
| `table_painter.py` | `TableState` (what the screen shows) and `TablePainter` (draws it); the preview comes from `find_capture` |

## `console/`: developer tool

| Module | Responsibility |
|---|---|
| `app.py` | `ConsoleApp`: plays a game in the terminal using only `current_view()`, `play_card()` and the public game state. It never prints itself; the entry point passes in `input` and `print` |

## `__main__.py`

Reads the command line (`--names`, `--seed`, `--log`), configures logging once,
creates the game with a `random.Random(seed)` and starts the console.

## `tests/`

The folders mirror `src/basra/`. `helpers.py` has `cards("10h 4d QS")` to write cards
as text and `StackedRandom`, which puts the deck in a chosen order so a test can set
up an exact deal. No test uses the network or a screen.
