"""Builds the profile README's SVG cards into assets/v2.

Usage:  python build.py        (needs: pip install fonttools)

GitHub strips CSS and JS from a README but shows SVG files as images, so every
card is one self-contained SVG: fonts and pictures are embedded, and motion is
CSS inside the file. The painted scenes are flat pictures; everything that moves
(stars, signal on the wire, lantern, snow) is drawn on top of them here.

Overlay positions are in scene units, the painting's own grid: 1680 x 945 for
the wide scenes, 820 x 820 for the square ones. A phone card shows a crop of the
same painting, so the same overlay lines up in both.

To change a card, edit its text below, run this file, and commit. If GitHub
keeps showing an old image, bump VERSION and the paths in README.md.
"""
import base64
import io
import math
import random
import re
import xml.dom.minidom
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

VERSION = "v2"
ROOT = Path(__file__).parent
OUT = ROOT / "assets" / VERSION
FONT_FILES = {
    "display": "archivo-expanded-800.ttf",
    "sans": "plex-sans-400.ttf",
    "mono": "plex-mono-500.ttf",
}
FONTS = {k: TTFont(ROOT / "src/fonts" / f) for k, f in FONT_FILES.items()}

NAVY, CREAM, SOFT, DIM = "#0f2130", "#f6ead0", "#d3d8d2", "#a3b4b9"
ORANGE, GO = "#ff7a45", "#6fe3a5"
W, N = 846, 360  # card widths: the README column, and a phone

# Phone crops of the wide paintings, in scene units: x, y, width, height.
CROPS = {
    "hero": (937, 38, 688, 887), "caller": (60, 100, 720, 760), "sleeper": (790, 20, 800, 880),
    "galgotias": (60, 170, 700, 730), "climb": (640, 60, 960, 700),
}

