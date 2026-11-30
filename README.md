# Basra

A two-player Basra card game in Python 3.14, with a graphical interface, computer opponents and an AI opponent.

Course project for "Python Development Practice" at MIPT.

## About the game

Basra (باصرة) is a card game popular in Arab countries.
It is a *fishing* game: you play cards from your hand to capture cards lying face up on the table,
either by matching their rank or by adding them up to your card's value.
You score points for winning the most cards, for a few special cards, and for every
*basra*, which means clearing the whole table with one capture.

## Rules

This game follows the classic Arab rules, for two players.

### Cards

- A standard 52-card deck without jokers.
- For adding up, an ace counts 1 and the cards 2–10 count their number.
  Jacks, queens and kings have no number value.

### The deal

1. The dealer deals 4 cards to each player and 4 cards face up to the table.
2. If a jack or the seven of diamonds (7♦) lands on the table, it goes back into the middle
   of the deck and is replaced by the top card of the deck, until the table has none.
3. The other player starts. Then the players take turns.
4. When both players have played all 4 cards, each gets 4 new cards.
   The table gets no new cards. One hand lasts 6 such rounds.
5. The dealer changes every hand.

### A turn

You play one card face up to the table. It either captures cards or stays on the table.

- **Matching:** a card captures every table card of the same rank.
- **Adding up:** a number card (ace to 10) also captures groups of number cards that add up to its value.
  Example: a 10 played on the table `10 4 6 Q` captures the 10, and the 4 and the 6 together, but not the queen.
- **Queen and king:** a queen captures only queens, and a king captures only kings.
- **Jack:** captures every card on the table. On an empty table it stays there.
- **Seven of diamonds (7♦):** captures every card on the table. On an empty table it stays there
  and later behaves like an ordinary 7.
- You may always play a card that captures nothing. But a card that can capture always does.
- Captured cards go to your pile, face down.

### Basra

A **basra** means your capture clears the whole table. It is worth **10 points**.

- A capture by a jack is never a basra.
- A capture by the seven of diamonds is a basra only when the table held number cards
  adding up to 10 or less. Otherwise it captures everything, but it is not a basra.

### End of a hand

When the deck is empty and the last cards are played, the cards still on the table go to the player
who made the last capture. This is not a basra.

### Scoring

| What | Points |
|---|---|
| Most cards (27 or more of the 52) | 30 |
| Each jack and each ace | 1 |
| Two of clubs (2♣) | 2 |
| Ten of diamonds (10♦) | 3 |
| Each basra | 10 |

If both players have 26 cards, nobody gets the 30 points. They carry over, so the most cards
in the next hand are worth 60.

The first player to reach the **points to win** (101 unless the players choose otherwise) wins.
If both reach it in the same hand, the higher score wins. If the scores are equal, another hand
is played.

### Rule choices in this version

Basra has many local variants. This game makes these choices:

- Two players only. The four-player version, played in pairs, is not included.
- A capturing card always takes **as many cards as it can**: every matching card and as many
  separate groups adding up to its value as possible. The game finds this capture for you.
- If two captures take the same number of cards, the game takes the one worth **more points**,
  for example the 2♣ rather than another 2. If they are still equal, it takes the cards that
  came to the table **first**. Example: a 7♠ played on the table `A♥ 2♠ 3♣ 3♦ 4♠` can take
  A+2+4 or A+3+3. The 2♠ came to the table before the 3s, so it takes `A♥ 2♠ 4♠`.
- The seven of diamonds makes a basra only when **every** card on the table is a number card
  and they add up to 10 or less. If a jack, queen or king is on the table, the 7♦ still
  captures everything, but it is not a basra.
- If the cards are tied 26–26 again, the carried points keep growing: the most cards in the
  hand after two ties are worth 90, after three ties 120, and so on.
- One game, to **101 points** by default. Before the game the players may agree on other points
  to win: 51, 151, 201 or any number from 1 to 1,000. The best-of-five match from the full rules
  is not included.

## Game modes

The game is built in phases (see [docs/PROGRESS.md](docs/PROGRESS.md) for what works today):

- Player vs Player on one computer. Your cards are hidden while the other player moves.
- Player vs Computer, at three levels: Easy, Medium and Hard.
- Player vs AI: the opponent asks a language model which card to play. It needs a few
  settings first, see "Player vs AI" below.
- Player vs an external bot: a bot someone else wrote, loaded from a Python file, see
  "External bots" below.

Choose on the start screen: each player's name, Person, Computer (and its level) or AI, the
points to win, and the settings.

## How to run

The game needs Python 3.14. On Windows, `Setup-Windows.cmd` does the installation below in
one double-click: it makes the virtual environment and installs the game into it.

