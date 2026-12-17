"""The pictures in the bars left and right of the game on a wide monitor.

Every game has its own, so the bars look like the game's world goes on
beside the screen: "arcade" (menus), "tetris", "shooter", "pulsar" and
"toss". build() paints one picture for the whole monitor (the middle is
covered by the game anyway). It is made once per game and kept, so it costs
nothing per frame.
"""
import math
import os
import random

import pygame

import fx
from title_ui import (HORIZON, NEON_CYAN, NEON_PINK, SKY_BOTTOM, SKY_TOP, _draw_planet, _mix)
from tetris import COLORS, ROTATIONS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOSS_BACKDROP = os.path.join(ROOT, "startoss", "assets", "space_backdrop.png")


def _gradient(surf, top, bottom):
    dw, dh = surf.get_size()
    for y in range(dh):
        pygame.draw.line(surf, _mix(top, bottom, y / float(dh)), (0, y), (dw, y))


def _nebula(surf, cols, n, seed, k=(0.4, 0.9)):
    """Soft coloured clouds (made at half size and blown up = softer)."""
    dw, dh = surf.get_size()
    rng = random.Random(seed)
    small = pygame.Surface((dw // 2, dh // 2))
    for _ in range(n):
        fx.glow(small, rng.uniform(0, dw // 2), rng.uniform(0, dh // 2),
                rng.choice((40, 60, 80, 100)), rng.choice(cols), rng.uniform(*k))
    surf.blit(pygame.transform.smoothscale(small, (dw, dh)), (0, 0),
              special_flags=pygame.BLEND_RGB_ADD)


def _stars(surf, n, seed, ymax=None, glow_every=9):
    dw, dh = surf.get_size()
    rng = random.Random(seed)
    for i in range(n):
        x, y = rng.uniform(0, dw), rng.uniform(0, ymax or dh)
        b = rng.randint(80, 230)
        pygame.draw.rect(surf, (b, b, min(255, b + 25)), (int(x), int(y), rng.choice((1, 1, 2)), 2))
        if i % glow_every == 0:
            fx.glow(surf, x, y, rng.choice((6, 8, 12)), (120, 150, 255), 0.6)


def _grid(surf, horizon):
    """The arcade's neon floor, vanishing in the middle of the monitor."""
    dw, dh = surf.get_size()
    pygame.draw.rect(surf, (3, 7, 20), (0, horizon, dw, dh - horizon))
    cx = dw // 2
    for i in range(-40, 41):
        pygame.draw.line(surf, (30, 70, 140), (cx + i * 10, horizon), (cx + i * 90, dh), 2)
    for j in range(1, 10):
        d = j / 9.0
        y = horizon + int((dh - horizon) * d * d)
        pygame.draw.line(surf, _mix((12, 30, 70), NEON_CYAN, d), (0, y), (dw, y),
                         1 if d < 0.35 else 2)
    fx.bar_glow(surf, pygame.Rect(0, horizon - 1, dw, 3), NEON_CYAN, 16, 0.7)
    pygame.draw.line(surf, NEON_CYAN, (0, horizon), (dw, horizon), 3)


def _arcade(surf):
    dw, dh = surf.get_size()
    _gradient(surf, SKY_TOP, SKY_BOTTOM)
    _nebula(surf, [(50, 20, 100), (20, 50, 110), (90, 25, 80)], 18, 3, (0.3, 0.7))
    _stars(surf, int(dw * dh / 3000), 11, HORIZON)
    fx.glow(surf, dw // 6, dh // 3, dh // 5, (60, 90, 170), 0.6)
    _draw_planet(surf, dw // 6, dh // 3, dh // 7, (120, 150, 220), (14, 20, 60),
                 ring=(150, 170, 220))
    fx.glow(surf, dw * 5 // 6, HORIZON, dh // 4, (255, 90, 150), 0.7)      # a sunset glow
    _grid(surf, HORIZON)


def _tetris(surf):
    dw, dh = surf.get_size()
    _gradient(surf, (4, 4, 20), (22, 12, 50))
    _nebula(surf, [(60, 20, 110), (20, 40, 110)], 12, 5, (0.3, 0.6))
    _stars(surf, int(dw * dh / 4500), 12)
    rng = random.Random(9)
    cell = 34
    kinds = "ITSZOLJ"
    # neon outlines of pieces floating in the sky
    for i in range(int(dw / 70)):
        kind = kinds[i % 7]
        col = COLORS[kind]
        rot = ROTATIONS[kind][rng.randrange(len(ROTATIONS[kind]))]
        x0, y0 = rng.uniform(0, dw - 4 * cell), rng.uniform(20, dh * 0.62)
        k = rng.uniform(0.25, 0.55)
        for cx, cy in rot:
            r = pygame.Rect(int(x0 + cx * cell), int(y0 + cy * cell), cell - 3, cell - 3)
            fx.glow(surf, r.centerx, r.centery, cell, col, k * 0.6)
            pygame.draw.rect(surf, _mix((10, 10, 30), col, k), r, 2, border_radius=4)
    # a glowing stack of blocks at the bottom, like a well that is almost full
    rows = 5
    for row in range(rows):
        y = dh - (row + 1) * cell
        for c in range(dw // cell + 1):
            if rng.random() < 0.18 + row * 0.12:
                continue
            col = COLORS[rng.choice(kinds)]
            r = pygame.Rect(c * cell, y, cell - 2, cell - 2)
            shade = 0.3 - row * 0.04
            pygame.draw.rect(surf, _mix((8, 8, 20), col, shade), r, border_radius=4)
            pygame.draw.rect(surf, _mix((8, 8, 20), col, shade + 0.3), r, 2, border_radius=4)
    fx.bar_glow(surf, pygame.Rect(0, dh - rows * cell - 2, dw, 2), NEON_PINK, 20, 0.5)


def _shooter(surf):
    dw, dh = surf.get_size()
    surf.fill((2, 3, 12))
    _nebula(surf, [(40, 20, 90), (15, 45, 100), (80, 20, 70), (20, 60, 80)], 30, 7)
    _stars(surf, int(dw * dh / 2500), 13, glow_every=7)
    _draw_planet(surf, dw // 8, int(dh * 0.72), dh // 9, (200, 120, 90), (40, 15, 20),
                 ring=(220, 170, 130))
    fx.glow(surf, dw * 7 // 8, dh // 4, dh // 6, (80, 140, 255), 0.5)
    _draw_planet(surf, dw * 7 // 8, dh // 4, dh // 14, (120, 200, 255), (10, 30, 60))
    rng = random.Random(17)                       # far away ships flying up
    for _ in range(int(dw / 160)):
        x, y = rng.uniform(0, dw), rng.uniform(dh * 0.2, dh * 0.9)
        s = rng.uniform(0.6, 1.0)
        fx.glow(surf, x, y + 14 * s, 10 * s, (70, 130, 255), 0.6)
        pygame.draw.polygon(surf, (60, 80, 120), [(x, y - 12 * s), (x - 9 * s, y + 9 * s),
                                                  (x, y + 4 * s), (x + 9 * s, y + 9 * s)])


def _pulsar(surf):
    dw, dh = surf.get_size()
    _gradient(surf, (2, 4, 16), (10, 14, 40))
    _nebula(surf, [(40, 30, 110), (20, 50, 120)], 14, 21, (0.3, 0.6))
    _stars(surf, int(dw * dh / 3500), 23)
    # a pulsar on each side: a bright star sending out two beams of light
    for px, py, tilt in ((dw // 7, dh * 0.3, 0.5), (dw * 6 // 7, dh * 0.7, -0.6)):
        for a in (tilt, tilt + math.pi):
            for k in range(1, 30):
                d = k * 14
                fx.glow(surf, px + math.cos(a) * d, py + math.sin(a) * d, 16 - k * 0.3,
                        (150, 120, 255), 0.5 * (1 - k / 30.0))
        for r, k in ((120, 0.35), (60, 0.6), (26, 1.0)):
            fx.glow(surf, px, py, r, (190, 170, 255), k)
        for ring in (70, 110, 150):
            pygame.draw.circle(surf, (40, 50, 110), (int(px), int(py)), ring, 1)


def _toss(surf):
    dw, dh = surf.get_size()
    try:
        bd = pygame.image.load(TOSS_BACKDROP).convert()
    except (pygame.error, FileNotFoundError):
        _arcade(surf)
        return
    scale = dh / float(bd.get_height())
    bd = pygame.transform.smoothscale(bd, (max(1, int(bd.get_width() * scale)), dh))
    x = 0
    flip = False
    while x < dw:                                  # side by side, every other one mirrored
        surf.blit(pygame.transform.flip(bd, True, False) if flip else bd, (x, 0))
        x += bd.get_width()
        flip = not flip
    dark = pygame.Surface((dw, dh))
    dark.fill((150, 150, 165))                     # a bit darker than the game itself
    surf.blit(dark, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    _stars(surf, int(dw * dh / 6000), 31, glow_every=5)


THEMES = {"arcade": _arcade, "tetris": _tetris, "shooter": _shooter, "pulsar": _pulsar,
          "toss": _toss}


def build(size, theme):
    surf = pygame.Surface(size).convert()
    THEMES.get(theme, _arcade)(surf)
    return surf
