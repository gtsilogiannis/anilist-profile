"""Render the AniList About cards from the public AniList GraphQL API."""
import argparse
import json
import math
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

import config as C

ROOT = Path(__file__).resolve().parent.parent
FONT_R = str(ROOT / "fonts" / "JetBrainsMono-Regular.ttf")
FONT_B = str(ROOT / "fonts" / "JetBrainsMono-Bold.ttf")

P = C.PALETTE
W = C.WIDTH
# Pixels outside the rounded corners. Saved as transparent, so the cards look right on
# both the light and the dark AniList theme.
KEY = (255, 0, 255)
PAD = 36
BAR = 52
LH = 40
F = ImageFont.truetype(FONT_R, 26)
FB = ImageFont.truetype(FONT_B, 26)
FBIG = ImageFont.truetype(FONT_B, 64)
CW = F.getlength("M")

QUERY = """
query ($name: String) {
  User(name: $name) {
    statistics { anime {
      count episodesWatched minutesWatched meanScore
      genres(limit: 6, sort: COUNT_DESC) { genre count }
    } }
  }
  MediaListCollection(userName: $name, type: ANIME, status: CURRENT) {
    lists { entries { progress media { episodes title { english romaji } } } }
  }
}
"""


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"name": C.USER}}).encode()
    req = urllib.request.Request(
        "https://graphql.anilist.co", data=body,
        # The API answers 403 to requests without a User-Agent.
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 "User-Agent": "anilist-profile (github.com/gtsilogiannis/anilist-profile)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def parse(response):
    d = response["data"]
    stats = d["User"]["statistics"]["anime"]
    watching = [e for lst in d["MediaListCollection"]["lists"] for e in lst["entries"]]
    return stats, watching


def card(h, title):
    im = Image.new("RGB", (W, h), KEY)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, W - 1, h - 1), 18, fill=P["bg"], outline=P["border"], width=2)
    d.rounded_rectangle((2, 2, W - 3, BAR), 16, fill=P["surface"])
    d.rectangle((2, BAR - 16, W - 3, BAR), fill=P["surface"])
    for i, col in enumerate((P["border"], P["border"], P["accent"])):
        d.ellipse((24 + i * 30, 19, 40 + i * 30, 35), fill=col)
    d.text(((W - F.getlength(title)) / 2, 12), title, font=F, fill=P["muted"])
    return im


def segs(d, x, y, parts):
    for t, col, *f in parts:
        fnt = f[0] if f else F
        d.text((x, y), t, font=fnt, fill=P[col])
        x += fnt.getlength(t)
    return x


def prompt(d, y, cmd, n=None, cursor=False):
    shown = cmd if n is None else cmd[:n]
    x = segs(d, PAD, y, [(C.USER.lower(), "accent"), ("@anilist ", "muted"),
                          ("~ $ ", "text"), (shown, "text")])
    if cursor:
        d.rectangle((x + 2, y + 6, x + 2 + CW * 0.9, y + 34), fill=P["accent"])


def key_mask(im):
    diff = ImageChops.difference(im, Image.new("RGB", im.size, KEY)).convert("L")
    return diff.point(lambda v: 255 if v == 0 else 0)


def save_gif(frames, durations, path):
    # One shared palette keeps colors stable between frames. Index 63 is reserved for
    # KEY: if KEY took part in the quantization it could share an index with a real color.
    last = frames[-1].copy()
    last.paste(P["bg"], mask=key_mask(last))
    base = last.quantize(colors=63, method=Image.Quantize.MEDIANCUT)
    pal = Image.new("P", (1, 1))
    pal.putpalette(base.getpalette()[:63 * 3] + list(KEY))
    out = []
    for f in frames:
        q = f.quantize(palette=pal, dither=Image.Dither.NONE)
        q.paste(63, mask=key_mask(f))
        out.append(q)
    out[0].save(path, save_all=True, append_images=out[1:], duration=durations,
                loop=0, optimize=False, disposal=1, transparency=63)


def save_png(im, path):
    rgba = im.convert("RGBA")
    rgba.putalpha(ImageChops.invert(key_mask(im)))
    rgba.save(path, optimize=True)


def typing(base_fn, cmd, y):
    frames, durs = [], []
    for n in range(len(cmd) + 1):
        im = base_fn()
        prompt(ImageDraw.Draw(im), y, cmd, n, cursor=True)
        frames.append(im)
        durs.append(70 if n < len(cmd) else 300)
    return frames, durs


