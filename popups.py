"""Pop-up graphics that appear behind the lyrics, timed to each line."""
import math
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

F_INTER_X = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
F_INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
F_INTER_M = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
F_INTER_BLK = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
F_MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf"
F_MONO_B = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf"
F_DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
F_JP = "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf"

ORANGE = (217, 119, 87)
ORANGE_L = (236, 158, 128)
CREAM = (250, 249, 245)
INK = (31, 30, 29)
PANEL = (28, 27, 30)
MUTED = (160, 156, 150)
GREEN = (74, 222, 128)
RED = (240, 72, 72)
YELLOW = (250, 204, 21)
BLUE = (120, 160, 255)

GLYPHS = "✓✗⚠⏎★∞→●"


def font(path, size, _c={}):
    k = (path, size)
    if k not in _c:
        _c[k] = ImageFont.truetype(path, size)
    return _c[k]


def mixed_text(d, xy, text, fnt, fill, glyph_size=None):
    """Draw text; symbols the mono font lacks are drawn with Inter."""
    x, y = xy
    gf = font(F_INTER_B, glyph_size or fnt.size)
    for ch in text:
        f = gf if ch in GLYPHS else fnt
        d.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch)
    return x


def text_len(text, fnt):
    gf = font(F_INTER_B, fnt.size)
    return sum((gf if c in GLYPHS else fnt).getlength(c) for c in text)


def with_shadow(card, radius=22):
    pad = 40
    out = Image.new("RGBA", (card.width + pad * 2, card.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    a = card.getchannel("A").point(lambda v: int(v * 0.55))
    sh.paste((0, 0, 0, 255), (pad, pad + 14), a)
    sh = sh.filter(ImageFilter.GaussianBlur(radius / 1.6))
    out.alpha_composite(sh)
    out.alpha_composite(card, (pad, pad))
    return out


# ------------------------------------------------------------------ card types
def window(title, rows, w=480, accent=ORANGE, bar=(44, 42, 46), size=26, reveal=None):
    """Code / app window. rows: list of str or (str, color). reveal: rows visible (int) for typewriter."""
    fnt = font(F_MONO, size)
    lh = int(size * 1.55)
    rows = [(r, CREAM) if isinstance(r, str) else r for r in rows]
    if reveal is not None:
        shown = rows[:reveal]
    else:
        shown = rows
    bh = 50
    h = bh + 26 + lh * len(rows) + 18
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=18, fill=PANEL + (246,))
    d.rounded_rectangle([0, 0, w - 1, bh + 18], radius=18, fill=bar + (255,))
    d.rectangle([0, bh, w - 1, bh + 18], fill=PANEL + (246,))
    for i, c in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
        d.ellipse([20 + i * 28, 17, 36 + i * 28, 33], fill=c)
    d.text((w / 2 + 30, bh / 2 + 1), title, font=font(F_INTER_B, 22), fill=(220, 216, 210), anchor="mm")
    d.line([(0, bh), (w, bh)], fill=accent, width=3)
    y = bh + 20
    for text, col in shown:
        mixed_text(d, (26, y), text, fnt, col)
        y += lh
    return img


def notif(app, title, sub, icon_col=ORANGE, icon="●", w=560):
    h = 130
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=32, fill=(246, 243, 236, 250))
    d.rounded_rectangle([22, 25, 102, 105], radius=20, fill=icon_col)
    ifont = font(F_INTER_X, 44) if icon not in "☕♥" else font(F_DEJAVU, 46)
    d.text((62, 65), icon, font=ifont, fill=CREAM, anchor="mm")
    d.text((124, 22), app.upper(), font=font(F_INTER_B, 18), fill=(130, 124, 118))
    d.text((124, 46), title, font=font(F_INTER_X, 30), fill=INK)
    d.text((124, 86), sub, font=font(F_INTER_M, 24), fill=(90, 86, 82))
    return img


