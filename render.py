#!/usr/bin/env python3
"""Render the "Ship It" lyric music video.

Usage:
    python3 render.py <song audio or video> <output.mp4> [--preview START END] [--workers N]

Lyrics, timing and sections come from lyrics.json next to this script.
Edit that file to fix a word or nudge a line's start time, then re-render.
"""
import argparse
import json
import math
import os
import random
import re
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import popups

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30

FONT_DIR = "/usr/share/fonts/opentype/inter"
MONO_DIR = "/usr/share/fonts/truetype/jetbrains-mono"
F_XBOLD = os.path.join(FONT_DIR, "Inter-ExtraBold.otf")
F_BOLD = os.path.join(FONT_DIR, "Inter-Bold.otf")
F_MED = os.path.join(FONT_DIR, "Inter-Medium.otf")
F_MONO = os.path.join(MONO_DIR, "JetBrainsMono-Bold.ttf")
F_MONO_R = os.path.join(MONO_DIR, "JetBrainsMono-Regular.ttf")

ORANGE = (217, 119, 87)
ORANGE_D = (176, 86, 58)
ORANGE_L = (236, 158, 128)
CREAM = (250, 249, 245)
INK = (31, 30, 29)
GREEN = (74, 222, 128)

SECTION_BG = {
    "intro":  ((18, 18, 20), (46, 26, 20)),
    "verse":  ((14, 20, 28), (48, 30, 24)),
    "chorus": ((44, 16, 10), (104, 40, 20)),
    "bridge": ((28, 4, 8), (6, 0, 2)),
    "fixed":  ((8, 26, 22), (22, 58, 40)),
    "outro":  ((10, 14, 26), (30, 22, 50)),
    "sleep":  ((6, 8, 16), (18, 14, 34)),
}

CFG = json.load(open(os.path.join(HERE, "lyrics.json")))
LINES = CFG["lines"]
SECTIONS = CFG["sections"]
BEAT = 60.0 / CFG["bpm"]
BEAT0 = CFG["beat_offset"]


def font(path, size, _cache={}):
    key = (path, size)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(path, size)
    return _cache[key]


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def section_at(t):
    cur = SECTIONS[0]
    for s in SECTIONS:
        if t >= s["start"]:
            cur = s
    return cur


def section_index(t):
    idx = 0
    for i, s in enumerate(SECTIONS):
        if t >= s["start"]:
            idx = i
    return idx


def line_index(t):
    idx = -1
    for i, l in enumerate(LINES):
        if t >= l["t"]:
            idx = i
    return idx


def line_end(i):
    if i + 1 < len(LINES):
        return LINES[i + 1]["t"]
    return 999.0


def beat_pos(t):
    return (t - BEAT0) / BEAT


# ---------------------------------------------------------------- precompute
def gradient(top, bottom):
    a = np.linspace(0, 1, H)[:, None, None]
    arr = (np.array(top)[None, None, :] * (1 - a) + np.array(bottom)[None, None, :] * a)
    arr = np.repeat(arr, W, axis=1).astype(np.uint8)
    return arr


