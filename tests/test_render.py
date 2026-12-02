import copy
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from PIL import Image

import config
import render

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "response.json").read_text())
NOW = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
GIFS = ["header.gif", "fetch.gif", "watching.gif", "genres.gif", "footer.gif"]
PNGS = ["scale.png", "link_github.png", "link_letterboxd.png", "link_source.png"]


@pytest.fixture
def site(tmp_path):
    render.render_all(FIXTURE, tmp_path, NOW)
    return tmp_path


def test_every_file_referenced_by_about_is_rendered(site):
    about = (Path(__file__).parent.parent / "about.md").read_text()
    for name in GIFS + PNGS:
        assert name in about
        assert (site / name).is_file()


def test_cards_match_the_column_width(site):
    for name in GIFS + ["scale.png"]:
        assert Image.open(site / name).width == config.WIDTH


def test_gif_corners_are_transparent(site):
    for name in GIFS:
        im = Image.open(site / name)
        assert im.info["transparency"] == 63
        assert im.getpixel((0, 0)) == 63


def test_png_corners_are_transparent(site):
    for name in PNGS:
        assert Image.open(site / name).convert("RGBA").getpixel((0, 0))[3] == 0


def test_mean_without_scores():
    stats = {"meanScore": 0}
    assert render.mean_label(stats) == "no scores yet"
    assert render.mean_label({"meanScore": 82.41}) == "8.2 / 10"


def test_empty_lists_still_render(tmp_path):
    data = copy.deepcopy(FIXTURE)
    data["data"]["MediaListCollection"]["lists"] = []
    data["data"]["User"]["statistics"]["anime"]["genres"] = []
    render.render_all(data, tmp_path, NOW)
    assert (tmp_path / "watching.gif").is_file()
    assert (tmp_path / "genres.gif").is_file()
