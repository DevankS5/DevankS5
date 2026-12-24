"""Builds the profile README's SVG cards into assets/v1.

Usage:  python build.py        (needs: pip install fonttools)

GitHub strips CSS and JS from a README but shows SVG files as images, so every
card is one self-contained SVG: fonts and pictures are embedded, and motion is
CSS inside the file. Entrances start partly visible, so a client that shows only
the first frame still shows the content. Each card is drawn four times: wide or narrow (phones),
dark or light. The README picks one with <picture>.

To change a card, edit its text below, run this file, and commit. If GitHub
keeps showing an old image, bump VERSION and the paths in README.md.
"""
import base64
import io
import math
import re
import xml.dom.minidom
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

VERSION = "v1"
ROOT = Path(__file__).parent
OUT = ROOT / "assets" / VERSION
FONT_FILES = {
    "display": "archivo-expanded-800.ttf",
    "sans": "plex-sans-400.ttf",
    "mono": "plex-mono-500.ttf",
}
FONTS = {k: TTFont(ROOT / "src/fonts" / f) for k, f in FONT_FILES.items()}

DARK = dict(
    name="dark", panel="#0f0f11", inset="#17171b", line="#2b2a2b", fg="#edeae4",
    fg2="#b4afa6", fg3="#8d8881", accent="#ff5a1f", accent_text="#ff6a33",
    soft="#3a2118", go="#5be49b",
)
LIGHT = dict(
    name="light", panel="#f7f4ee", inset="#ebe6dc", line="#d9d3c7", fg="#161412",
    fg2="#4d4842", fg3="#69635b", accent="#ff5a1f", accent_text="#b93a07",
    soft="#ffd3bf", go="#0f7a45",
)