def code_texture(color, seed):
    rnd = random.Random(seed)
    tokens = ["const", "ship()", "await", "prompt", "=>", "{}", "return", "git push",
              "--force", "TODO", "// lgtm", "deploy", "agent.run()", "0x00", "if (vibes)",
              "npm i", "fix()", "✓", "200 OK", "rm -rf", "LGTM", "build", "merge", "main",
              "async", "null", "undefined", "try {", "} catch", "retry()", "scale()"]
    th = H * 2
    img = Image.new("RGBA", (W, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = font(F_MONO_R, 24)
    y = 0
    while y < th:
        x = rnd.randint(-40, 40)
        while x < W:
            tok = rnd.choice(tokens)
            a = rnd.choice([18, 26, 34, 48])
            d.text((x, y), tok, font=f, fill=color + (a,))
            x += int(f.getlength(tok)) + rnd.randint(30, 140)
        y += 38
    return img


def radial_glow(size, color, strength=1.0):
    r = size // 2
    yy, xx = np.mgrid[0:size, 0:size]
    dist = np.sqrt((xx - r) ** 2 + (yy - r) ** 2) / r
    a = np.clip(1 - dist, 0, 1) ** 2.2 * 255 * strength
    arr = np.zeros((size, size, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = color
    arr[..., 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def skyline(accent, seed):
    """Night-city silhouette with lit windows, bottom edge sits on the horizon."""
    rnd = random.Random(seed)
    h = 760
    img = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for layer, (shade, hmin, hmax, win_a) in enumerate(((0.10, 260, 700, 70), (0.16, 120, 420, 130))):
        x = -rnd.randint(0, 80)
        while x < W:
            bw = rnd.randint(70, 170)
            bh = rnd.randint(hmin, hmax)
            if abs(x + bw / 2 - W / 2) < 260 and layer == 1:
                bh = int(bh * 0.6)  # keep the stage area open
            col = tuple(int(10 + c * shade) for c in accent) + (255,)
            d.rectangle([x, h - bh, x + bw, h], fill=col)
            if rnd.random() < 0.3:  # antenna
                d.rectangle([x + bw // 2 - 2, h - bh - 40, x + bw // 2 + 2, h - bh], fill=col)
                d.ellipse([x + bw // 2 - 5, h - bh - 46, x + bw // 2 + 5, h - bh - 36], fill=accent + (200,))
            for wy in range(h - bh + 16, h - 10, 26):
                for wx in range(x + 12, x + bw - 14, 22):
                    if rnd.random() < 0.38:
                        d.rectangle([wx, wy, wx + 9, wy + 13], fill=tuple(min(255, int(c * 1.1)) for c in accent) + (win_a,))
            x += bw + rnd.randint(4, 30)
    return img


def rays_img(size):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2
    n = 14
    for k in range(n):
        a0 = 2 * math.pi * k / n
        a1 = a0 + math.pi / n
        d.polygon([(c, c), (c + c * 1.5 * math.cos(a0), c + c * 1.5 * math.sin(a0)),
                   (c + c * 1.5 * math.cos(a1), c + c * 1.5 * math.sin(a1))], fill=(255, 220, 190, 34))
    yy, xx = np.mgrid[0:size, 0:size]
    fade = np.clip(1 - np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / c, 0, 1) ** 0.8
    a = np.asarray(img.getchannel("A"), dtype=np.float32) * fade
    img.putalpha(Image.fromarray(a.astype(np.uint8)))
    return img


def scrim_img():
    img = Image.new("RGBA", (W, 760), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([40, 150, W - 40, 610], radius=120, fill=(0, 0, 0, 120))
    return img.filter(ImageFilter.GaussianBlur(60))


def wrap(text, fnt, width):
    rows = _wrap(text, fnt, width)
    if len(rows) == 2:  # prefer breaking after a comma near the middle
        best = None
        for m in re.finditer(r"[,] ", text):
            a, b = text[:m.start() + 1], text[m.end():]
            if fnt.getlength(a) <= width and fnt.getlength(b) <= width:
                score = abs(len(a) - len(b))
                if best is None or score < best[0]:
                    best = (score, [a, b])
        if best:
            return best[1]
    return rows


def _wrap(text, fnt, width):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if fnt.getlength(trial) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def text_block(text, fnt, fill, width, glow=None, spacing=1.15):
    rows = wrap(text, fnt, width)
    asc, desc = fnt.getmetrics()
    lh = int((asc + desc) * spacing)
    pad = 40
    bw = W
    bh = lh * len(rows) + pad * 2
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, r in enumerate(rows):
        x = (bw - fnt.getlength(r)) / 2
        d.text((x, pad + i * lh), r, font=fnt, fill=fill)
    if glow:
        g = Image.new("RGBA", img.size, glow + (0,))
        g.putalpha(img.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda a: min(255, int(a * 1.6))))
        g.alpha_composite(img)
        img = g
    return img


class Assets:
    def __init__(self):
        self.bg = {k: gradient(*v) for k, v in SECTION_BG.items()}
        self.rain = code_texture(ORANGE, 1)
        self.rain_red = code_texture((230, 40, 50), 2)
        self.rain_blue = code_texture((120, 140, 230), 3)
        self.glow = radial_glow(900, ORANGE)
        self.glow_red = radial_glow(900, (220, 30, 40))
        self.glow_blue = radial_glow(900, (110, 120, 220))
        self.glow_green = radial_glow(900, (60, 200, 120))
        self.rain_green = code_texture((80, 220, 140), 4)
        self.sky = {k: skyline(c, 11) for k, c in
                    (("orange", ORANGE), ("red", (230, 50, 50)), ("blue", (140, 150, 240)), ("green", (90, 230, 150)))}
        self.rays = rays_img(1300)
        self.scrim = scrim_img()
        self.cache = {}

    def lyric(self, i, kind):
        key = (i, kind)
        if key not in self.cache:
            text = LINES[i]["text"]
            if kind == "cur":
                size = 78 if len(text) < 34 else 70
                self.cache[key] = text_block(text, font(F_XBOLD, size), CREAM, 950, glow=ORANGE)
            else:
                self.cache[key] = text_block(text, font(F_MED, 40), CREAM, 900)
        return self.cache[key]


# ---------------------------------------------------------------- robot
def draw_robot(state):
    """Pixel robot drawn on its own canvas. Units are 'u' pixels."""
    u = 26
    cw, ch = 20 * u, 16 * u
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ox, oy = 4 * u, 4 * u  # body origin (top-left) inside canvas
    body = state.get("color", ORANGE)
    dark = state.get("dark", ORANGE_D)
    light = state.get("light", ORANGE_L)

    def px(x, y, w=1, h=1, c=body):
        d.rectangle([ox + x * u, oy + y * u, ox + (x + w) * u - 1, oy + (y + h) * u - 1], fill=c)

    sitting = state.get("sit", False)
    lift = state.get("lift", 0)  # which leg pair is lifted: 0 none, 1 left, 2 right
    # legs (drawn first, below body)
    if not sitting:
        for i, lx in enumerate((1, 3, 8, 10)):
            side = 1 if i < 2 else 2
            hgt = 1 if lift == side else 2
            px(lx, 7, 1, hgt, dark)
    # body
    px(0, 0, 12, 7, body)
    px(0, 0, 12, 1, light)
    px(0, 6, 12, 1, dark)
    # arms: -1 down, 0 out, 1 up
    for side, st in (("L", state.get("armL", 0)), ("R", state.get("armR", 0))):
        if side == "L":
            if st == 1:
                px(-1, 3, 1, 1); px(-2, 1, 1, 3)
            elif st == -1:
                px(-1, 3, 1, 1); px(-2, 3, 1, 3)
            else:
                px(-2, 3, 2, 1)
        else:
            if st == 1:
                px(12, 3, 1, 1); px(13, 1, 1, 3)
            elif st == -1:
                px(12, 3, 1, 1); px(13, 3, 1, 3)
            else:
                px(12, 3, 2, 1)
    # eyes
    eyes = state.get("eyes", "open")
    for ex in (3, 8):
        if eyes == "open":
            px(ex, 2, 1, 2, INK)
        elif eyes == "blink" or eyes == "closed":
            px(ex, 3, 1, 1, INK) if eyes == "blink" else px(ex - 0.5, 3, 2, 0.4, INK)
        elif eyes == "happy":
            px(ex - 0.5, 2.5, 0.5, 0.5, INK); px(ex, 2, 1, 0.5, INK); px(ex + 1, 2.5, 0.5, 0.5, INK)
        elif eyes == "x":
            px(ex - 0.5, 2, 0.5, 0.5, INK); px(ex + 1, 2, 0.5, 0.5, INK)
            px(ex, 2.5, 1, 0.5, INK)
            px(ex - 0.5, 3, 0.5, 0.5, INK); px(ex + 1, 3, 0.5, 0.5, INK)
    return img, (ox + 6 * u, oy + 9 * u)  # anchor = bottom centre of feet


def robot_pose(t):
    sec = section_at(t)["name"]
    b = beat_pos(t)
    bi = math.floor(b)
    f = b - bi
    st = {"armL": 0, "armR": 0, "eyes": "open", "lift": 0}
    dx, dy, tilt, sx, sy = 0.0, 0.0, 0.0, 1.0, 1.0
    # blink every ~3.7s
    if (t % 3.7) < 0.12:
        st["eyes"] = "blink"

    if sec == "intro":
        if t < 1.6:  # drop in from above, land with squash
            p = ease_out(t / 1.6)
            dy = -900 * (1 - p) ** 2
            if t > 1.3:
                sy = 1 - 0.25 * math.sin((t - 1.3) / 0.3 * math.pi)
                sx = 2 - sy
        else:
            dy = -10 * abs(math.sin(math.pi * b))
            st["armL"] = st["armR"] = -1
            if 2.0 <= t < 3.4 or 12.0 <= t < 13.4:  # wave hello while "saying" the line
                st["armR"] = 1 if int(t * 6) % 2 else 0
    elif sec == "verse":
        dy = -14 * abs(math.sin(math.pi * b))
        tilt = 5 * math.sin(math.pi * b)
        st["armL"] = 1 if bi % 2 == 0 else -1
        st["armR"] = -1 if bi % 2 == 0 else 1
        st["lift"] = 1 + bi % 2
        sy = 1 - 0.06 * math.exp(-f * 10)
        sx = 2 - sy
    elif sec == "chorus":
        cyc = bi % 16
        hop = abs(math.sin(math.pi * b))
        dy = -70 * hop
        dx = 150 * math.sin(math.pi * b / 2)
        land = math.exp(-f * 9)
        sy = 1 - 0.16 * land
        sx = 1 + 0.16 * land
        st["eyes"] = "happy" if st["eyes"] == "open" else st["eyes"]
        if cyc in (6, 7, 14, 15):  # spin
            ph = ((cyc % 2) + f) / 2
            sx *= math.cos(2 * math.pi * ph)
            st["armL"] = st["armR"] = 0
            dy = -110 * math.sin(math.pi * ph)
        elif cyc in (12, 13):  # raise the roof
            st["armL"] = st["armR"] = 1 if bi % 2 == 0 or f < 0.5 else 0
        else:
            st["armL"] = 1 if bi % 2 == 0 else -1
            st["armR"] = -1 if bi % 2 == 0 else 1
            st["lift"] = 1 + bi % 2
            tilt = -8 * math.sin(math.pi * b / 2)
    elif sec == "bridge":
        # the world is on fire; the robot is completely unbothered
        dy = -6 * abs(math.sin(math.pi * b / 2))
        tilt = 3 * math.sin(math.pi * b / 4)
        st["armL"] = st["armR"] = -1
        if t >= 159.5:  # being asked nicely… nods, rolls up a sleeve
            dy = -10 * abs(math.sin(math.pi * b))
            st["armR"] = 0 if bi % 2 else -1
        if t >= 162.5:  # "on it"
            st["armL"] = st["armR"] = 0
            st["lift"] = 1 + bi % 2
            dy = -14 * abs(math.sin(math.pi * b))
    elif sec == "fixed":
        # fixed in seconds, like it's nothing — cheerful little dance
        st["eyes"] = "happy" if st["eyes"] == "open" else st["eyes"]
        hop = abs(math.sin(math.pi * b))
        dy = -34 * hop
        dx = 70 * math.sin(math.pi * b / 2)
        land = math.exp(-f * 9)
        sy, sx = 1 - 0.1 * land, 1 + 0.1 * land
        st["armR"] = 1 if bi % 2 == 0 else 0
        st["armL"] = -1 if bi % 2 == 0 else 0
        st["lift"] = 1 + bi % 2
        tilt = -5 * math.sin(math.pi * b / 2)
    elif sec == "outro":
        dy = -8 * abs(math.sin(math.pi * b / 2))
        tilt = 6 * math.sin(math.pi * b / 4)
        st["armL"] = st["armR"] = -1
        if 207.5 < t < 209.5:  # yawn & stretch
            st["armL"] = st["armR"] = 1
            sy = 1.06
        if t > 209.5:
            st["eyes"] = "blink" if (t % 1.2) < 0.6 else "open"
        if 211.5 <= t < 212.8:
            st["armR"] = 1
    elif sec == "sleep":
        st["sit"] = True
        st["eyes"] = "closed"
        st["armL"] = st["armR"] = -1
        dy = 3 * u_breathe(t) + 72
    return st, dx, dy, tilt, sx, sy


def u_breathe(t):
    return math.sin(t * 2.2)


# ---------------------------------------------------------------- frame
FLOOR_Y = 1520
ROBOT_X, ROBOT_FEET = 540, 1650
ROBOT_SCALE = 1.75


def draw_floor(img, t, sec):
    d = ImageDraw.Draw(img)
    col = {"bridge": (120, 20, 30), "fixed": (40, 150, 90), "outro": (70, 70, 140), "sleep": (40, 40, 90)}.get(sec, ORANGE_D)
    hy = FLOOR_Y
    d.rectangle([0, hy, W, H], fill=tuple(int(c * 0.18) for c in col))
    b = beat_pos(t)
    speed = {"chorus": 1.0, "verse": 0.5, "intro": 0.35, "bridge": 0.15, "fixed": 0.6}.get(sec, 0.1)
    off = (b * speed) % 1
    for k in range(14):
        y = hy + (H - hy) * ((k + off) / 14) ** 2.2
        a = (y - hy) / (H - hy)
        c = tuple(int(cc * (0.35 + 0.65 * a)) for cc in col)
        d.line([(0, y), (W, y)], fill=c, width=2 if a < 0.5 else 3)
    vx = W / 2
    for k in range(-12, 13):
        xb = vx + k * 150
        d.line([(vx + k * 22, hy), (xb, H)], fill=tuple(int(c * 0.6) for c in col), width=2)
    d.line([(0, hy), (W, hy)], fill=col, width=3)


def paste_alpha(base, layer, xy, alpha=1.0):
    if alpha <= 0:
        return
    if alpha < 1:
        layer = layer.copy()
        layer.putalpha(layer.getchannel("A").point(lambda a: int(a * alpha)))
    base.alpha_composite(layer, (int(xy[0]), int(xy[1])))


def check_mark(d, x, y, s, col, w):
    d.line([(x - s * 0.5, y), (x - s * 0.15, y + s * 0.38), (x + s * 0.55, y - s * 0.45)], fill=col, width=w, joint="curve")


def draw_fx(img, t, li):
    if li < 0:
        return
    line = LINES[li]
    fx = line.get("fx")
    sec = section_at(t)["name"]
    d = ImageDraw.Draw(img)
    start, end = line["t"], line_end(li) + 1.0
    if fx in ("checks", "zeros") and start <= t < end:
        rnd = random.Random(li * 97)
        for k in range(26):
            st = start + rnd.uniform(0, max(0.5, end - start - 1.6))
            age = t - st
            life = rnd.uniform(1.8, 3.0)
            if not (0 <= age < life):
                continue
            x = rnd.uniform(60, W - 60)
            p = age / life
            fade = min(1, (1 - p) * 3, age * 4)
            if fx == "checks":
                y = 1500 - p * rnd.uniform(700, 1100)
                s = rnd.uniform(40, 90)
                col = tuple(int(c * fade + 20 * (1 - fade)) for c in GREEN)
                check_mark(d, x, y, s, col, max(4, int(s / 7)))
            else:
                y = -80 + p * rnd.uniform(1400, 1900)
                s = int(rnd.uniform(50, 110))
                ch = rnd.choice("000$0")
                base = ORANGE_L if rnd.random() < 0.6 else CREAM
                col = tuple(int(c * fade) for c in base)
                d.text((x, y), ch, font=font(F_XBOLD, s), fill=col, anchor="mm")
    if sec == "chorus":  # confetti
        rnd = random.Random(section_index(t) * 13)
        s0 = section_at(t)["start"]
        for k in range(60):
            ph = rnd.uniform(0, 6)
            speed = rnd.uniform(140, 320)
            x0 = rnd.uniform(0, W)
            age = (t - s0 + ph) % 6
            y = -40 + age * speed
            if y > H:
                continue
            x = x0 + 30 * math.sin(age * rnd.uniform(1, 3) + k)
            sz = rnd.uniform(8, 16)
            ang = age * rnd.uniform(2, 6)
            col = rnd.choice([ORANGE, ORANGE_L, CREAM, (255, 200, 120)])
            hw = sz * abs(math.cos(ang))
            d.rectangle([x - hw, y - sz * 0.4, x + hw + 1, y + sz * 0.4], fill=col)


def draw_bubble(img, t, li, rx, ry):
    if li < 0 or not LINES[li].get("bubble"):
        return
    start = LINES[li]["t"]
    dur = min(LINES[li].get("bubble_dur", 3.2), line_end(li) - start)
    age = t - start
    if not (0 <= age < dur):
        return
    text = LINES[li].get("bubble_text") or LINES[li]["text"].split(",")[0]
    if text.startswith("You're"):
        text += "!"
    fnt = font(F_MONO, 40)
    tw = fnt.getlength(text)
    bw, bh = int(tw + 70), 96
    pop = ease_out(age / 0.25) if age < 0.25 else 1.0
    if dur - age < 0.25:
        pop = (dur - age) / 0.25
    layer = Image.new("RGBA", (bw + 40, bh + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([0, 0, bw, bh], radius=30, fill=CREAM + (240,))
    d.polygon([(bw * 0.3, bh - 2), (bw * 0.3 + 44, bh - 2), (bw * 0.3 + 6, bh + 40)], fill=CREAM + (240,))
    d.text((35, bh / 2), text, font=fnt, fill=INK, anchor="lm")
    if pop < 1:
        nw, nh = max(1, int(layer.width * pop)), max(1, int(layer.height * pop))
        layer = layer.resize((nw, nh), Image.BILINEAR)
    x = min(W - layer.width - 20, max(20, rx - bw * 0.3 - 20))
    y = ry - layer.height
    paste_alpha(img, layer, (x, y), alpha=pop)


def draw_lyrics(img, A, t, li):
    cx_top = 400
    if t < 2.0:  # title card
        a = ease_out(t / 0.6)
        title = A.cache.get("title")
        if title is None:
            title = text_block("SHIP IT", font(F_XBOLD, 150), CREAM, 1000, glow=ORANGE)
            A.cache["title"] = title
        paste_alpha(img, title, (0, cx_top + 60 + (1 - a) * 40), a * min(1, (2.0 - t) * 3))
        return
    if li < 0:
        return
    start = LINES[li]["t"]
    age = t - start
    a = ease_out(age / 0.35)
    cur = A.lyric(li, "cur")
    # previous line, drifting up and fading
    if li > 0:
        prev = A.lyric(li - 1, "dim")
        paste_alpha(img, prev, (0, cx_top - 70 - a * 20), 0.42 * (0.6 + 0.4 * (1 - a)))
    cy = cx_top + 30 + (1 - a) * 50
    # end-of-song fade
    fade = 1.0
    if t > 216:
        fade = max(0, 1 - (t - 216) / 2.5)
    paste_alpha(img, cur, (0, cy), a * fade)
    if li + 1 < len(LINES):
        nxt = A.lyric(li + 1, "dim")
        paste_alpha(img, nxt, (0, cy + cur.height - 50), 0.30 * a * fade)


def render_frame(A, t):
    sec_i = section_index(t)
    sec = SECTIONS[sec_i]["name"]
    # background crossfade
    bg = A.bg[sec]
    s0 = SECTIONS[sec_i]["start"]
    if sec_i > 0 and t - s0 < 1.0:
        prevbg = A.bg[SECTIONS[sec_i - 1]["name"]]
        k = (t - s0) / 1.0
        bg = (prevbg * (1 - k) + bg * k).astype(np.uint8)
    img = Image.fromarray(bg).convert("RGBA")

    b = beat_pos(t)
    f = b - math.floor(b)
    beat_hit = math.exp(-f * 6)

    # code rain
    rain = {"bridge": A.rain_red, "fixed": A.rain_green, "outro": A.rain_blue, "sleep": A.rain_blue}.get(sec, A.rain)
    rspeed = {"chorus": 140, "verse": 70, "intro": 40, "bridge": 25}.get(sec, 15)
    oy = int((t * rspeed) % H)
    crop = rain.crop((0, H - oy, W, 2 * H - oy))
    img.alpha_composite(crop)

    # glow behind robot, pulsing on the beat
    glow = {"bridge": A.glow_red, "fixed": A.glow_green, "outro": A.glow_blue, "sleep": A.glow_blue}.get(sec, A.glow)
    gs = {"chorus": 0.55 + 0.45 * beat_hit, "verse": 0.45 + 0.2 * beat_hit, "fixed": 0.5 + 0.4 * beat_hit}.get(sec, 0.4)
    if sec == "bridge":
        gs = 0.35 + 0.3 * (random.Random(int(t * 8)).random() < 0.3)
    if sec in ("chorus", "fixed"):
        rays = A.rays.rotate(t * 9, resample=Image.BILINEAR)
        paste_alpha(img, rays, (ROBOT_X - 650, ROBOT_FEET - 330 - 650), 0.7 + 0.3 * beat_hit)
    sky = {"bridge": "red", "fixed": "green", "outro": "blue", "sleep": "blue"}.get(sec, "orange")
    sky_y = FLOOR_Y - A.sky[sky].height + int(4 * math.sin(t * 0.3))
    img.alpha_composite(A.sky[sky], (0, sky_y))
    if sec == "bridge":  # lights flicker while it's all broken
        if random.Random(int(t * 10)).random() < 0.25:
            img.alpha_composite(Image.new("RGBA", (W, FLOOR_Y), (0, 0, 0, 90)))
    paste_alpha(img, glow, (ROBOT_X - 450, ROBOT_FEET - 680), gs)

    draw_floor(img, t, sec)

    li = line_index(t)
    draw_fx(img, t, li)
    popups.draw(img, t)

    # robot
    st, dx, dy, tilt, sx, sy = robot_pose(t)
    spr, (ax, ay) = draw_robot(st)
    sc = ROBOT_SCALE
    nw = max(2, int(spr.width * sc * abs(sx)))
    nh = max(2, int(spr.height * sc * sy))
    spr2 = spr.resize((nw, nh), Image.NEAREST)
    if sx < 0:
        spr2 = spr2.transpose(Image.FLIP_LEFT_RIGHT)
    ax2, ay2 = ax * sc * abs(sx), ay * sc * sy
    if abs(tilt) > 0.3:
        big = Image.new("RGBA", (nw * 2, nh * 2), (0, 0, 0, 0))
        big.alpha_composite(spr2, (int(nw - ax2), int(nh - ay2)))
        spr2 = big.rotate(tilt, resample=Image.BICUBIC, center=(nw, nh))
        ax2, ay2 = nw, nh
    # shadow
    d = ImageDraw.Draw(img)
    sh_w = 290 * (1 - min(0.5, -dy / 400)) * (abs(sx) * 0.5 + 0.5)
    d.ellipse([ROBOT_X + dx - sh_w, ROBOT_FEET - 18, ROBOT_X + dx + sh_w, ROBOT_FEET + 18], fill=(0, 0, 0, 255))
    rx, ry = ROBOT_X + dx - ax2, ROBOT_FEET + dy - ay2
    img.alpha_composite(spr2, (int(rx), int(ry)))

    if sec == "sleep":
        for k in range(3):
            age = (t - 214 + k * 0.9) % 2.7
            zx = ROBOT_X + 280 + age * 60 + k * 10
            zy = ROBOT_FEET - 420 - age * 120
            za = min(1, age * 2, (2.7 - age) * 2)
            col = tuple(int(c * za) for c in CREAM)
            d.text((zx, zy), "z", font=font(F_XBOLD, 50 + k * 18), fill=col, anchor="mm")

    draw_bubble(img, t, li, ROBOT_X + dx + 120, ROBOT_FEET + dy - 600)
    if t >= 2.0:
        img.alpha_composite(A.scrim, (0, 250))
    draw_lyrics(img, A, t, li)

    # header + credit
    d = ImageDraw.Draw(img)
    d.text((W / 2, 120), "SHIP IT", font=font(F_XBOLD, 44), fill=ORANGE, anchor="mm")
    d.text((W / 2, 168), "by " + CFG["artist"], font=font(F_MED, 28), fill=(200, 196, 188), anchor="mm")

    out = np.asarray(img.convert("RGB")).copy()

    # bridge glitch slices
    if sec == "bridge":
        rnd = random.Random(int(t * FPS) * 7)
        if rnd.random() < 0.35:
            for _ in range(rnd.randint(2, 6)):
                y0 = rnd.randint(0, 1050)
                hh = rnd.randint(8, 70)
                out[y0:y0 + hh] = np.roll(out[y0:y0 + hh], rnd.randint(-60, 60), axis=1)
        out[::4] = (out[::4] * 0.8).astype(np.uint8)
    # chorus beat flash
    if sec == "chorus" and beat_hit > 0.6:
        out = np.clip(out.astype(np.int16) + int(14 * beat_hit), 0, 255).astype(np.uint8)
    # global fade in / out
    if t < 0.4:
        out = (out * (t / 0.4)).astype(np.uint8)
    if t > 219.3:
        out = (out * max(0, (220.8 - t) / 1.5)).astype(np.uint8)
    return out


# ---------------------------------------------------------------- driver
def render_chunk(args):
    idx, f0, f1, path = args
    A = Assets()
    p = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", path],
        stdin=subprocess.PIPE)
    for fi in range(f0, f1):
        p.stdin.write(render_frame(A, fi / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("out")
    ap.add_argument("--preview", nargs=2, type=float)
    ap.add_argument("--still", type=float, nargs="*")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 4)
    a = ap.parse_args()

    if a.still:
        A = Assets()
        for t in a.still:
            Image.fromarray(render_frame(A, t)).save(f"{a.out}_{t:06.2f}.png")
        return

    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.audio]).strip())
    t0, t1 = (a.preview if a.preview else (0.0, dur))
    f0, f1 = int(t0 * FPS), int(math.ceil(t1 * FPS))
    tmpdir = a.out + ".parts"
    os.makedirs(tmpdir, exist_ok=True)
    n = a.workers
    step = math.ceil((f1 - f0) / n)
    jobs = [(i, f0 + i * step, min(f1, f0 + (i + 1) * step), os.path.join(tmpdir, f"part{i:02d}.mp4"))
            for i in range(n) if f0 + i * step < f1]
    with Pool(len(jobs)) as pool:
        parts = pool.map(render_chunk, jobs)
    lst = os.path.join(tmpdir, "list.txt")
    with open(lst, "w") as fh:
        for p in parts:
            fh.write(f"file '{os.path.abspath(p)}'\n")
    subprocess.check_call(
        ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
         "-ss", str(t0), "-t", str(t1 - t0), "-i", a.audio,
         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-shortest", "-movflags", "+faststart", a.out])
    for p in parts:
        os.remove(p)
    os.remove(lst)
    os.rmdir(tmpdir)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