def header(out):
    h = BAR + 290
    cmd = "whoami"
    y0 = BAR + 30
    frames, durs = typing(lambda: card(h, "kitty — zsh"), cmd, y0)

    def done(cur):
        im = card(h, "kitty — zsh")
        d = ImageDraw.Draw(im)
        prompt(d, y0, cmd)
        d.text((PAD, y0 + LH + 10), C.USER, font=FBIG, fill=P["text"])
        segs(d, PAD, y0 + LH + 100, [("anime log", "muted")])
        prompt(d, y0 + LH + 150, "", cursor=cur)
        return im

    for i in range(8):
        frames.append(done(i % 2 == 0))
        durs.append(500)
    save_gif(frames, durs, out / "header.gif")


def eye(d, x, y, w):
    h = w * 0.62
    cx, cy = x + w / 2, y + h / 2
    steps = [i / 40 for i in range(41)]
    top = [(x + w * t, cy - h / 2 * math.sin(math.pi * t)) for t in steps]
    bot = [(x + w * t, cy + h / 2 * math.sin(math.pi * t)) for t in reversed(steps)]
    d.polygon(top + bot, fill="#000000", outline=P["muted"], width=3)
    r = h * 0.42
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=P["accent"])
    for k in range(12):
        a = k * math.pi / 6
        d.line((cx + r * 0.45 * math.cos(a), cy + r * 0.45 * math.sin(a),
                cx + r * 0.95 * math.cos(a), cy + r * 0.95 * math.sin(a)),
               fill="#7a0012", width=2)
    pr = r * 0.38
    d.ellipse((cx - pr, cy - pr, cx + pr, cy + pr), fill="#000000")
    d.ellipse((cx - pr * 0.2 + r * 0.25, cy - r * 0.45,
               cx + pr * 0.25 + r * 0.25, cy - r * 0.45 + pr * 0.45), fill=P["text"])


def mean_label(stats):
    # AniList reports 0 when no entry has a score, as during a full re-rating.
    if not stats["meanScore"]:
        return "no scores yet"
    return f"{stats['meanScore'] / 10:.1f} / 10"


def fetch_card(stats, watching, out):
    rows = [
        ("user", C.USER),
        ("site", "anilist.co"),
        ("anime", str(stats["count"])),
        ("episodes", f"{stats['episodesWatched']:,}"),
        ("time", f"{stats['minutesWatched'] / 1440:.1f} days"),
        ("mean", mean_label(stats)),
        ("watching", str(len(watching))),
        ("genres", ", ".join(g["genre"].lower() for g in stats["genres"][:3])),
        ("scale", "10 point (stars x 2)"),
    ]
    cmd = "fastfetch"
    y0 = BAR + 30
    h = BAR + 30 + LH + 24 + len(rows) * LH + LH + 40
    rx = PAD + 20 + CW * 14

    def frame(n_rows, blocks):
        im = card(h, "fastfetch")
        d = ImageDraw.Draw(im)
        prompt(d, y0, cmd)
        ly = y0 + LH + 24
        eye(d, PAD + 20, ly + 40, 190)
        for i, (k, v) in enumerate(rows[:n_rows]):
            segs(d, rx, ly + i * LH, [(f"{k:<9}", "accent", FB), (v, "text")])
        if blocks:
            by = ly + len(rows) * LH + 10
            for i, key in enumerate(("bg", "surface", "border", "muted", "text", "accent")):
                d.rectangle((rx + i * 52, by, rx + i * 52 + 44, by + 24),
                            fill=P[key], outline=P["border"])
        return im

    frames, durs = typing(lambda: card(h, "fastfetch"), cmd, y0)
    for n in range(1, len(rows) + 1):
        frames.append(frame(n, False))
        durs.append(110)
    frames.append(frame(len(rows), True))
    durs.append(9000)
    save_gif(frames, durs, out / "fetch.gif")


def bar(d, x, y, w, frac):
    d.rectangle((x, y, x + w, y + 14), fill=P["border"])
    if frac > 0:
        d.rectangle((x, y, x + int(w * frac), y + 14), fill=P["accent"])


def short(t, n):
    return t if len(t) <= n else t[: n - 1] + "…"


def watching_card(watching, out):
    cmd = "anilist --watching"
    y0 = BAR + 30
    h = BAR + 30 + LH + 20 + max(len(watching), 1) * LH * 2 + 30
    steps = 12

    def frame(t):
        im = card(h, "watching")
        d = ImageDraw.Draw(im)
        prompt(d, y0, cmd)
        y = y0 + LH + 20
        if not watching:
            d.text((PAD, y), "nothing right now", font=F, fill=P["muted"])
        for e in watching:
            m = e["media"]
            tot = m["episodes"]
            # Airing shows have no episode total yet; half a bar marks them as ongoing.
            frac = e["progress"] / tot if tot else 0.5
            d.text((PAD, y), short(m["title"]["english"] or m["title"]["romaji"], 52),
                   font=F, fill=P["text"])
            cnt = f"{e['progress']}/{tot or '?'}"
            d.text((W - PAD - F.getlength(cnt), y), cnt, font=F, fill=P["muted"])
            bar(d, PAD, y + LH + 2, W - 2 * PAD, frac * t)
            y += LH * 2
        return im

    frames, durs = typing(lambda: card(h, "watching"), cmd, y0)
    for i in range(1, steps + 1):
        frames.append(frame(i / steps))
        durs.append(60)
    durs[-1] = 9000
    save_gif(frames, durs, out / "watching.gif")


