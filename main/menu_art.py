"""Detailed pieces for the arcade's menus (used by title_ui.py and main.py):
the neon buttons, small icons on the buttons, framed glass panels and the
card icons of Blip Dash and Core Guard.

Everything is painted once with sprite_kit (big, then shrunk = smooth edges)
and cached, so a menu frame is just a few blits on the Raspberry Pi.
"""
import math

import pygame

import sprite_kit as kit
from sprite_kit import Gradient, mix

WHITE = (255, 255, 255)
CYAN = (90, 185, 255)
GOLD = (255, 200, 70)


# ----------------------------------------------------------------------
# Buttons
# ----------------------------------------------------------------------
def button(w, h, sel, accent=CYAN):
    """A glass button: lit from the top, an inner line, a shine on top,
    corner brackets and two little light slots at the ends."""
    def paint(p):
        top, bottom = ((74, 54, 160), (22, 26, 84)) if sel else ((34, 26, 74), (11, 8, 30))
        r = h / 2 - 6
        p.rect((8, 6, 22, 235) if not sel else (20, 18, 60, 240), (0, 0, w, h), r)
        p.rect(Gradient(top, bottom, mix(top, bottom, 0.4)), (1.5, 1.5, w - 3, h - 3), r - 1)
        p.rect((255, 255, 255, 46 if sel else 22), (10, 3, w - 20, h * 0.36), r / 2)   # top shine
        p.rect(mix(top, WHITE, 0.25) + (150,), (4, 4, w - 8, h - 8), r - 3, width=1)  # inner line
        edge = mix(accent, WHITE, 0.2) if sel else (70, 54, 130)
        p.rect(edge, (0.5, 0.5, w - 1, h - 1), r, width=2 if sel else 1.6)
        # light slots at both ends
        for x in (14, w - 20):
            p.rect((6, 6, 16), (x, h / 2 - 7, 6, 14), 3)
            p.rect(accent if sel else (60, 50, 110), (x + 1.5, h / 2 - 5.5, 3, 11), 1.5)
        # corner brackets
        b = 12
        col = accent if sel else (110, 90, 190)
        for cx, cy, dx, dy in ((r * 0.55, 2.5, 1, 1), (w - r * 0.55, 2.5, -1, 1),
                               (r * 0.55, h - 2.5, 1, -1), (w - r * 0.55, h - 2.5, -1, -1)):
            p.lines(col, [(cx + dx * b, cy), (cx, cy), (cx, cy + dy * 6)], 2)
        # a row of tiny ticks in the middle of the bottom edge
        for k in range(-3, 4):
            p.line(mix(col, (0, 0, 0), 0.3), (w / 2 + k * 7, h - 4), (w / 2 + k * 7, h - 6.5), 1)
    return kit.sprite(("menu_button", w, h, sel, accent), w, h, paint, pad=0)


# which icon a button gets: the first rule whose word is in the label
ICON_RULES = (("SINGLE", "play"), ("RESUME", "play"), ("PLAY AGAIN", "again"),
              ("RESTART", "again"), ("MODE", "mode"), ("LEVEL", "level"),
              ("MULTI", "people"), ("SCORE", "trophy"), ("WITHOUT HOST", "antenna"),
              ("JOIN", "join"), ("HOST MENU", "antenna"), ("BACK", "back"),
              ("MAIN MENU", "home"), ("LEAVE", "exit"), ("STOP", "stop"), ("END", "stop"),
              ("VIEW", "eye"), ("PLAY GAME", "play"), ("HOW TO", "info"))


def icon_name(label):
    for word, name in ICON_RULES:
        if word in label:
            return name
    return "star"