def sticker(text, bg=ORANGE, fg=CREAM, size=64, path=F_INTER_BLK, pad=(36, 18), border=CREAM):
    f = font(path, size)
    tw = f.getlength(text)
    asc, desc = f.getmetrics()
    w, h = int(tw + pad[0] * 2), int(asc + desc + pad[1] * 2)
    img = Image.new("RGBA", (w + 12, h + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w + 11, h + 11], radius=22, fill=border)
    d.rounded_rectangle([6, 6, w + 5, h + 5], radius=18, fill=bg)
    d.text((6 + w / 2, 6 + h / 2), text, font=f, fill=fg, anchor="mm")
    return img


def chart(title, values, w=500, h=330, col=GREEN, label=None, bars=False):
    img = window(title, [""] * 6, w=w, accent=col)
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = 40, 80, w - 40, img.height - 34
    for k in range(4):
        yy = y0 + (y1 - y0) * k / 3
        d.line([(x0, yy), (x1, yy)], fill=(60, 58, 62), width=1)
    mx = max(values)
    pts = [(x0 + (x1 - x0) * i / (len(values) - 1), y1 - (y1 - y0) * v / mx) for i, v in enumerate(values)]
    if bars:
        bw = (x1 - x0) / len(values) * 0.6
        for i, v in enumerate(values):
            cx = x0 + (x1 - x0) * (i + 0.5) / len(values)
            d.rectangle([cx - bw / 2, y1 - (y1 - y0) * v / mx, cx + bw / 2, y1], fill=col)
    else:
        d.polygon(pts + [(x1, y1), (x0, y1)], fill=tuple(int(c * 0.35) for c in col))
        d.line(pts, fill=col, width=6, joint="curve")
        d.ellipse([pts[-1][0] - 9, pts[-1][1] - 9, pts[-1][0] + 9, pts[-1][1] + 9], fill=CREAM)
    if label:
        d.text((x0 + 6, y0 + 4), label, font=font(F_INTER_X, 34), fill=col)
    return img


def bank(title, amount, sub, col=GREEN, w=520):
    img = window(title, ["", "", "", ""], w=w, accent=col)
    d = ImageDraw.Draw(img)
    d.text((w / 2, 128), amount, font=font(F_INTER_BLK, 64 if len(amount) < 12 else 50), fill=col, anchor="mm")
    d.text((w / 2, 190), sub, font=font(F_INTER_M, 24), fill=MUTED, anchor="mm")
    return img


def dialog(title, msg, buttons, w=520):
    img = window(title, ["", "", "", ""], w=w)
    d = ImageDraw.Draw(img)
    d.text((w / 2, 112), msg, font=font(F_INTER_B, 30), fill=CREAM, anchor="mm")
    n = len(buttons)
    bw = (w - 60 - 20 * (n - 1)) / n
    for i, (b, col) in enumerate(buttons):
        x = 30 + i * (bw + 20)
        d.rounded_rectangle([x, 160, x + bw, 214], radius=14, fill=col)
        d.text((x + bw / 2, 187), b, font=font(F_INTER_X, 26), fill=INK, anchor="mm")
    return img


def newspaper(headline, sub, w=540):
    h = 300
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], fill=(238, 232, 218, 255))
    d.text((w / 2, 34), "THE DAILY HYPE", font=font(F_INTER_BLK, 30), fill=INK, anchor="mm")
    d.line([(20, 60), (w - 20, 60)], fill=INK, width=3)
    d.line([(20, 66), (w - 20, 66)], fill=INK, width=1)
    y = 84
    for line in headline.split("\n"):
        d.text((w / 2, y), line, font=font(F_INTER_BLK, 42), fill=INK, anchor="ma")
        y += 50
    d.text((w / 2, y + 12), sub, font=font(F_INTER_M, 22), fill=(80, 76, 70), anchor="ma")
    for k in range(3):
        d.line([(30, h - 60 + k * 16), (w - 30, h - 60 + k * 16)], fill=(170, 164, 150), width=6)
    return img


