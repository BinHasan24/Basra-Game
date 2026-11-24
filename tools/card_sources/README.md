# Card sources

The SVG files that `tools/render_cards.py` turns into the game's card pictures.

## `faces/`: the 52 faces

From [digitaldesignlabs/responsive-playing-cards](https://github.com/digitaldesignlabs/responsive-playing-cards)
(commit `57a66b5`, folder `unminified/`), which optimises Chris Aguilar's
[Vectorized Playing Cards](https://code.google.com/p/vectorized-playing-cards/).
Licence: LGPL-3.0 (`LICENSE-LGPL-3.0.txt`, which builds on `LICENSE-GPL-3.0.txt`).

The files are unchanged; only their names differ, so that each matches its PNG
(`hearts/10h.svg` became `10H.svg`). All changes to the pictures are made by the script.

One exception: the source's `spades/1s.svg` is an ornate ace of spades taken from Byron
Knoll's deck, and that deck's author could not confirm it is in the public domain. We use
the source's plain alternative, `spades/1s2.svg`, as `AS.svg`.

## `back.svg`: the back

Drawn for this project.
