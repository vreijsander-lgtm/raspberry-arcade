"""Light effects for the arcade's own games: soft glows and flying sparks.

Glows are added on top of the picture (like light), so they look bright on
the dark backgrounds. Every glow picture is made once and then reused, so
this stays fast on a Raspberry Pi. sparks() needs no memory at all: where the
sparks are follows from the effect's age and a seed, so it also works for
the pictures the host sends in multiplayer.
"""
import math
import random

import pygame

_GLOWS = {}
_BARS = {}


def _shade(color, k):
    """color made darker by k (0..1), in 8 steps (so few pictures are cached)."""
    q = max(1, min(8, int(round(k * 8)))) / 8.0
    return tuple(int(c * q) for c in color[:3])


def glow_sprite(r, color):
    """A round glow: bright in the middle, fading out to black at radius r."""
    key = (r, color)
    s = _GLOWS.get(key)
    if s is None:
        if len(_GLOWS) > 800:
            _GLOWS.clear()
        s = pygame.Surface((r * 2, r * 2))
        for i in range(r, 0, -1):
            f = (1.0 - i / float(r)) ** 1.7
            pygame.draw.circle(s, tuple(int(c * f) for c in color), (r, r), i)
        _GLOWS[key] = s
    return s


def glow(screen, x, y, r, color, k=1.0):
    """Add a round glow of radius r at (x, y). k = how bright (0..1)."""
    if k <= 0.06:
        return
    r = max(2, int(r) // 2 * 2)
    col = _shade(color, k) if k < 1 else tuple(color[:3])
    screen.blit(glow_sprite(r, col), (int(x) - r, int(y) - r),
                special_flags=pygame.BLEND_RGB_ADD)


def bar_glow(screen, rect, color, pad=14, k=1.0, hollow=False):
    """Add a soft glow around a rectangle (paddles, walls, rows).
    hollow=True: only the glow outside the rectangle (when something solid is
    drawn on it anyway, like a card or a button: less work)."""
    if k <= 0.06:
        return
    col = _shade(color, k) if k < 1 else tuple(color[:3])
    key = (rect.w, rect.h, pad, col)
    s = _BARS.get(key)
    if s is None:
        if len(_BARS) > 300:
            _BARS.clear()
        s = pygame.Surface((rect.w + 2 * pad, rect.h + 2 * pad))
        for i in range(pad, 0, -2):
            f = (1.0 - i / float(pad)) ** 1.6 * 0.8
            r = pygame.Rect(pad - i, pad - i, rect.w + 2 * i, rect.h + 2 * i)
            pygame.draw.rect(s, tuple(int(c * f) for c in col), r,
                             border_radius=min(r.w, r.h) // 2)
        pygame.draw.rect(s, col, (pad, pad, rect.w, rect.h), border_radius=min(rect.w, rect.h) // 2)
        _BARS[key] = s
    x, y = rect.x - pad, rect.y - pad
    if not hollow:
        screen.blit(s, (x, y), special_flags=pygame.BLEND_RGB_ADD)
        return
    fw, fh = s.get_size()
    for area in ((0, 0, fw, pad), (0, fh - pad, fw, pad),            # top, bottom
                 (0, pad, pad, rect.h), (fw - pad, pad, pad, rect.h)):  # left, right
        screen.blit(s, (x + area[0], y + area[1]), area, special_flags=pygame.BLEND_RGB_ADD)


def sparks(screen, x, y, f, color, n=10, dist=60, seed=0, size=3, up=0.0):
    """n sparks flying out of (x, y). f = how far the effect is (0 = start,
    1 = gone). up > 0 makes them fall back down a little (gravity)."""
    if f >= 1:
        return
    rng = random.Random(seed)
    k = 1.0 - f
    ease = 1.0 - (1.0 - f) ** 2
    for _ in range(n):
        a = rng.uniform(0, math.tau)
        d = dist * rng.uniform(0.45, 1.0) * ease
        px = x + math.cos(a) * d
        py = y + math.sin(a) * d + up * f * f
        tx = x + math.cos(a) * d * 0.72
        ty = y + math.sin(a) * d * 0.72 + up * f * f * 0.7
        pygame.draw.line(screen, _shade(color, k * 0.8), (tx, ty), (px, py), max(1, int(size * k)))
        glow(screen, px, py, size * 3, color, k * 0.9)


def flash(screen, x, y, f, color, r=40):
    """A quick round flash of light that grows and fades."""
    if f < 1:
        glow(screen, x, y, r * (0.6 + 0.6 * f), color, (1.0 - f) ** 1.5)