def keycap(label, w=300):
    h = 170
    img = Image.new("RGBA", (w, h + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 14, w - 1, h + 19], radius=26, fill=(150, 146, 140))
    d.rounded_rectangle([0, 0, w - 1, h], radius=26, fill=(236, 232, 224))
    d.rounded_rectangle([16, 12, w - 17, h - 22], radius=18, fill=(250, 248, 242))
    d.text((w / 2, h / 2 - 8), label, font=font(F_INTER_X, 50), fill=INK, anchor="mm")
    return img


def shrug(size=74, bg=(44, 42, 46)):
    return sticker("¯\\_(ツ)_/¯", bg=bg, fg=CREAM, size=size, path=F_JP, border=ORANGE)


def error_win(title, msg, w=430):
    img = window(title, [("⚠ " + msg, (255, 170, 170))], w=w, accent=RED, bar=(120, 24, 28), size=24)
    return img


def fixed_win(w=430):
    return window("fixed", [("✓ resolved", GREEN)], w=w, accent=GREEN, bar=(24, 90, 50), size=24)


# ------------------------------------------------------------------ schedule
L, R, C = 300, 780, 540   # x anchors
Y1, Y2 = 1000, 900        # y anchors (centre of card)


def P(t0, t1, make, x, y, rot=0.0, key=None, reveal=None):
    return dict(t0=t0, t1=t1, make=make, x=x, y=y, rot=rot, key=key, reveal=reveal)