def genres_card(stats, out):
    g = stats["genres"]
    cmd = "anilist --genres"
    y0 = BAR + 30
    h = BAR + 30 + LH + 20 + max(len(g), 1) * LH + 30
    top = g[0]["count"] if g else 1
    bx = PAD + CW * 14
    bw = W - bx - PAD - CW * 5
    steps = 12

    def frame(t):
        im = card(h, "genres")
        d = ImageDraw.Draw(im)
        prompt(d, y0, cmd)
        for i, x in enumerate(g):
            y = y0 + LH + 20 + i * LH
            d.text((PAD, y), x["genre"].lower(), font=F, fill=P["text"])
            bar(d, bx, y + 12, bw, x["count"] / top * t)
            n = str(x["count"])
            d.text((W - PAD - F.getlength(n), y), n, font=F, fill=P["muted"])
        return im

    frames, durs = typing(lambda: card(h, "genres"), cmd, y0)
    for i in range(1, steps + 1):
        frames.append(frame(i / steps))
        durs.append(60)
    durs[-1] = 9000
    save_gif(frames, durs, out / "genres.gif")


def star(im, x, y, size, part):
    # JetBrains Mono has no star glyph, so stars are drawn as polygons.
    pts = []
    for i in range(10):
        r = size / 2 if i % 2 == 0 else size / 5
        a = math.pi / 2 + i * math.pi / 5
        pts.append((x + size / 2 + r * math.cos(a), y + size / 2 - r * math.sin(a)))
    ImageDraw.Draw(im).polygon(pts, fill=P["border"] if part < 1 else P["accent"])
    if 0 < part < 1:
        layer = Image.new("RGB", im.size, P["accent"])
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).polygon(pts, fill=255)
        ImageDraw.Draw(mask).rectangle((x + size * part, 0, im.width, im.height), fill=0)
        im.paste(layer, (0, 0), mask)


def scale_card(out):
    stars = [5, 4.5, 4, 3.5, 3, 2.5, 2, 1.5, 1, 0.5]
    y0 = BAR + 30
    im = card(BAR + 30 + LH + 20 + 5 * LH + 30, "scale")
    d = ImageDraw.Draw(im)
    prompt(d, y0, "cat scale.conf")
    for i, s in enumerate(stars):
        x = (PAD, W // 2 + 10)[i // 5]
        y = y0 + LH + 20 + (i % 5) * LH
        for k in range(5):
            star(im, x + k * 30, y + 6, 26, 1.0 if s >= k + 1 else (0.5 if s > k else 0.0))
        segs(d, x + CW * 11, y, [("= ", "muted"), (f"{int(s * 2):>2}", "text", FB),
                                 (" / 10", "muted")])
    save_png(im, out / "scale.png")


def link_buttons(out):
    bw, bh = 330, 64
    for label in ("github", "letterboxd", "source"):
        im = Image.new("RGB", (bw, bh), KEY)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, bw - 1, bh - 1), 14, fill=P["bg"], outline=P["border"], width=2)
        tw = F.getlength("~/" + label)
        segs(d, (bw - tw) / 2, 16, [("~/", "accent"), (label, "text")])
        save_png(im, out / f"link_{label}.png")


def footer(out, now):
    h = 70
    frames = []
    for i in range(2):
        im = Image.new("RGB", (W, h), KEY)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, W - 1, h - 1), 14, fill=P["bg"], outline=P["border"], width=2)
        x = segs(d, PAD, 16, [("exit 0", "accent", FB), ("  ·  last sync ", "muted"),
                              (now.strftime("%Y-%m-%d %H:%M UTC"), "text"),
                              ("  ·  auto-updated", "muted")])
        if i == 0:
            d.rectangle((x + 10, 22, x + 10 + CW * 0.9, 50), fill=P["accent"])
        frames.append(im)
    save_gif(frames, [600, 600], out / "footer.gif")


def render_all(response, out, now):
    out.mkdir(parents=True, exist_ok=True)
    stats, watching = parse(response)
    header(out)
    fetch_card(stats, watching, out)
    watching_card(watching, out)
    genres_card(stats, out)
    scale_card(out)
    link_buttons(out)
    footer(out, now)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "_site")
    ap.add_argument("--data", type=Path, help="saved API response instead of a live request")
    args = ap.parse_args()
    response = json.loads(args.data.read_text()) if args.data else fetch()
    render_all(response, args.out, datetime.now(timezone.utc))


if __name__ == "__main__":
    main()