STYLE = """
.rise{animation:rise 1s cubic-bezier(.22,1,.36,1) both}
@keyframes rise{from{transform:translateY(38%)}}
.in{animation:in .8s cubic-bezier(.22,1,.36,1) both}
@keyframes in{from{opacity:.4;transform:translateY(12px)}}
.fade{animation:fade 1.4s ease both}
@keyframes fade{from{opacity:.4}}
.beat{animation:beat 2.4s ease-in-out infinite}
@keyframes beat{50%{opacity:.35}}
.grow{transform-box:fill-box;transform-origin:left;animation:grow 1.4s cubic-bezier(.22,1,.36,1) both}
@keyframes grow{from{transform:scaleX(.3)}}
.wave{transform-box:fill-box;transform-origin:center;animation:wave 1.1s ease-in-out infinite alternate}
@keyframes wave{to{transform:scaleY(.35)}}
.ring{animation:ring 1s ease-in-out infinite}
@keyframes ring{50%{opacity:.35}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


# ── Text ─────────────────────────────────────────────────────────────────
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


class Svg:
    """Collects markup and remembers which glyphs each font needs."""

    def __init__(self, w, h=0):
        self.w, self.h, self.body, self.defs = w, h, [], []
        self.used = {k: set() for k in FONTS}

    def add(self, markup):
        self.body.append(markup)

    def text(self, x, y, s, font, size, fill, track=0.0, anchor="start", cls=""):
        width = measure(s, font, size, track)
        left = {"start": x, "middle": x - width / 2, "end": x - width}[anchor]
        assert left >= 0 and left + width <= self.w, f"text leaves the card: {s!r}"
        self.used[font] |= set(s)
        c = f"{font} {cls}".strip()
        self.add(
            f'<text x="{x:g}" y="{y:g}" class="{c}" font-size="{size:g}" fill="{fill}"'
            f' letter-spacing="{track:g}" text-anchor="{anchor}">{escape(s)}</text>'
        )
        return left + width

    def para(self, x, y, s, font, size, width, fill, lead=1.45):
        for line in wrap(s, font, size, width):
            self.text(x, y, line, font, size, fill)
            y += size * lead
        return y

    def image(self, file, x, y, w, h, extra=""):
        data = base64.b64encode((ROOT / "src/img" / file).read_bytes()).decode()
        self.add(
            f'<image href="data:image/webp;base64,{data}" x="{x:g}" y="{y:g}"'
            f' width="{w:g}" height="{h:g}" preserveAspectRatio="xMidYMin slice" {extra}/>'
        )

    def render(self):
        faces = []
        for name, chars in self.used.items():
            if not chars:
                continue
            opts = subset.Options(flavor="woff", layout_features=["kern"], notdef_outline=True)
            font = TTFont(ROOT / "src/fonts" / FONT_FILES[name])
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
            f"<style>{''.join(faces)}{STYLE}</style><defs>{''.join(self.defs)}</defs>"
            f"{''.join(self.body)}</svg>\n"
        )


def panel(s, t, r=20):
    s.body.insert(0, (
        f'<rect x=".5" y=".5" width="{s.w - 1:g}" height="{s.h - 1:g}" rx="{r}"'
        f' fill="{t["panel"]}" stroke="{t["line"]}"/>'
    ))


# ── Hero ─────────────────────────────────────────────────────────────────
def hero(narrow):
    t = DARK  # the portrait has a black backdrop, so the hero is dark in both themes
    w, h, pad = (360, 486, 22) if narrow else (840, 440, 36)
    s = Svg(w, h)
    pw = 300 if narrow else 372
    px, py = (w - pw + 26, 14) if narrow else (w - pw - 6, 0)
    s.defs.append(
        f'<clipPath id="card"><rect width="{w}" height="{h}" rx="20"/></clipPath>'
        '<radialGradient id="glow"><stop stop-color="#ff4f00" stop-opacity=".38"/>'
        '<stop offset="1" stop-color="#ff4f00" stop-opacity="0"/></radialGradient>'
        '<linearGradient id="floor" x1="0" y1="0" x2="0" y2="1"><stop offset=".35" stop-color="#09090a" stop-opacity="0"/>'
        '<stop offset=".95" stop-color="#09090a"/></linearGradient>'
    )
    s.add(f'<g clip-path="url(#card)"><rect width="{w}" height="{h}" fill="#09090a"/>')
    for gx in range(0, w, 56):
        s.add(f'<path d="M{gx} 0V{h}" stroke="#edeae4" stroke-opacity=".045"/>')
    s.add(f'<ellipse class="beat" style="animation-duration:7s" cx="{px + pw * .55:g}" cy="{h * .42:g}" rx="{pw * .8:g}" ry="{h * .55:g}" fill="url(#glow)"/>')
    s.image("portrait.webp", px, py, pw, pw * 1.25, 'class="fade" style="mix-blend-mode:lighten"')
    s.add(f'<rect width="{w}" height="{h}" fill="url(#floor)"/>')

    s.text(pad, 38, "// MISSION CONTROL", "mono", 12, t["fg3"], 1.6)
    size, y = (35.4, 322) if narrow else (74, 262)
    for i, line in enumerate(("DEVANK", "SRIVASTAVA")):
        s.defs.append(f'<clipPath id="l{i}"><rect x="0" y="{y - size * .86:g}" width="{w}" height="{size * .94:g}"/></clipPath>')
        dot = f'<tspan fill="{t["accent"]}" class="beat">.</tspan>' if i else ""
        s.used["display"] |= set(line + ".")
        s.add(
            f'<g clip-path="url(#l{i})"><text class="display rise" style="animation-delay:{.15 + i * .12:g}s"'
            f' x="{pad - 2}" y="{y:g}" font-size="{size}" letter-spacing="-1" fill="{t["fg"]}">{line}{dot}</text></g>'
        )
        assert pad + measure(line + ".", "display", size, -1) < w, "name leaves the hero"
        y += size * .93
    y += -size * .93 + (32 if narrow else 40)
    s.add('<g class="in" style="animation-delay:.5s">')
    s.text(pad, y, "AI AGENTS · VOICE AI · FULL-STACK", "mono", 12 if narrow else 13, t["accent_text"], 1.2 if narrow else 1.8)
    s.para(pad, y + (30 if narrow else 34), "I build AI agents that hold up outside the demo.", "sans", 19 if narrow else 20, w - 2 * pad, t["fg"], 1.35)
    s.add("</g></g>")
    s.add(f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="20" stroke="#edeae4" stroke-opacity=".14"/>')
    return s


# ── Project visuals: one idea each ───────────────────────────────────────
def caller_visual(s, t, x, y, w, h):
    """The model session opens during ring time, so it is ready at pick-up."""
    left, right = x + 20, x + w - 20
    pick = left + (right - left) * .56
    s.text(left, y + 30, "HOW A CALL STARTS", "mono", 12, t["fg3"], 1.2)
    phone, model = y + 96, y + 182
    s.text(left, phone - 26, "Phone", "sans", 15, t["fg"])
    s.text(left, model - 26, "Model", "sans", 15, t["fg"])
    n, gap = 4, 8
    bw = (pick - left - gap * n) / n
    for i in range(n):
        s.add(f'<rect class="ring" style="animation-delay:{i * .18:g}s" x="{left + i * (bw + gap):g}" y="{phone - 14}" width="{bw:g}" height="28" rx="6" fill="{t["fg3"]}" fill-opacity=".45"/>')
    s.add(f'<rect x="{pick:g}" y="{phone - 14}" width="{right - pick:g}" height="28" rx="6" fill="{t["fg"]}"/>')
    s.text((pick + right) / 2, phone + 5, "answered", "mono", 13, t["panel"], anchor="middle")
    start = left + bw * .7
    s.add(f'<rect class="grow" style="animation-delay:.4s;animation-duration:2.2s" x="{start:g}" y="{model - 14}" width="{pick - start - gap:g}" height="28" rx="6" fill="{t["soft"]}" stroke="{t["accent"]}"/>')
    s.text((start + pick - gap) / 2, model + 5, "connecting", "mono", 13, t["accent_text"], anchor="middle")
    bars = int((right - pick) // 9)
    for i in range(bars):
        bh = 8 + 26 * abs(math.sin(i * 1.7) * math.cos(i * .6))
        s.add(f'<rect class="wave" style="animation-delay:-{(i * 37 % 110) / 100:g}s" x="{pick + i * 9:g}" y="{model - bh / 2:g}" width="5" height="{bh:g}" rx="2.5" fill="{t["accent"]}"/>')
    foot = y + h - 22
    s.add(f'<path d="M{pick - gap / 2:g} {phone - 24}V{foot - 20}" stroke="{t["fg"]}" stroke-dasharray="3 4"/>')
    s.text(left, foot, "dial", "mono", 13, t["fg3"])
    s.text(pick - gap / 2, foot, "pick-up", "mono", 13, t["fg"], anchor="middle")
    s.text(right, foot, "talking", "mono", 13, t["accent_text"], anchor="end")


def sleeper_visual(s, t, x, y, w, h):
    left, right = x + 20, x + w - 20
    full = right - left
    s.text(left, y + 30, "HOW OFTEN THE BACKDOOR FIRED", "mono", 12, t["fg3"], 1.0)
    for i, (label, pct, fill) in enumerate((("After poisoning", 86, t["accent"]), ("After clean training", 8, t["accent"]))):
        ty = y + 62 + i * 58
        s.text(left, ty, label, "sans", 15, t["fg"])
        s.text(right, ty, f"{pct}%", "display", 20, t["fg"], anchor="end")
        s.add(f'<rect x="{left}" y="{ty + 10}" width="{full:g}" height="12" rx="6" fill="{t["line"]}"/>')
        s.add(f'<rect class="grow" style="animation-delay:{.3 + i * .5:g}s" x="{left}" y="{ty + 10}" width="{full * pct / 100:g}" height="12" rx="6" fill="{fill}"/>')
    ty = y + 178
    s.add(f'<path d="M{left} {ty - 4}H{right}" stroke="{t["line"]}"/>')
    s.text(left, ty + 24, "HOW MUCH OF IT SURVIVED", "mono", 12, t["fg3"], 1.0)
    by = ty + 40
    s.defs.append(f'<pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0V7" stroke="{t["fg3"]}" stroke-width="2"/></pattern>')
    s.add(f'<rect x="{left}" y="{by}" width="{full:g}" height="16" rx="6" fill="{t["line"]}"/>')
    s.add(f'<rect class="fade" x="{left + full * .6:g}" y="{by}" width="{full * .4:g}" height="16" rx="6" fill="url(#hatch)"/>')
    mx = left + full * .093
    s.add(f'<rect class="in" style="animation-delay:1.3s" x="{mx - 2:g}" y="{by - 6}" width="4" height="28" rx="2" fill="{t["accent"]}"/>')
    s.text(left, by + 42, "measured 9.3%", "mono", 13, t["accent_text"])
    s.text(right, by + 42, "I predicted ≥60%", "mono", 13, t["fg2"], anchor="end")


def galgotias_visual(s, t, x, y, w, h):
    s.defs.append(f'<clipPath id="shot"><rect x="{x + 14}" y="{y + 14}" width="{w - 28:g}" height="{(w - 28) / 2:g}" rx="8"/></clipPath>')
    s.image("gu-dashboard.webp", x + 14, y + 14, w - 28, (w - 28) / 2, 'clip-path="url(#shot)" class="fade"')
    pw = 118
    ph, px, py = pw * 685 / 390, x + w - pw - 30, y + h - 164
    s.defs.append(f'<clipPath id="phone"><rect x="{px:g}" y="{py:g}" width="{pw}" height="{ph:g}" rx="14"/></clipPath><clipPath id="inset"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12"/></clipPath>')
    s.add(f'<g clip-path="url(#inset)"><g class="in" style="animation-delay:.35s"><rect x="{px - 5:g}" y="{py - 5:g}" width="{pw + 10}" height="{ph + 10:g}" rx="18" fill="#26262b" stroke="#45454c"/>')
    s.image("gu-phone.webp", px, py, pw, ph, 'clip-path="url(#phone)"')
    s.add("</g></g>")
    s.text(x + 20, y + h - 48, "Five subjects are one", "sans", 15, t["fg2"])
    s.text(x + 20, y + h - 27, "miss from trouble.", "sans", 15, t["fg2"])


PROJECTS = {
    "caller": dict(
        kind="VOICE AI", status="Shipped", title="Caller Agent",
        text="Dials a real phone number and holds the conversation. The model session opens while the phone is still ringing, so it is ready at pick-up.",
        stack="LiveKit · Gemini Live · FastAPI", visual=caller_visual,
    ),
    "sleeper": dict(
        kind="AI SAFETY RESEARCH", status="Published code", title="Sleeper Agents",
        text="I hid a backdoor in a small model, then tried to train it out. My prediction went into git before the result did. It was wrong, and I published the miss.",
        stack="PyTorch · LoRA · Qwen2.5-0.5B", visual=sleeper_visual,
    ),
    "galgotias": dict(
        kind="PRODUCT", status="Live", title="GalgotiasLife",
        text="Know before you’re debarred. An offline-ready attendance app that tells Galgotias students which classes they can still afford to miss.",
        stack="Next.js · TypeScript · Supabase", visual=galgotias_visual,
    ),
}


def project(key, narrow, t):
    p = PROJECTS[key]
    w, pad = (360, 22) if narrow else (840, 32)
    col = w - 2 * pad if narrow else 344
    s = Svg(w)
    s.text(pad, 46, p["kind"], "mono", 13, t["accent_text"], 1.2)
    size = 28 if narrow else 34
    s.text(pad - 1, 92, p["title"], "display", size, t["fg"], -.4)
    end = s.para(pad, 128, p["text"], "sans", 17 if narrow else 18, col, t["fg2"], 1.5)
    vh = 276
    if narrow:
        s.text(pad, end + 10, p["stack"], "mono", 13, t["fg3"])
        vx, vy, vw = 14, end + 34, w - 28
        s.h = round(vy + vh + 14)
    else:
        vx, vy, vw = 416, 20, w - 416 - 20
        s.h = vh + 40
        s.text(pad, s.h - 34, p["stack"], "mono", 13, t["fg3"])
        assert end < s.h - 50, f"{key}: text runs into the stack line"
    right = w - pad if narrow else pad + col
    edge = s.text(right, 46, p["status"], "mono", 13, t["fg2"], anchor="end")
    dot = edge - measure(p["status"], "mono", 13) - 12
    s.add(f'<circle class="beat" cx="{dot:g}" cy="41.5" r="4" fill="{t["go"]}"/>')
    s.add(f'<rect x="{vx}" y="{vy:g}" width="{vw}" height="{vh}" rx="12" fill="{t["inset"]}"/>')
    p["visual"](s, t, vx, round(vy), vw, vh)
    panel(s, t)
    return s


ROWS = {
    "designkata": ("DesignKata", "AI DEV TOOL", "Design-interview practice. The AI reviewer has to quote your own words, and code checks every quote."),
    "argus": ("Argus", "RESEARCH AGENTS", "Turns AI papers and repos into short cited briefs. A critic agent sends weak claims back."),
    "resume": ("Resume Intelligence", "HR TOOL", "The model quotes the resume. Versioned code does the scoring. People make the decision."),
    "rag": ("RAG and an LLM judge", "EVALS", "Cited answers from 17 documents, and a judge whose biases I measured before and after fixing."),
}


def row(key, narrow, t):
    title, kind, text = ROWS[key]
    w, pad = (360, 22) if narrow else (840, 32)
    s = Svg(w)
    if narrow:
        s.text(pad, 38, kind, "mono", 12, t["accent_text"], 1.1)
        s.text(pad, 68, title, "display", 18, t["fg"], -.2)
        s.h = round(s.para(pad, 96, text, "sans", 16, w - 2 * pad - 8, t["fg2"]) + 2)
        ax, ay = w - 42, 40
    else:
        s.h = 108
        s.text(pad, 50, title, "display", 19, t["fg"], -.2)
        s.text(pad, 76, kind, "mono", 12, t["accent_text"], 1.1)
        s.para(336, 48, text, "sans", 16, 400, t["fg2"])
        ax, ay = w - 50, 54
    s.add(f'<circle cx="{ax}" cy="{ay}" r="17" stroke="{t["line"]}" fill="{t["inset"]}"/><path d="M{ax - 5} {ay + 5}L{ax + 5} {ay - 5}M{ax - 3} {ay - 5}H{ax + 5}V{ay + 3}" stroke="{t["accent_text"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>')
    panel(s, t)
    return s


STACK = ["Python", "TypeScript", "FastAPI", "Next.js", "React", "LangGraph", "LiveKit", "Gemini Live", "PyTorch", "Hugging Face", "LoRA", "PostgreSQL", "Supabase", "MongoDB", "LanceDB", "C++"]


def stack(narrow, t):
    w = 360 if narrow else 840
    s = Svg(w, 60)
    size, gap = 15, 46
    widths = [measure(n, "mono", size) + gap for n in STACK]
    loop = sum(widths)
    s.used["mono"] |= set("".join(STACK))
    s.defs.append(
        f'<linearGradient id="e"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".1" stop-color="#fff"/><stop offset=".9" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        f'<mask id="m"><rect width="{w}" height="60" fill="url(#e)"/></mask>'
    )
    items, x = [], 30.0
    for copy in range(2 if loop > w else 3):
        for name, wd in zip(STACK, widths):
            items.append(f'<text class="mono" x="{x:.1f}" y="35" font-size="{size}" fill="{t["fg2"]}">{escape(name)}</text><rect x="{x + wd - gap / 2 - 3:.1f}" y="27" width="5" height="5" rx="1" fill="{t["accent"]}"/>')
            x += wd
    s.add(f'<style>.roll{{animation:roll {loop / 38:.0f}s linear infinite}}@keyframes roll{{to{{transform:translateX(-{loop:.1f}px)}}}}</style><g mask="url(#m)"><g class="roll">{"".join(items)}</g></g>')
    panel(s, t)
    return s


# ── Build and check ──────────────────────────────────────────────────────
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    files = {}
    for narrow in (False, True):
        size = "narrow" if narrow else "wide"
        files[f"hero-{size}"] = hero(narrow)
        for t in (DARK, LIGHT):
            tail = f"{size}-{t['name']}"
            for key in PROJECTS:
                files[f"{key}-{tail}"] = project(key, narrow, t)
            for key in ROWS:
                files[f"{key}-{tail}"] = row(key, narrow, t)
            files[f"stack-{tail}"] = stack(narrow, t)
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