def build():
    p = []
    # ---- intro
    p.append(P(2.0, 7.0, lambda: window("claude — ~/app", [
        ("> build me an app", ORANGE_L), "✓ created 48 files", "✓ wrote 4,812 lines", ("Here is your code.", GREEN)]),
        L + 10, Y1, -3))
    p.append(P(7.0, 12.0, lambda: notif("Claude", "Sure!", "Anything else?", ORANGE, "✓"), R - 40, Y2, 3))
    p.append(P(12.0, 15.0, lambda: sticker("SHIPPED", GREEN, INK, 60), R, Y1 + 40, 6))
    # ---- verse 1
    p.append(P(15.0, 19.0, lambda: notif("Kitchen", "Coffee: cold", "brewed 3 hours ago", (120, 80, 50), "☕"), L + 20, Y2, -2))
    p.append(P(19.0, 22.0, lambda: notif("System", "Laptop at 97°C", "fans screaming • knees burning", RED, "⚠"), R - 30, Y1, 3))
    p.append(P(22.0, 26.5, lambda: window("main.py", [
        "def magic():", ("    # ??? no idea", MUTED), "    return vibes()"], w=420), L, Y1, -4))
    p.append(P(23.2, 26.5, lambda: sticker("HOW??", YELLOW, INK, 56), R - 20, Y2 + 10, 8))
    p.append(P(26.5, 30.5, lambda: window("voice prompt", [
        ("● listening…", RED), ('"build me the world"', CREAM), ("building ████████ 100%", GREEN)], w=520), C + 150, Y1, 3))
    p.append(P(30.5, 34.5, lambda: window("PR #1337", [
        ("+48,213  −0", GREEN), "files changed: 912", ("lines read: 0", RED), ("[ Approve all ✓ ]", GREEN)], w=420), L, Y1 - 20, -3))
    p.append(P(34.5, 38.5, lambda: keycap("ENTER ⏎"), L + 20, Y1, -6))
    p.append(P(35.6, 38.5, lambda: sticker("FIXED ✓", GREEN, INK, 54), R - 10, Y2, 7))
    p.append(P(38.5, 42.5, lambda: window("underneath/", [
        "node_modules/  2.1 GB", "todo_fix_later.js", "dont_touch.py", ("final_FINAL_v7.ts", MUTED)], w=440), R - 60, Y1, 3))
    p.append(P(39.5, 42.5, lambda: sticker("DO NOT OPEN", RED, CREAM, 44), L - 10, Y2 - 20, -7))
    p.append(P(42.5, 48.5, lambda: window("CI / pipeline", [
        ("✓ lint", GREEN), ("✓ build", GREEN), ("✓ test   (0 tests)", GREEN), ("✓ deploy", GREEN)], w=420, accent=GREEN), C, Y1 - 10, -2))
    p.append(P(48.5, 53.0, lambda: window("status.page", [
        ("● All systems operational", GREEN), ("● API        ok", GREEN), ("● Database   ok?", GREEN)], w=480, accent=GREEN), L + 20, Y1, -3))
    p.append(P(50.0, 53.0, lambda: sticker("DON'T LOOK", INK, CREAM, 48, border=YELLOW), R - 20, Y2 - 10, 8))
    # ---- chorus 1
    p.append(P(53.0, 57.0, lambda: notif("Deploy", "Shipped to production", "Friday, 4:59 PM", ORANGE, "→"), C, Y2, -2))
    p.append(P(57.0, 61.0, lambda: window("prompt", [("> make me an empire", ORANGE_L), ("✓ empire.exe generated", GREEN)], w=480), L + 30, Y1, -3))
    p.append(P(61.0, 65.0, lambda: chart("pitch_deck.pdf — slide 1", [1, 1.3, 1.2, 2, 3.4, 6], label="TAM: $4.2T"), R - 50, Y1, 3))
    p.append(P(65.0, 69.5, lambda: shrug(), C, Y2 + 30, -4))
    p.append(P(69.5, 74.0, lambda: bank("bank — balance", "$1,000,000", "+$999,990 today"), L + 30, Y1, -3))
    p.append(P(74.0, 77.0, lambda: notif("Garage", "Civic → Lambo", "delivery complete", YELLOW, "★"), R - 40, Y2, 3))
    p.append(P(77.5, 84.5, lambda: sticker("AGREED ×47", ORANGE, CREAM, 54), L + 10, Y1 + 30, -6))
    # ---- verse 2
    p.append(P(84.5, 89.5, lambda: window("● LIVE DEMO", [
        ("● REC", RED), "audience: 300 investors", ("demo.mp4 (pre-recorded)", MUTED)], w=460, accent=RED), L + 20, Y1, -3))
    for k, (who, amt) in enumerate((("Sequoia-ish", "$5M term sheet"), ("a16z-ish", "$12M term sheet"), ("Your uncle", "$40 Venmo"))):
        p.append(P(89.5 + k * 0.9, 93.0, (lambda w=who, a=amt: notif("Inbox", w, a, BLUE, "$", w=500)), R - 60, Y2 - 30 + k * 70, 2 - k))
    p.append(P(93.0, 97.5, lambda: sticker("AGENTIC", ORANGE, CREAM, 70), L + 10, Y2, -8))
    p.append(P(95.0, 97.5, lambda: sticker("THE FUTURE", CREAM, INK, 62, border=ORANGE), R - 30, Y1 + 40, 6))
    p.append(P(97.5, 102.0, lambda: window("team.txt", [
        "employees:  1 (me)", "model:      1", "muse:       1", ("engineers:  0", RED)], w=440), C + 140, Y1, 3))
    p.append(P(102.0, 108.5, lambda: chart("valuation", [20, 40, 80, 160, 320], bars=True, label="×2 ×2 ×2"), L + 40, Y1 - 10, -3))
    p.append(P(108.5, 113.0, lambda: newspaper("VISIONARY FOUNDER\nCHANGES EVERYTHING", '"I just type what I need"'), R - 70, Y1 - 10, 3))
    p.append(P(113.0, 117.0, lambda: notif("Bank", "Wire received", "$1,000,000.00 — seven digits", GREEN, "$"), C, Y2, -2))
    p.append(P(117.0, 122.0, lambda: dialog("cloud", "Would you like to scale?", [("Yes", GREEN), ("YES", ORANGE)]), L + 40, Y1, -3))
    # ---- chorus 2
    p.append(P(122.0, 126.0, lambda: notif("Deploy", "Shipped v2", "to 40 regions • 0 reviews", ORANGE, "→"), R - 40, Y2, 3))
    p.append(P(126.0, 130.5, lambda: window("prompt", [("> make the empire bigger", ORANGE_L), ("✓ empire v2 generated", GREEN)], w=500), L + 30, Y1, -3))
    p.append(P(130.5, 135.0, lambda: chart("series_b_deck.pdf", [1, 2, 2.5, 4, 7, 12], label="ARR ↑", col=ORANGE_L), R - 50, Y1, 3))
    p.append(P(135.0, 139.5, lambda: shrug(), C, Y2 + 30, 4))
    p.append(P(139.5, 144.0, lambda: bank("bank — balance", "$10,000,000", "count the zeros: 7"), L + 30, Y1, -3))
    p.append(P(144.0, 146.5, lambda: sticker("★ HERO ★", YELLOW, INK, 64), R - 40, Y2 + 20, 6))
    p.append(P(146.5, 151.5, lambda: sticker("AGREED ×1000", ORANGE, CREAM, 52), L + 20, Y1 + 30, -6))
    # ---- bridge: everything breaks…
    errs = [("prod", "500 Internal Server Error"), ("db", "DATABASE GONE"), ("api", "null is not an object"),
            ("kernel", "Segmentation fault"), ("payments", "all payments failing"), ("dns", "DNS lookup failed"),
            ("auth", "nobody can log in"), ("k8s", "OOMKilled (×312)"), ("build", "FATAL: cannot compile"),
            ("prod", "site is down"), ("queue", "9.4M jobs stuck"), ("cdn", "certificate expired"),
            ("logs", "undefined undefined"), ("backups", "last backup: never"), ("monitor", "everything is red"),
            ("pager", "47 alerts firing"), ("prod", "502 Bad Gateway"), ("git", "merge conflict ×2,041"),
            ("billing", "AWS bill: $84,112"), ("prod", "it's really down")]
    rnd = random.Random(7)
    for k, (ttl, msg) in enumerate(errs):
        t0 = 151.6 + k * 0.6
        x = rnd.uniform(250, 830)
        y = rnd.uniform(860, 1480) if k % 4 else rnd.uniform(1690, 1790)
        p.append(dict(t0=t0, t1=166.8, make=(lambda a=ttl, b=msg: error_win(a, b)), x=x, y=y, rot=rnd.uniform(-7, 7),
                      key=None, reveal=None, flip_at=164.0 + k * 0.07, flip_make=fixed_win))
    p.append(P(155.5, 164.0, lambda: notif("#engineering", "0 members online", "last person who read the code: left", RED, "!"), C, 1755, 0))
    p.append(P(159.5, 164.0, lambda: window("prompt", [
        ("> please fix it", ORANGE_L), ("> please fix it. please.", ORANGE_L), ("thinking…", MUTED)], w=520), C, 1180, -2, reveal=(159.5, 1.3)))
    # …and the AI just fixes it like it's nothing
    p.append(P(167.0, 171.5, lambda: window("time to fix", [
        ("senior team est:  400+ hrs", RED), ("claude:           4.2 sec", GREEN), ("", CREAM), ('"Sure! Anything else?"', CREAM)],
        w=560, accent=GREEN), C, 960, -3))
    p.append(P(165.5, 171.5, lambda: window("update #2,041", [
        ("✓ 1,204 files updated", GREEN), ("✓ all tests passing", GREEN), ("✓ prod restored", GREEN), ("✓ backups (first ever)", GREEN)],
        w=470, accent=GREEN), C + 120, 1755, 2))
    p.append(P(171.5, 176.5, lambda: window("founder.v2", [
        ("✓ founder updated", GREEN), "changelog:", "  + more confident", ("  − knows how it works", MUTED)], w=470, accent=GREEN), C - 110, 1755, -2))
    p.append(P(172.5, 176.5, lambda: sticker("UPDATED ✓", GREEN, INK, 56), R - 20, 930, 7))
    # ---- final chorus
    p.append(P(176.5, 181.0, lambda: notif("Mom", "so proud of you!!", "what do you do exactly?", (230, 110, 160), "♥"), C, Y2, -2))
    p.append(P(181.0, 185.0, lambda: window("tower.yaml", [
        "floors:      88", "view:        incredible", ("foundation:  null", RED), ("supports:    vibes", YELLOW)], w=480), R - 50, Y1, 3))
    p.append(P(185.0, 189.0, lambda: shrug(80), L + 40, Y2 + 30, -5))
    p.append(P(189.0, 193.0, lambda: window("dashboard", [
        ("✓ revenue   ↑", GREEN), ("✓ users     ↑", GREEN), ("✓ uptime    99.9%", GREEN), ("✓ vibes     immaculate", GREEN)],
        w=470, accent=GREEN), R - 50, Y1, 3))
    p.append(P(193.0, 196.5, lambda: bank("bank — balance", "$100,000,000", "count the zeros: 8"), L + 30, Y1, -3))
    p.append(P(196.5, 199.5, lambda: sticker("#1  HERO", YELLOW, INK, 70), R - 40, Y2 + 20, 6))
    p.append(P(199.5, 204.0, lambda: sticker("AGREED ×∞", ORANGE, CREAM, 56), L + 20, Y1 + 30, -6))
    # ---- outro
    p.append(P(204.0, 211.5, lambda: window("terminal — 3:12 AM", [
        ("> one more prompt", ORANGE_L), ("> ok one more", ORANGE_L), ("> last one, i promise", ORANGE_L), ("✓ Here is your code", GREEN)],
        w=500), L + 40, Y1, -3, reveal=(204.0, 1.6)))
    p.append(P(212.0, 219.0, lambda: notif("Claude", "Still shipping…", "while you sleep", ORANGE, "z"), R - 60, Y2 - 30, 3))
    return p