def icon(name, col, size=24):
    """A small line icon (size x size), painted once."""
    def paint(p):
        s = size
        c = s / 2
        lw = max(1.6, s / 11)
        if name == "play":
            p.poly(col, [(s * 0.3, s * 0.18), (s * 0.82, c), (s * 0.3, s * 0.82)])
        elif name == "again":
            pts = [(c + math.cos(a) * s * 0.34, c + math.sin(a) * s * 0.34)
                   for a in [math.radians(d) for d in range(-60, 230, 15)]]
            p.lines(col, pts, lw)
            x, y = pts[0]
            p.poly(col, [(x - s * 0.16, y - s * 0.02), (x + s * 0.12, y - s * 0.1), (x + s * 0.02, y + s * 0.2)])
        elif name == "mode":                             # sliders
            for i, k in enumerate((0.35, 0.7, 0.5)):
                y = s * (0.22 + 0.28 * i)
                p.line(col, (s * 0.12, y), (s * 0.88, y), lw * 0.8)
                p.circle(col, (s * (0.12 + 0.76 * k), y), s * 0.1)
        elif name == "level":                            # bars going up
            for i in range(4):
                hgt = s * (0.2 + 0.2 * i)
                p.rect(col, (s * (0.12 + 0.2 * i), s * 0.88 - hgt, s * 0.14, hgt), 1)
        elif name == "people":
            for dx, k in ((-0.17, 0.85), (0.17, 1.0)):
                cx = c + dx * s
                p.circle(mix(col, (0, 0, 0), 1 - k), (cx, s * 0.33), s * 0.14)
                p.rect(mix(col, (0, 0, 0), 1 - k), (cx - s * 0.2, s * 0.52, s * 0.4, s * 0.34), s * 0.15)
        elif name == "trophy":
            p.poly(col, [(s * 0.25, s * 0.15), (s * 0.75, s * 0.15), (s * 0.68, s * 0.5),
                         (s * 0.55, s * 0.6), (s * 0.45, s * 0.6), (s * 0.32, s * 0.5)])
            p.rect(col, (s * 0.44, s * 0.58, s * 0.12, s * 0.16))
            p.rect(col, (s * 0.3, s * 0.74, s * 0.4, s * 0.1), 1)
            for side in (-1, 1):
                p.circle(col, (c + side * s * 0.3, s * 0.3), s * 0.11, lw * 0.8)
        elif name == "antenna":
            p.line(col, (c, s * 0.45), (c, s * 0.9), lw)
            p.circle(col, (c, s * 0.4), s * 0.08)
            for r in (0.2, 0.34):
                for side in (-1, 1):
                    pts = [(c + side * math.cos(a) * s * r, s * 0.4 - math.sin(a) * s * r)
                           for a in [math.radians(d) for d in range(-40, 50, 10)]]
                    p.lines(col, pts, lw * 0.8)
        elif name == "join":                             # an arrow into a box
            p.rect(col, (s * 0.45, s * 0.15, s * 0.4, s * 0.7), 2, width=lw)
            p.line(col, (s * 0.1, c), (s * 0.6, c), lw)
            p.poly(col, [(s * 0.6, s * 0.32), (s * 0.78, c), (s * 0.6, s * 0.68)])
        elif name in ("back", "exit"):
            p.line(col, (s * 0.28, c), (s * 0.85, c), lw)
            p.poly(col, [(s * 0.1, c), (s * 0.38, s * 0.24), (s * 0.38, s * 0.76)])
            if name == "exit":
                p.line(col, (s * 0.88, s * 0.2), (s * 0.88, s * 0.8), lw)
        elif name == "home":
            p.poly(col, [(c, s * 0.12), (s * 0.9, s * 0.48), (s * 0.1, s * 0.48)])
            p.rect(col, (s * 0.22, s * 0.46, s * 0.56, s * 0.42))
            p.rect((10, 8, 30), (s * 0.43, s * 0.62, s * 0.14, s * 0.26))
        elif name == "stop":
            p.rect(col, (s * 0.2, s * 0.2, s * 0.6, s * 0.6), 3)
        elif name == "eye":
            p.ellipse(col, (s * 0.08, s * 0.28, s * 0.84, s * 0.44), lw)
            p.circle(col, (c, c), s * 0.13)
        elif name == "info":
            p.circle(col, (c, c), s * 0.4, lw)
            p.circle(col, (c, s * 0.32), s * 0.06)
            p.rect(col, (c - s * 0.05, s * 0.44, s * 0.1, s * 0.3), 1)
        else:                                            # a little 4-point star
            p.poly(col, [(c, s * 0.1), (c + s * 0.1, c - s * 0.1), (s * 0.9, c),
                         (c + s * 0.1, c + s * 0.1), (c, s * 0.9), (c - s * 0.1, c + s * 0.1),
                         (s * 0.1, c), (c - s * 0.1, c - s * 0.1)])
    return kit.sprite(("menu_icon", name, col, size), size, size, paint, pad=1)


# ----------------------------------------------------------------------
# Panels
# ----------------------------------------------------------------------
def panel(w, h, accent=CYAN, header=False):
    """A framed glass panel: dark see-through glass, a thin border, glowing
    corner brackets, small ticks on the sides and (header=True) a title bar."""
    def paint(p):
        r = 16
        p.rect((4, 8, 24, 205), (0, 0, w, h), r)
        for i in range(10):                                  # light falling in from the top
            p.rect(mix(accent, (0, 0, 0), 0.6) + (int(22 * (1 - i / 10.0)),),
                   (2, 2 + i * 3, w - 4, 3), 1)
        p.rect(mix(accent, (20, 30, 60), 0.55), (0.5, 0.5, w - 1, h - 1), r, width=1.5)
        p.rect(mix(accent, (0, 0, 0), 0.5) + (120,), (5, 5, w - 10, h - 10), r - 4, width=1)
        if header:
            p.rect(mix(accent, (0, 0, 0), 0.65) + (200,), (6, 6, w - 12, 30), 10)
            p.line(mix(accent, WHITE, 0.1), (20, 36), (w - 20, 36), 1.2)
        b = 26
        for cx, cy, dx, dy in ((3, 3, 1, 1), (w - 3, 3, -1, 1), (3, h - 3, 1, -1), (w - 3, h - 3, -1, -1)):
            p.lines(accent, [(cx + dx * b, cy), (cx + dx * 6, cy), (cx, cy + dy * 6), (cx, cy + dy * b)], 3)
        for side in (0, w):                                   # ticks along the sides
            for k in range(5):
                y = h / 2 + (k - 2) * 9
                x = side + (5 if side == 0 else -5)
                p.line(mix(accent, (0, 0, 0), 0.25), (x - 3, y), (x + 3, y), 1.2)
    return kit.sprite(("menu_panel", w, h, accent, header), w, h, paint, pad=0)


