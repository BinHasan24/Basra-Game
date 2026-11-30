# Assets

Every file the game ships that was not written for this project, with its source and
licence. The tray and all other pictures are drawn in code and need no entry.

## Fonts (`src/basra/assets/fonts/`)

| File | Used for | Source | Licence |
|---|---|---|---|
| `IBMPlexSansCondensed-Regular.ttf` | Body text, notes | [google/fonts](https://github.com/google/fonts/tree/main/ofl/ibmplexsanscondensed) | SIL OFL 1.1 (`IBMPlexSansCondensed-OFL.txt`) |
| `IBMPlexSansCondensed-SemiBold.ttf` | Names, buttons, headings | same | same |
| `IBMPlexSansCondensed-Bold.ttf` | Large titles on the screens between turns | same | same |
| `ArefRuqaa-Bold.ttf` | The Arabic title, باصرة | [google/fonts](https://github.com/google/fonts/tree/main/ofl/arefruqaa) | SIL OFL 1.1 (`ArefRuqaa-OFL.txt`) |

The OFL allows bundling and redistributing the fonts with the game, as long as the licence
file travels with them and the fonts are not sold on their own.

## Card pictures (`src/basra/assets/cards/`)

| Files | Source | Licence |
|---|---|---|
| `AS.png` ... `KC.png` (52 faces) | Chris Aguilar's [Vectorized Playing Cards](https://code.google.com/p/vectorized-playing-cards/), as optimised in [digitaldesignlabs/responsive-playing-cards](https://github.com/digitaldesignlabs/responsive-playing-cards) (commit `57a66b5`) | LGPL-3.0 (`LGPL-3.0.txt`, which builds on `GPL-3.0.txt`) |
| `back.png` | Drawn for this project: an eight-point-star lattice | Ours |

`tools/render_cards.py` makes the PNGs from the SVG sources in `tools/card_sources/`: a warm
ivory body, corners at the game's card radius (`theme.CARD_RADIUS`), and a light ageing of the
paper only. Run it after changing a source or a setting:

```
pip install -e ".[assets]"
python tools/render_cards.py
```

What the LGPL asks of us, and where it is done:

- **Credit and licence travel with the pictures:** `CREDITS.txt`, `LGPL-3.0.txt` and
  `GPL-3.0.txt` sit next to them and are installed with the game.
- **The source of what we ship is available:** the SVGs and the script that changes them are
  in this repository, under `tools/`.
- **Our changes stay under the LGPL:** the changed faces are not relicensed. The game's own
  code is separate from the pictures and keeps its own terms.

The source's ornate ace of spades comes from Byron Knoll's deck, whose author could not
confirm it is in the public domain, so the source's plain alternative is used instead
(`tools/card_sources/README.md`).

## Sounds (`src/basra/assets/sounds/`)

`deal.wav`, `play.wav`, `take.wav` and `basra.wav` were made for this project: short
synthesized effects (a decaying noise with a pitched click), mono, 22,050 Hz, under a third
of a second each. They need no licence entry. Sound is off until a player turns it on.