STYLE = """
.rise{animation:rise 1s cubic-bezier(.22,1,.36,1) both}
@keyframes rise{from{transform:translateY(34%)}}
.in{animation:in .9s cubic-bezier(.22,1,.36,1) both}
@keyframes in{from{opacity:.4;transform:translateY(14px)}}
.beat{animation:beat 2.4s ease-in-out infinite}
@keyframes beat{50%{opacity:.25}}
.glow{animation:glow 2.8s ease-in-out infinite}
@keyframes glow{0%,100%{opacity:.35}35%{opacity:.95}50%{opacity:.6}70%{opacity:1}}
.snow{animation:snow 9s linear infinite}
@keyframes snow{0%{transform:translate(0,-40px);opacity:0}15%,80%{opacity:.8}100%{transform:translate(-26px,190px);opacity:0}}
.run{stroke-dasharray:5 95;animation:run 2.6s linear infinite}
@keyframes run{from{stroke-dashoffset:5}to{stroke-dashoffset:-95}}
.march{stroke-dasharray:3 13;animation:march 1.6s linear infinite}
@keyframes march{to{stroke-dashoffset:-16}}
.wave{transform-box:fill-box;transform-origin:center;animation:wave .9s ease-in-out infinite alternate}
@keyframes wave{to{transform:scaleY(.3)}}
.before{animation:before 9s infinite}
@keyframes before{0%,42%{opacity:1}46%,97%{opacity:0}}
.after{opacity:0;animation:after 9s infinite}
@keyframes after{0%,43%{opacity:0}47%,96%{opacity:1}}
.float{animation:float 6s ease-in-out infinite}
@keyframes float{50%{transform:translateY(-7px)}}
.grow{transform-box:fill-box;transform-origin:left;animation:grow 1.6s cubic-bezier(.22,1,.36,1) both}
@keyframes grow{from{transform:scaleX(.3)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


# ── Text and pictures ────────────────────────────────────────────────────
def measure(s, font, size, track=0.0):
    f = FONTS[font]
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    return sum(hmtx[cmap[ord(c)]][0] for c in s) * size / upm + track * len(s)


def wrap(s, font, size, width):
    lines, cur = [], ""
    for word in s.split():
        trial = f"{cur} {word}".strip()
        if cur and measure(trial, font, size) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


def webp(file):
    return "data:image/webp;base64," + base64.b64encode((ROOT / "src/img" / file).read_bytes()).decode()


class Svg:
    """Collects markup and remembers which glyphs each font needs."""

    def __init__(self, w, h):
        self.w, self.h, self.body, self.defs = w, h, [], []
        self.used = {k: set() for k in FONTS}

    def add(self, markup):
        self.body.append(markup)

    def text(self, x, y, s, font, size, fill, track=0.0, anchor="start", cls="", delay=0.0):
        width = measure(s, font, size, track)
        left = {"start": x, "middle": x - width / 2, "end": x - width}[anchor]
        assert left >= 0 and left + width <= self.w, f"text leaves the card: {s!r}"
        self.used[font] |= set(s)
        c = f"{font} {cls}".strip()
        wait = f' style="animation-delay:{delay:g}s"' if delay else ""
        self.add(
            f'<text x="{x:g}" y="{y:g}" class="{c}"{wait} font-size="{size:g}" fill="{fill}"'
            f' letter-spacing="{track:g}" text-anchor="{anchor}">{escape(s)}</text>'
        )
        return left + width

    def para(self, x, y, s, font, size, width, fill, lead=1.45, anchor="start"):
        for line in wrap(s, font, size, width):
            self.text(x, y, line, font, size, fill, anchor=anchor)
            y += size * lead
        return y

    def title(self, x, y, lines, size, lead=1.0):
        """Big lines that slide up from behind an invisible edge."""
        for i, line in enumerate(lines):
            n = len(self.defs)
            self.defs.append(f'<clipPath id="t{n}"><rect y="{y - size * .84:g}" width="{self.w}" height="{size * 1.08:g}"/></clipPath>')
            self.add(f'<g clip-path="url(#t{n})">')
            self.text(x, y, line, "display", size, CREAM, -size * .012, cls="rise", delay=.1 + i * .12)
            self.add("</g>")
            y += size * lead
        return y - size * lead

    def chip(self, x, y, s, cls="", dot=ORANGE, anchor="start"):
        w = measure(s, "mono", 13) + 36
        x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
        self.add(f'<g class="{cls}"><rect x="{x:g}" y="{y:g}" width="{w:g}" height="30" rx="15" fill="{NAVY}" fill-opacity=".88" stroke="{CREAM}" stroke-opacity=".22"/><circle class="beat" cx="{x + 16:g}" cy="{y + 15:g}" r="4" fill="{dot}"/>')
        self.text(x + 26, y + 19.5, s, "mono", 13, CREAM)
        self.add("</g>")

    def shade(self, x, y, w, h, x1, y1, x2, y2, stops):
        """A navy fade, so words stay readable on top of a painting."""
        n = len(self.defs)
        marks = "".join(f'<stop offset="{o}" stop-color="{NAVY}" stop-opacity="{a}"/>' for o, a in stops)
        self.defs.append(f'<linearGradient id="g{n}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{marks}</linearGradient>')
        self.add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="url(#g{n})"/>')

    def render(self):
        faces = []
        for name, chars in self.used.items():
            if not chars:
                continue
            opts = subset.Options(flavor="woff", layout_features=["kern"], notdef_outline=True)
            font = TTFont(ROOT / "src/fonts" / FONT_FILES[name], recalcTimestamp=False)
            sub = subset.Subsetter(opts)
            sub.populate(text="".join(sorted(chars)))
            sub.subset(font)
            font.flavor = "woff"
            buf = io.BytesIO()
            font.save(buf)
            faces.append(
                f"@font-face{{font-family:{name};src:url(data:font/woff;base64,"
                f"{base64.b64encode(buf.getvalue()).decode()}) format('woff')}}"
                f".{name}{{font-family:{name},{'monospace' if name == 'mono' else 'sans-serif'}}}"
            )
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w:g}" height="{self.h:g}"'
            f' viewBox="0 0 {self.w:g} {self.h:g}" fill="none">'
            f"<style>{''.join(faces)}{STYLE}</style>"
            f'<defs><clipPath id="card"><rect width="{self.w:g}" height="{self.h:g}" rx="22"/></clipPath>'
            '<radialGradient id="warm"><stop stop-color="#ffd9a0" stop-opacity=".9"/><stop offset=".35" stop-color="#ff9a4d" stop-opacity=".45"/><stop offset="1" stop-color="#ff7a30" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="hot"><stop stop-color="#fff2d8"/><stop offset=".3" stop-color="#ff6a2a" stop-opacity=".9"/><stop offset="1" stop-color="#ff4f00" stop-opacity="0"/></radialGradient>'
            f"{''.join(self.defs)}</defs>"
            f'<g clip-path="url(#card)"><rect width="{self.w:g}" height="{self.h:g}" fill="{NAVY}"/>{"".join(self.body)}</g>'
            f'<rect x=".5" y=".5" width="{self.w - 1:g}" height="{self.h - 1:g}" rx="21.5" stroke="{CREAM}" stroke-opacity=".16"/></svg>\n'
        )


# ── Things that move on top of a painting (scene units) ──────────────────
def stars(seed, boxes):
    rnd, out = random.Random(seed), []
    for x, y, w, h, n in boxes:
        for _ in range(n):
            out.append(f'<circle class="beat" style="animation-delay:-{rnd.uniform(0, 5):.1f}s;animation-duration:{rnd.uniform(2.4, 5.5):.1f}s" cx="{x + rnd.random() * w:.0f}" cy="{y + rnd.random() * h:.0f}" r="{rnd.choice((1.6, 2, 2.6))}" fill="{CREAM}"/>')
    return "".join(out)


def snow(seed, x, y, w, h, n, r=2.6):
    rnd = random.Random(seed)
    return "".join(f'<circle class="snow" style="animation-delay:-{rnd.uniform(0, 9):.1f}s;animation-duration:{rnd.uniform(6, 11):.1f}s" cx="{x + rnd.random() * w:.0f}" cy="{y + rnd.random() * h:.0f}" r="{r * rnd.uniform(.6, 1.2):.1f}" fill="#fff"/>' for _ in range(n))


def glow(x, y, r, fill="warm", secs=2.8, delay=0.0, cls="glow"):
    return f'<circle class="{cls}" style="animation-duration:{secs}s;animation-delay:-{delay}s" cx="{x}" cy="{y}" r="{r}" fill="url(#{fill})"/>'


def arcs(x, y, radii, a0, a1, width=4, secs=2.4):
    """Radio waves: arcs around a point, lit one after the other."""
    out = []
    for i, r in enumerate(radii):
        p = [(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in (a0, a1)]
        out.append(f'<path class="beat" style="animation-duration:{secs}s;animation-delay:{i * .22 - secs:.2f}s" d="M{p[0][0]:.1f} {p[0][1]:.1f}A{r} {r} 0 0 1 {p[1][0]:.1f} {p[1][1]:.1f}" stroke="{ORANGE}" stroke-width="{width}" stroke-linecap="round"/>')
    return "".join(out)


# Traced from the painting: the right-hand wire, booth to cottage.
WIRE = "M720 195L740 260L760 315L780 362L800 402L840 458L880 495L934 522L945 550L960 590L980 618L1000 638L1040 658L1074 664L1100 705L1130 728L1160 736L1186 737L1220 768L1250 777L1274 773L1300 790L1330 796L1360 801L1390 797L1405 790L1440 800"


def hero_life():
    lamps = [(1316, 567), (1328, 566), (1340, 564), (1351, 562), (1213, 592), (1337, 588), (1349, 586), (1218, 626), (1237, 621), (1256, 617), (1346, 604), (1358, 602)]
    town = [(868, 737), (985, 718), (1012, 718), (1064, 716), (858, 798), (904, 783), (938, 782), (967, 797), (987, 784), (928, 820)]
    return (
        stars("hero", [(40, 330, 920, 150, 16), (1080, 190, 260, 150, 7), (1380, 20, 260, 80, 4)])
        + f'<path class="run" pathLength="100" d="M1245 140L1200 168L1160 195L1120 232L1085 270L1060 310L1040 350L1022 400L1010 450" stroke="#fffaf0" stroke-linejoin="round" stroke-width="10" stroke-linecap="round" opacity=".75"/>'
        + glow(1246, 140, 30, "hot", .5)
        + arcs(1458, 118, (34, 58, 82), 178, 262)
        + "".join(f'<circle class="beat" style="animation-duration:{1.1 + i % 4 * .45:.2f}s;animation-delay:-{i * .37:.2f}s" cx="{x}" cy="{y}" r="4.5" fill="#fff1d0"/>' for i, (x, y) in enumerate(lamps))
        + "".join(glow(x, y, 13, "warm", 3 + i % 3, i * .7) for i, (x, y) in enumerate(town))
    )


def caller_life():
    return (
        stars("caller", [(760, 30, 190, 330, 9), (300, 60, 380, 60, 4)])
        + f'<path class="run" pathLength="100" d="{WIRE}" stroke="#fff4dc" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
        + f'<path class="run" style="animation-delay:-1.3s" pathLength="100" d="{WIRE}" stroke="#fff4dc" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
        + f'<g class="before">{arcs(1464, 782, (24, 42, 60), 225, 315, 5, 1)}</g>'
        + f'<g class="after">{glow(1442, 826, 46, "warm", 3)}{glow(1472, 828, 46, "warm", 3, 1)}</g>'
    )


def sleeper_life():
    return (
        glow(1274, 314, 58, "hot", 4.2) + glow(1126, 652, 120, "warm", 3.1)
        + snow("ice", 700, 60, 420, 640, 16) + snow("pod", 1190, 200, 300, 420, 12)
    )


def galgotias_life():
    return (
        snow("ride", 30, 120, 760, 620, 26, 4) + glow(946, 822, 26, "warm", 3) + glow(1000, 824, 22, "warm", 3.4, 1)
        + "".join(f'<path class="beat" style="animation-duration:.9s;animation-delay:-{i * .27:.2f}s" d="M{x} {y}h{w}" stroke="#fff7e6" stroke-width="3.5" stroke-linecap="round"/>' for i, (x, y, w) in enumerate(((40, 498, 96), (72, 566, 78), (150, 690, 60), (96, 330, 54))))
    )


def climb_life():
    return (
        stars("climb", [(1080, 30, 200, 60, 4), (1000, 180, 240, 150, 6), (1540, 20, 120, 160, 4), (60, 440, 260, 60, 3)])
        + "".join(glow(x, y, r, "warm", 3 + i * .4, i) for i, (x, y, r) in enumerate(((238, 850, 74), (552, 742, 64), (826, 652, 54), (1432, 222, 46))))
        + glow(1432, 113, 46, "warm", 2.2)
        + f'<path class="march" d="M1196 498C1262 418 1320 330 1400 250" stroke="{ORANGE}" stroke-width="6" stroke-linecap="round"/>'
    )


def designkata_life():
    return "".join(glow(x, y, r, "warm", 3 + i * .5, i * .8) for i, (x, y, r) in enumerate(((133, 102, 74), (250, 160, 54), (322, 178, 44), (724, 40, 84), (676, 124, 56)))) + stars("dojo", [(420, 170, 210, 110, 8)])


def argus_life():
    # each lens: centre, then half width and half height
    eyes = [(528, 223, 8, 12), (549, 212, 7, 10), (573, 223, 7, 10), (553, 236, 7, 10), (530, 255, 9, 13), (558, 262, 9, 13), (575, 248, 8, 12), (590, 242, 5, 8), (598, 266, 7, 10), (582, 277, 8, 12), (547, 287, 9, 12), (569, 285, 5, 7), (601, 292, 6, 9), (565, 306, 5, 8), (583, 304, 8, 12)]
    pts = "M551 139L614 153L625 113M614 153L663 212"
    return (
        stars("dome", [(470, 20, 90, 90, 5), (640, 120, 100, 210, 9)])
        + "".join(f'<ellipse class="beat" style="animation-duration:3s;animation-delay:-{i * .2:.1f}s" cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" transform="rotate(-25 {x} {y})" fill="#ffe7b8" fill-opacity=".85"/>' for i, (x, y, rx, ry) in enumerate(eyes))
        + f'<path class="run" pathLength="100" d="{pts}" stroke="#ffd9b0" stroke-width="3" stroke-linecap="round"/>'
        + "".join(glow(x, y, 20, "hot", 2.4, i * .5) for i, (x, y) in enumerate(((551, 139), (614, 153), (625, 113), (663, 212))))
    )


def resume_life():
    return (
        '<clipPath id="pane"><rect x="60" y="114" width="126" height="186"/></clipPath>'
        f'<g clip-path="url(#pane)">{snow("post", 62, 100, 150, 150, 18, 2.6)}</g>' + glow(287, 128, 66, "warm", 3.3) + glow(600, 236, 96, "warm", 5)
    )


def rag_life():
    return glow(464, 484, 104, "warm", 3.2) + glow(732, 243, 66, "warm", 6) + stars("lib", [(680, 200, 120, 150, 7)])


LIFE = {k[:-5]: f for k, f in list(globals().items()) if k.endswith("_life")}


def art(s, key, y=0.0, crop=(0, 0, 1680, 945), file=None):
    """Places a painting across the card and its moving parts on top. Returns its bottom edge."""
    cx, cy, cw, ch = crop
    k = s.w / cw
    n = len(s.defs)
    s.defs.append(f'<clipPath id="a{n}"><rect x="{cx}" y="{cy}" width="{cw}" height="{ch}"/></clipPath>')
    s.add(
        f'<g transform="translate({-cx * k:.3f} {y - cy * k:.3f}) scale({k:.5f})" clip-path="url(#a{n})">'
        f'<image href="{webp(file)}" x="{cx}" y="{cy}" width="{cw}" height="{ch}" preserveAspectRatio="none"/>{LIFE[key]()}</g>'
    )
    return y + ch * k


# ── Hero ─────────────────────────────────────────────────────────────────
TAGLINE = "I build AI agents that hold up outside the demo."


def hero(narrow):
    if narrow:
        s = Svg(N, 640)
        end = art(s, "hero", 0, CROPS["hero"], file="hero-narrow.webp")
        s.shade(0, end - 190, N, 191, 0, 0, 0, 1, ((0, 0), (.75, .97), (1, 1)))
        y = s.title(21, 446, ["DEVANK", "SRIVASTAVA."], 35, 1.02)
        y = s.para(22, y + 38, TAGLINE, "sans", 20, N - 44, CREAM, 1.35)
        s.text(22, y + 14, "AI AGENTS · VOICE AI · FULL-STACK", "mono", 12, ORANGE, .9)
        s.h = round(y + 42)
        return s
    s = Svg(W, 550)
    art(s, "hero", 74, file="hero-wide.webp")
    s.shade(0, 73, W, 70, 0, 0, 0, 1, ((0, 1), (1, 0)))
    s.add(f'<g transform="scale(.5036)">{stars("top", [(1230, 20, 420, 120, 9), (760, 30, 380, 70, 4)])}</g>')
    s.text(36, 40, "// MISSION CONTROL", "mono", 13, SOFT, 1.8)
    y = s.title(34, 110, ["DEVANK", "SRIVASTAVA."], 62, .97)
    s.add('<g class="in" style="animation-delay:.45s">')
    s.para(36, y + 46, TAGLINE, "sans", 23, 330, CREAM, 1.36)
    s.add("</g>")
    s.text(36, 514, "AI AGENTS · VOICE AI · FULL-STACK", "mono", 14, ORANGE, 1.6)
    return s


# ── The three big stories ────────────────────────────────────────────────
def head(s, x, y, kind, status):
    end = s.text(x, y, kind, "mono", 13, ORANGE, 1.2)
    s.add(f'<circle class="beat" cx="{end + 14:g}" cy="{y - 4.5:g}" r="4" fill="{GO}"/>')
    s.text(end + 25, y, status, "mono", 13, SOFT)


def foot(s, pad, stack, action, narrow, solid=None):
    """Last line of a card: what it is made of, and where the click goes."""
    if narrow:
        s.text(pad, s.h - 54, stack, "mono", 13, DIM)
        s.text(pad, s.h - 24, action + " →", "mono", 14, ORANGE)
    else:
        top, solid = s.h - 110, solid or s.h  # solid: where the painting stops, so its edge never shows
        s.shade(0, top, s.w, 110, 0, 0, 0, 1, ((0, 0), (round((solid - top) / 110 * .6, 2), .8), (round((solid - top) / 110 - .02, 2), .97 if solid == s.h else 1)))
        s.text(pad, s.h - 26, stack, "mono", 14, SOFT)
        s.text(s.w - pad - 32, s.h - 26, action + " →", "mono", 14, ORANGE, anchor="end")


CALLER = "It dials a real phone number and holds the conversation. The model session opens while the phone is still ringing, so it is ready at pick-up."


def caller(narrow):
    meta = ("LiveKit · Gemini Live · FastAPI", "Read the case study")
    if narrow:
        s = Svg(N, 0)
        end = art(s, "caller", 0, CROPS["caller"], file="caller-narrow.webp")
        s.shade(0, end - 110, N, 111, 0, 0, 0, 1, ((0, 0), (.9, 1), (1, 1)))
        head(s, 22, end + 4, "VOICE AI", "Shipped")
        y = s.title(21, end + 48, ["Caller Agent"], 35)
        y = s.para(22, y + 34, CALLER, "sans", 17, N - 44, SOFT, 1.5)
        s.h = round(y + 74)
        foot(s, 22, *meta, True)
        return s
    s = Svg(W, 530)
    art(s, "caller", 54, file="caller-wide.webp")
    s.shade(0, 53, W, 60, 0, 0, 0, 1, ((0, 1), (1, 0)))
    x = 500
    head(s, x, 46, "VOICE AI", "Shipped")
    y = s.title(x - 2, 110, ["Caller", "Agent"], 58, .98)
    s.para(x, y + 40, CALLER, "sans", 17, 312, SOFT, 1.5)
    cx, cy = 1464 * W / 1680, 54 + 700 * W / 1680
    s.chip(cx, cy - 34, "ringing", "before", anchor="middle")
    s.chip(cx, cy - 34, "hello?", "after", GO, anchor="middle")
    s.chip(484, 316, "model session open", "before")
    foot(s, 36, *meta, False)
    return s


SLEEPER = "I hid a backdoor in a small model, then tried to train it out. My prediction went into git before the result did. It was wrong, and I published the miss."


def sleeper_result(s, x, y, w):
    """The two measured rates, then the prediction they broke."""
    for i, (pct, label) in enumerate(((86, "fired after poisoning"), (8, "after clean training"))):
        cx = x + i * (w / 2 + 6)
        s.text(cx - 1, y, f"{pct}%", "display", 40, CREAM)
        s.add(f'<rect x="{cx:g}" y="{y + 13}" width="{w / 2 - 14:g}" height="7" rx="3.5" fill="{CREAM}" fill-opacity=".18"/><rect class="grow" style="animation-delay:{.3 + i * .5:g}s" x="{cx:g}" y="{y + 13}" width="{(w / 2 - 14) * pct / 100:g}" height="7" rx="3.5" fill="#ff5a1f"/>')
        s.para(cx, y + 40, label, "sans", 15, w / 2 - 14, SOFT, 1.3)
    return y + 60


def sleeper(narrow):
    meta = ("PyTorch · LoRA · Qwen2.5-0.5B", "Read the code")
    if narrow:
        s = Svg(N, 0)
        end = art(s, "sleeper", 0, CROPS["sleeper"], file="sleeper-narrow.webp")
        s.shade(0, end - 110, N, 111, 0, 0, 0, 1, ((0, 0), (.9, 1), (1, 1)))
        head(s, 22, end + 4, "AI SAFETY", "Published code")
        y = s.title(21, end + 46, ["Sleeper Agents"], 32)
        y = s.para(22, y + 34, SLEEPER, "sans", 17, N - 44, SOFT, 1.5)
        y = sleeper_result(s, 22, y + 34, N - 44)
        y = s.para(22, y + 34, "I predicted at least 60% of it would survive. 9.3% did.", "sans", 16, N - 44, ORANGE, 1.45)
        s.h = round(y + 74)
        foot(s, 22, *meta, True)
        return s
    s = Svg(W, 560)
    end = art(s, "sleeper", 42, file="sleeper-wide.webp")
    s.shade(0, 41, W, 56, 0, 0, 0, 1, ((0, 1), (1, 0)))
    s.shade(0, 0, 470, 560, 0, 0, 1, 0, ((0, .8), (.7, .62), (1, 0)))
    head(s, 36, 46, "AI SAFETY RESEARCH", "Published code")
    y = s.title(34, 110, ["Sleeper", "Agents"], 60, .98)
    y = s.para(36, y + 38, SLEEPER, "sans", 17, 336, SOFT, 1.5)
    y = sleeper_result(s, 36, y + 40, 330)
    s.para(36, y + 28, "I predicted at least 60% of it would survive. 9.3% did.", "sans", 16, 320, ORANGE, 1.4)
    foot(s, 36, *meta, False, end)
    return s


def browser(s, x, y, w):
    """The real dashboard in a plain window frame."""
    h, n = w / 2, len(s.defs)
    s.defs.append(f'<clipPath id="b{n}"><rect x="{x}" y="{y}" width="{w}" height="{h + 26:g}" rx="12"/></clipPath>')
    dots = "".join(f'<circle cx="{x + 16 + i * 13}" cy="{y + 13}" r="4" fill="{c}"/>' for i, c in enumerate(("#ff7a45", "#f2c879", "#6fb7a5")))
    s.add(f'<g clip-path="url(#b{n})"><rect x="{x}" y="{y}" width="{w}" height="{h + 26:g}" fill="#16222c"/>{dots}<image href="{webp("gu-dashboard.webp")}" x="{x}" y="{y + 26}" width="{w}" height="{h:g}"/></g><rect x="{x}" y="{y}" width="{w}" height="{h + 26:g}" rx="12" stroke="{CREAM}" stroke-opacity=".3"/>')


def phone(s, x, y, w):
    h, n = w * 595 / 275, len(s.defs)
    s.defs.append(f'<clipPath id="p{n}"><rect x="{x}" y="{y}" width="{w}" height="{h:g}" rx="15"/></clipPath>')
    s.add(f'<g class="float"><rect x="{x - 6}" y="{y - 6}" width="{w + 12}" height="{h + 12:g}" rx="21" fill="#16222c" stroke="{CREAM}" stroke-opacity=".45"/><image href="{webp("gu-phone.webp")}" x="{x}" y="{y}" width="{w}" height="{h:g}" clip-path="url(#p{n})"/></g>')


def galgotias(narrow):
    meta = ("Next.js · TypeScript · Supabase", "Open the app")
    if narrow:
        s = Svg(N, 0)
        end = art(s, "galgotias", 0, CROPS["galgotias"], file="galgotias-narrow.webp")
        s.shade(0, end - 110, N, 111, 0, 0, 0, 1, ((0, 0), (.9, 1), (1, 1)))
        head(s, 22, end + 4, "PRODUCT", "Live")
        y = s.title(21, end + 48, ["GalgotiasLife"], 35)
        y = s.para(22, y + 34, "Know which classes you can still afford to miss. An attendance app for Galgotias students that works offline too.", "sans", 17, N - 44, SOFT, 1.5)
        browser(s, 22, round(y + 6), N - 44)
        s.h = round(y + 6 + 26 + (N - 44) / 2 + 98)
        foot(s, 22, *meta, True)
        return s
    s = Svg(W, 560)
    s.add(f'<rect width="{W}" height="110" fill="#2b5e6e"/>')
    art(s, "galgotias", 84, file="galgotias-wide.webp")
    s.shade(0, 0, W, 240, 0, 0, 0, 1, ((0, .82), (.5, .5), (1, 0)))
    head(s, 36, 44, "PRODUCT", "Live")
    y = s.title(34, 102, ["GalgotiasLife"], 54)
    s.para(36, y + 32, "Know which classes you can still afford to miss.", "sans", 19, 700, CREAM)
    s.add('<g class="in" style="animation-delay:.3s">')
    browser(s, 372, 164, 412)
    s.add("</g>")
    phone(s, 700, 270, 110)
    foot(s, 36, *meta, False)
    return s


# ── Four posters, two per row on a laptop, one per row on a phone ────────
POSTERS = {
    "designkata": ("AI DEV TOOL", "DesignKata", "System design practice. The AI reviewer has to quote your own words, and code checks every quote."),
    "argus": ("RESEARCH AGENTS", "Argus", "Turns AI papers and repos into short cited briefs. A critic agent sends weak claims back."),
    "resume": ("HR TOOL", "Resume Intelligence", "The model quotes the resume. Versioned code does the scoring. People make the decision."),
    "rag": ("EVALS", "RAG on trial", "Cited answers from 17 documents, and an LLM judge whose biases I measured before and after fixing."),
}


def poster(key):
    kind, title, text = POSTERS[key]
    s = Svg(418, 556)
    end = art(s, key, 0, (0, 0, 750, 750), file=f"{key}.webp")
    s.shade(0, end - 96, s.w, 97, 0, 0, 0, 1, ((0, 0), (.7, .86), (1, 1)))
    s.text(26, 413, kind, "mono", 13, ORANGE, 1.2)
    y = s.title(25, 452, [title], 28)
    s.para(26, y + 32, text, "sans", 16.5, s.w - 52, SOFT, 1.45)
    s.text(s.w - 26, 413, "Code →", "mono", 13, CREAM, anchor="end")
    return s


# ── The climb ────────────────────────────────────────────────────────────
CAMPS = [
    ("JUN 2025", "Full-stack intern, Orygin AI"),
    ("MAR 2026", "Back at Orygin AI as a forward deployed engineer intern"),
    ("AUG 2026", "Published my first research replication"),
    ("MAY 2028", "B.Tech in Computer Science (AI)"),
]


def climb(narrow):
    if narrow:
        s = Svg(N, 0)
        end = art(s, "climb", 0, CROPS["climb"], file="climb-narrow.webp")
        s.shade(0, end - 90, N, 91, 0, 0, 0, 1, ((0, 0), (.9, 1), (1, 1)))
        y = s.title(21, end + 30, ["Camp by camp."], 32) + 46
        for i, (when, what) in enumerate(reversed(CAMPS)):
            s.add(f'<path d="M30 {y - 1:g}l9 -14l9 14z" fill="#ff5a1f"/>')
            s.text(64, y, when, "mono", 13, ORANGE, 1)
            top, y = y, s.para(64, y + 24, what, "sans", 17, N - 86, CREAM if i else SOFT, 1.4) + 18
            if i < 3:
                s.add(f'<path class="march" d="M39 {y - 22:g}V{top + 8:g}" stroke="{CREAM}" stroke-opacity=".45" stroke-width="2.5" stroke-linecap="round"/>')
        s.h = round(y + 2)
        return s
    s = Svg(W, 530)
    dy, k = 54, W / 1680
    art(s, "climb", dy, file="climb-wide.webp")
    s.shade(0, dy - 1, W, 60, 0, 0, 0, 1, ((0, 1), (1, 0)))
    s.title(34, 88, ["Camp", "by camp."], 58, .98)
    # label x, first line y, width, tent top in scene units
    spots = [(36, 334, 130, 206, 786), (196, 270, 172, 524, 694), (384, 206, 160, 800, 610), (664, 84, 165, 1398, 214)]
    for (when, what), (x, y, w, tx, ty) in zip(CAMPS, spots):
        last = x == 664
        ax, anchor = (x, "end") if last else (x, "start")
        s.text(ax, y, when, "mono", 13, ORANGE, 1, anchor=anchor)
        end = s.para(ax, y + 21, what, "sans", 15.5, w, CREAM, 1.32, anchor)
        px, py = tx * k, dy + ty * k
        if not last:
            s.add(f'<path d="M{px:g} {end - 10:g}V{py - 5:g}" stroke="{CREAM}" stroke-opacity=".55" stroke-dasharray="2 5" stroke-linecap="round"/>')
    return s


# ── Buttons and tools ────────────────────────────────────────────────────
def button(label):
    s = Svg(200, 52)
    s.add(f'<rect x="8" y="8" width="184" height="36" rx="10" fill="#17303f"/><circle class="beat" cx="27" cy="26" r="5" fill="#ff5a1f"/>')
    s.text(44, 31.5, label, "mono", 16, CREAM)
    s.text(178, 31.5, "→", "mono", 16, ORANGE, anchor="end")
    return s


STACK = ["Python", "TypeScript", "FastAPI", "Next.js", "React", "LangGraph", "LiveKit", "Gemini Live", "PyTorch", "Hugging Face", "LoRA", "PostgreSQL", "Supabase", "MongoDB", "LanceDB", "C++"]


def tools(narrow):
    s = Svg(N if narrow else W, 64)
    size, gap = 16, 48
    widths = [measure(n, "mono", size) + gap for n in STACK]
    loop = sum(widths)
    s.used["mono"] |= set("".join(STACK))
    s.defs.append(
        '<linearGradient id="e"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".1" stop-color="#fff"/><stop offset=".9" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        f'<mask id="m"><rect width="{s.w}" height="64" fill="url(#e)"/></mask>'
    )
    items, x = [], 30.0
    for name, wd in zip(STACK * 2, widths * 2):
        items.append(f'<text class="mono" x="{x:.1f}" y="38" font-size="{size}" fill="{CREAM}">{escape(name)}</text><circle cx="{x + wd - gap / 2:.1f}" cy="32" r="3" fill="#ff5a1f"/>')
        x += wd
    s.add(f'<style>.roll{{animation:roll {loop / 38:.0f}s linear infinite}}@keyframes roll{{to{{transform:translateX(-{loop:.1f}px)}}}}</style><g mask="url(#m)"><g class="roll">{"".join(items)}</g></g>')
    return s


# ── Build and check ──────────────────────────────────────────────────────
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    files = {f"{f.__name__}-{'narrow' if n else 'wide'}": f(n) for f in (hero, caller, sleeper, galgotias, climb, tools) for n in (False, True)}
    files |= {key: poster(key) for key in POSTERS}
    files |= {f"go-{label.lower()}": button(label) for label in ("Portfolio", "LinkedIn", "Email")}
    for name, svg in files.items():
        out = svg.render()
        xml.dom.minidom.parseString(out)  # GitHub shows a broken image for invalid XML
        assert not re.search(r'(?:href="|url\()https?:', out), f"{name} loads something external"
        (OUT / f"{name}.svg").write_text(out, encoding="utf-8", newline="\n")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    linked = set(re.findall(rf"assets/{VERSION}/([\w-]+)\.svg", readme))
    assert linked == set(files), f"README and assets differ: {linked ^ set(files)}"
    total = sum(f.stat().st_size for f in OUT.glob("*.svg"))
    print(f"{len(files)} cards, {total / 1024:.0f} KB, all linked from README.md")


if __name__ == "__main__":
    main()