def medal(rank, size=26):
    """A round medal with the rank number's colour (gold, silver, bronze, then blue)."""
    cols = ((255, 205, 60), (205, 215, 235), (220, 140, 80))
    col = cols[rank] if rank < 3 else (90, 120, 190)

    def paint(p):
        c = size / 2
        p.circle(mix(col, (0, 0, 0), 0.55), (c, c), c - 0.5)
        p.circle(Gradient(mix(col, WHITE, 0.5), mix(col, (0, 0, 0), 0.3)), (c, c), c - 2)
        p.circle(mix(col, WHITE, 0.6), (c, c), c - 4.5, 1)
    return kit.sprite(("menu_medal", rank, size), size, size, paint, pad=1)


# ----------------------------------------------------------------------
# Card icons (100 x 100) for the arcade's own MORE GAMES
# ----------------------------------------------------------------------
def blip_icon(screen, box, t):
    """Blip Dash: a synthwave sun, a neon wall and Blip flying past."""
    def paint(p):
        p.rect(Gradient((14, 8, 40), (70, 20, 90)), (0, 0, 100, 100), 10)
        for y in range(0, 26, 2):                          # sun with stripes
            if y > 12 and (y // 2) % 2:
                continue
            half = math.sqrt(max(0, 26 ** 2 - (26 - y) ** 2))
            p.rect(mix((255, 220, 90), (255, 70, 150), y / 26.0), (50 - half, 46 + y, half * 2, 2))
        p.rect((40, 14, 70), (0, 72, 100, 28))
        for i in range(-3, 4):
            p.line((180, 40, 160), (50 + i * 14, 72), (50 + i * 34, 100), 1)
        p.line((255, 90, 190), (0, 72), (100, 72), 2)
        for x0, y0, y1 in ((66, 0, 32), (66, 62, 72)):    # a pink wall with a gap
            p.rect(Gradient((110, 30, 90), (60, 14, 60)), (x0, y0, 18, y1 - y0))
            p.rect((255, 70, 170), (x0, y0, 18, y1 - y0), width=1.5)
        for y in (32, 62):
            p.rect((255, 230, 245), (x0 - 3, y - 3, 24, 6), 3)
    screen.blit(kit.sprite(("icon_blip",), 100, 100, paint, pad=0), box)
    bob = 5 * math.sin(t * 5) if t else 0
    x, y = box.x + 38, box.y + 46 + bob
    pygame.draw.circle(screen, (120, 60, 220), (int(x - 12), int(y - 3)), 7)
    pygame.draw.circle(screen, (120, 60, 220), (int(x + 12), int(y - 3)), 7)
    pygame.draw.circle(screen, (20, 70, 110), (int(x), int(y)), 11)
    pygame.draw.circle(screen, (60, 240, 255), (int(x), int(y)), 11, 2)
    pygame.draw.circle(screen, WHITE, (int(x + 4), int(y - 1)), 5)
    pygame.draw.circle(screen, (10, 10, 30), (int(x + 6), int(y - 1)), 2)


def core_icon(screen, box, t):
    """Core Guard: the core in its ring, the shield turning, a shot coming in."""
    def paint(p):
        p.rect(Gradient((24, 8, 50), (6, 4, 20)), (0, 0, 100, 100), 10)
        p.circle((120, 70, 220), (50, 50), 42, 1.5)
        p.circle((40, 30, 90), (50, 50), 30, 1)
        for a in range(4):
            ang = a * math.pi / 2
            p.circle((12, 7, 30), (50 + math.cos(ang) * 42, 50 + math.sin(ang) * 42), 6)
            p.circle((110, 70, 200), (50 + math.cos(ang) * 42, 50 + math.sin(ang) * 42), 6, 1.2)
        p.circle(Gradient((90, 210, 255), (10, 40, 80)), (50, 50), 11)
        p.circle(WHITE, (50, 50), 4)
    screen.blit(kit.sprite(("icon_core",), 100, 100, paint, pad=0), box)
    cx, cy = box.x + 50, box.y + 50
    a0 = (t * 1.5) if t else -math.pi / 2
    pts = [(cx + math.cos(a0 + k * 0.1) * 24, cy + math.sin(a0 + k * 0.1) * 24) for k in range(-6, 7)]
    pygame.draw.lines(screen, (60, 240, 255), False, pts, 5)
    pygame.draw.lines(screen, WHITE, False, pts, 1)
    d = 40 - ((t * 30) % 22 if t else 8)
    sx, sy = cx, cy + d
    pygame.draw.polygon(screen, (255, 90, 170), [(sx, sy - 7), (sx - 6, sy + 6), (sx + 6, sy + 6)])