```bash
git clone https://github.com/BinHasan24/Basra-Game.git
cd Basra-Game
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

`python -m basra` opens the game window on its start screen. The options fill it in:

```bash
python -m basra
python -m basra --names Ali Sara --seed 42   # player names and repeatable deals
python -m basra --points 51                  # a shorter game
python -m basra --no-hints                   # harder: pointing shows only the card's name
python -m basra --card-names                 # English names under all your cards
python -m basra --windowed                   # start in a window instead of full screen
python -m basra --console                    # the text version, a developer tool
python -m basra --log INFO                   # also show the game log
```

How to play in the window:

- On the start screen, type the names (Tab moves between them), choose Person or Computer,
  and press Enter or click "Start game". After the winner you come back to it.
- Between turns the hands change places face down. Pass the computer; the next player clicks
  their cards (or presses Space) to turn them over.
- Point at a card: it rises, shows its name, and shows what it would take, each group of the
  capture in its own colour. Click it once to play it. Keys: 1 to 4 (or the arrows) choose,
  Enter plays, Escape clears the choice, N shows all card names, F11 switches full screen.
- After each hand the scores are shown; Space or a click deals the next hand.
- The deal and every played card move across the table; a basra sends a brass ring across
  the tray.

### Pause, options and history

- **Pause** (the button left of the tray, or P) stops the game: the clock stands still, so a
  computer's thinking and every movement wait. Resume goes on. Restart and Main menu ask
  first, since the match would be lost. Quit closes the game. Escape goes back one panel.
- **How to play** shows the rules in short, from the start screen and from the pause panel.
- **Options** changes the tray (Copper, Silver, Engraved) and turns the card sounds on or
  off. Sound starts off. The choices last until the game is closed.
- **History**, on the start screen, lists finished matches, newest first: the date, both
  players, who played each seat, the score and the winner. Newer and Older page through
  them. A match is saved once, when its winner is known; a match that is left or restarted
  is not saved. The scorebook is a small SQLite file outside the game folder, so a new
  version keeps it: `%LOCALAPPDATA%\Basra\matches.sqlite3` on Windows,
  `$XDG_DATA_HOME/Basra` or `~/.local/share/Basra` elsewhere.

### External bots

The game can play against a bot someone else wrote. Start it with the bot's file, then
choose **External** for a seat on the start screen:

```bash
python -m basra --bot-file examples/first_card.py
```

The file defines one concrete subclass of `basra.bots.base.BasraBot` that can be created
without arguments, with `get_name()` and `choose_card(view)`, like the course's `DurakBot`.
`examples/first_card.py` is a complete one. The bot sees only a `PlayerView`, and every card
it returns is checked, so a broken bot cannot break the game. If the file is not a usable
bot, the game says why and does not start. Only load a file you trust: loading it runs its
code.

## Player vs AI

The AI player sends the position to a language model and plays the card it names. The game
works out for the model what each card in its hand would capture, so the model only chooses.
If the model does not answer within 8 seconds, or names a card it does not hold, the Hard
computer plays that card instead. After two such failures in a row the Hard computer plays
the AI's cards for the rest of the game.

The game was played against GigaChat 3.5 on Cloud.ru's Foundation Models, and any provider
with one of two common web formats works. Set these environment variables before starting
the game; the key is read only from the environment, never from a file:

| Variable | Value |
|---|---|
| `BASRA_AI_PROVIDER` | `openai` (the chat completions format of OpenAI, also used by Cloud.ru, OpenRouter, Groq, Ollama, LM Studio and others) or `anthropic` (Anthropic's Messages API) |
| `BASRA_AI_MODEL` | the model's name, as your provider writes it |
| `BASRA_AI_API_KEY` | your secret key (not needed for a server on your own computer) |
| `BASRA_AI_URL` | optional: the full address of the endpoint, for a provider other than OpenAI or Anthropic, such as Cloud.ru |

For example, for GigaChat on Cloud.ru, in PowerShell on Windows (these last until the
window is closed):

```powershell
$env:BASRA_AI_PROVIDER = "openai"
$env:BASRA_AI_MODEL = "ai-sage/GigaChat3.5-432B-A28B"
$env:BASRA_AI_URL = "https://foundation-models.api.cloud.ru/v1/chat/completions"
$env:BASRA_AI_API_KEY = "your key"
python -m basra --log DEBUG
```

and for a free model running on your own computer with Ollama, which needs no key:

```bash
export BASRA_AI_PROVIDER=openai
export BASRA_AI_MODEL=<a model you have pulled>
export BASRA_AI_URL=http://localhost:11434/v1/chat/completions
python -m basra
```

The start screen says which model an AI seat will ask, or that none is set up; then the Hard
computer plays that seat. `python -m basra --log DEBUG` also logs, for each card, the model's
reason and how many seconds it took to answer. The prompt is in `src/basra/bots/ai_prompt.py`.

## Development

Before every commit, run the four checks. All of them must pass. GitHub Actions runs the
same checks on Windows, macOS and Linux for every pull request:

```bash
ruff format .
ruff check .
mypy src
pytest --cov=basra
```

The code is organised in `src/basra/core/` (the game engine), `src/basra/bots/` (the
computer and AI players), `src/basra/play/` (the match flow, without pygame),
`src/basra/gui/` (the window) and `src/basra/console/` (the text version). See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for every module,
and [docs/DECISIONS.md](docs/DECISIONS.md) for why it is built this way.

## Credits

- Rules: [Basra on pagat.com](https://www.pagat.com/fishing/basra.html), by John McLeod.
- Card faces: Chris Aguilar's Vectorized Playing Cards (LGPL-3.0); fonts: IBM Plex Sans
  Condensed and Aref Ruqaa (SIL OFL). Details and licences in [docs/ASSETS.md](docs/ASSETS.md).