SCALE = 1.15
POPUPS = build()
_cache = {}


def _img(i, which="make", reveal=None):
    k = (i, which, reveal)
    if k not in _cache:
        p = POPUPS[i]
        if which == "make" and p.get("reveal") and reveal is not None:
            # typewriter: rebuild the window with only `reveal` rows (make() is a lambda, so re-run it)
            img = _reveal_window(p, reveal)
        else:
            img = p[which]()
        img = img.resize((int(img.width * SCALE), int(img.height * SCALE)), Image.LANCZOS)
        img = with_shadow(img)
        if p["rot"]:
            img = img.rotate(p["rot"], resample=Image.BICUBIC, expand=True)
        _cache[k] = img
    return _cache[k]


def _reveal_window(p, n):
    # find the window args by calling make with a patched window() that truncates rows
    global window
    orig = window

    def trunc(title, rows, **kw):
        kw["reveal"] = n
        return orig(title, rows, **kw)
    window = trunc
    try:
        return p["make"]()
    finally:
        window = orig


def back_out(x):
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def draw(img, t):
    for i, p in enumerate(POPUPS):
        if not (p["t0"] <= t < p["t1"]):
            continue
        age = t - p["t0"]
        k = min(1.0, age / 0.32)
        scale = back_out(k) if k < 1 else 1.0
        alpha = min(1.0, age / 0.12)
        left = p["t1"] - t
        if left < 0.3:
            alpha *= left / 0.3
            scale *= 0.94 + 0.06 * left / 0.3
        which, sx = "make", 1.0
        reveal = None
        if p.get("reveal"):
            r0, step = p["reveal"]
            reveal = 1 + int((t - r0) / step)
        if p.get("flip_at") is not None and t >= p["flip_at"] - 0.18:
            ft = t - (p["flip_at"] - 0.18)
            if ft < 0.18:
                sx = math.cos(ft / 0.18 * math.pi / 2)
            elif ft < 0.36:
                which = "flip_make"
                sx = math.sin((ft - 0.18) / 0.18 * math.pi / 2)
            else:
                which = "flip_make"
        im = _img(i, which, reveal)
        bob = 5 * math.sin(t * 1.7 + i)
        w = max(2, int(im.width * scale * max(0.02, sx)))
        h = max(2, int(im.height * scale))
        if (w, h) != im.size:
            im = im.resize((w, h), Image.BILINEAR)
        if alpha < 1:
            im = im.copy()
            im.putalpha(im.getchannel("A").point(lambda a: int(a * alpha)))
        img.alpha_composite(im, (int(p["x"] - w / 2), int(p["y"] - h / 2 + bob)))
