# anilist-profile

[![tests](https://github.com/gtsilogiannis/anilist-profile/actions/workflows/tests.yml/badge.svg)](https://github.com/gtsilogiannis/anilist-profile/actions/workflows/tests.yml)
[![pages](https://github.com/gtsilogiannis/anilist-profile/actions/workflows/pages.yml/badge.svg)](https://github.com/gtsilogiannis/anilist-profile/actions/workflows/pages.yml)

The About section of [anilist.co/user/c3beRnx](https://anilist.co/user/c3beRnx): terminal-style
cards rendered from the public AniList API and refreshed every 6 hours.

## What it does

`gen/render.py` queries the AniList GraphQL API for one user and writes seven images:

| File | Content | Changes with the stats |
|---|---|---|
| `header.gif` | `whoami` prompt with the username | no |
| `fetch.gif` | count, episodes, days watched, mean score, top genres | yes |
| `scale.png` | how a 5-star rating maps to the 10-point score | no |
| `watching.gif` | titles in progress, with progress bars | yes |
| `genres.gif` | the six most watched genres | yes |
| `link_*.png` | buttons for GitHub, Letterboxd and this repository | no |
| `footer.gif` | time of the last refresh | yes |

The `pages` workflow renders them on a schedule and deploys them to GitHub Pages. `about.md` is
pasted once into AniList (Settings, Profile, About) and loads the images from there.

## Installation

Python 3.13 (the version the tests run on).

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
```

## Usage

```sh
python gen/render.py                                       # live API, writes _site/
python gen/render.py --data tests/fixtures/response.json   # offline, from a saved response
python gen/render.py --out /tmp/cards
```

The username, the palette and the image width are in `gen/config.py`.

## Methodology

- Days watched: `minutesWatched / 1440`.
- Mean score: AniList's `meanScore` (0 to 100) divided by 10. AniList reports 0 when no entry has
  a score; the card then reads "no scores yet".
- Progress of an airing show with no episode total is drawn as half a bar.
- Image width is 1028 px, twice the About column, which measured about 514 px on desktop. AniList
  does not document the column width, so this is an assumption.
- AniList markup: `img100%(url)` becomes `<img width="100%">`. A linked image needs spaces,
  `[ img32%(url) ](link)`; without them the image URL runs into the link.
- Corners outside the rounded cards are transparent, so the cards fit both AniList themes.

## Tests

```sh
python -m pytest
```

The tests render every card from `tests/fixtures/response.json` (a saved API response) and check
that each file `about.md` refers to exists, the card width, the transparent corners, and the
cases with no scores, no titles in progress and no genres.

## License

GPL-3.0-or-later, see `LICENSE`. JetBrains Mono in `fonts/` is under the SIL Open Font License
1.1, see `fonts/OFL.txt`.
