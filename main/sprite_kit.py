"""Smooth sprites for the arcade's own games.

A sprite is painted once, 3 times too big, and then scaled down with
smoothscale: that gives soft (anti-aliased) edges that plain pygame.draw
can't. The result is kept in a cache, so drawing it later is just one blit
(fast enough for the Raspberry Pi).

    def paint(p):                     # p is a Pen: coordinates in sprite pixels
        p.poly(p.shade((90, 200, 255), top=1.3, bottom=0.6), [(0, 0), (20, 0), (10, 30)])
        p.circle((255, 255, 255), (10, 8), 3)
    img = sprite(("my_ship",), 20, 30, paint)
    screen.blit(img, img.get_rect(center=(x, y)))
"""
import pygame

SS = 3                      # how much bigger the sprite is painted
_CACHE = {}


def mix(a, b, f):
    """Colour between a (f = 0) and b (f = 1)."""
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


def scale(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


class Gradient:
    """A vertical colour fade, used as the fill of a shape."""
    def __init__(self, top, bottom, mid=None):
        self.top, self.bottom, self.mid = top, bottom, mid

    def at(self, f):
        if self.mid is None:
            return mix(self.top, self.bottom, f)
        return mix(self.top, self.mid, f * 2) if f < 0.5 else mix(self.mid, self.bottom, f * 2 - 1)


class Pen:
    """Draws on the big sprite surface; all numbers are in small sprite pixels."""
    def __init__(self, surf, pad):
        self.surf = surf
        self.pad = pad

    def _p(self, pt):
        return ((pt[0] + self.pad) * SS, (pt[1] + self.pad) * SS)

    def _w(self, width):
        return 0 if width == 0 else max(1, int(width * SS))

    def _outline(self, color, draw):
        """draw(surface, colour) for lines; a see-through colour is blended on top."""
        if len(color) == 4:
            tmp = pygame.Surface(self.surf.get_size(), pygame.SRCALPHA)
            draw(tmp, color)
            self.surf.blit(tmp, (0, 0))
        else:
            draw(self.surf, color)

    @staticmethod
    def shade(color, top=1.35, bottom=0.55, mid=None):
        """A gradient from a lighter to a darker version of color."""
        return Gradient(scale(color, top), scale(color, bottom),
                        scale(color, mid) if mid else None)

    def _fill(self, fill, shape):
        """Draw shape(surface, colour) filled with a colour or a Gradient."""
        if not isinstance(fill, Gradient):
            if len(fill) == 4:                  # see-through: blend it on top
                tmp = pygame.Surface(self.surf.get_size(), pygame.SRCALPHA)
                shape(tmp, fill)
                self.surf.blit(tmp, (0, 0))
            else:
                shape(self.surf, fill)
            return
        mask = pygame.Surface(self.surf.get_size(), pygame.SRCALPHA)
        shape(mask, (255, 255, 255))
        box = mask.get_bounding_rect()
        if box.h == 0:
            return
        grad = pygame.Surface(self.surf.get_size(), pygame.SRCALPHA)
        for yy in range(box.top, box.bottom):
            grad.fill(fill.at((yy - box.top) / max(1, box.h - 1)) + (255,),
                      (box.x, yy, box.w, 1))
        grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        self.surf.blit(grad, (0, 0))

    def poly(self, fill, pts, width=0):
        pts = [self._p(p) for p in pts]
        if width:
            self._outline(fill, lambda s, c: pygame.draw.polygon(s, c, pts, self._w(width)))
        else:
            self._fill(fill, lambda s, c: pygame.draw.polygon(s, c, pts))

    def circle(self, fill, c, r, width=0):
        c = self._p(c)
        if width:
            self._outline(fill, lambda s, col: pygame.draw.circle(s, col, c, int(r * SS), self._w(width)))
        else:
            self._fill(fill, lambda s, col: pygame.draw.circle(s, col, c, int(r * SS)))

    def ellipse(self, fill, rect, width=0):
        x, y = self._p(rect[:2])
        r = pygame.Rect(x, y, rect[2] * SS, rect[3] * SS)
        if width:
            self._outline(fill, lambda s, c: pygame.draw.ellipse(s, c, r, self._w(width)))
        else:
            self._fill(fill, lambda s, col: pygame.draw.ellipse(s, col, r))

    def rect(self, fill, rect, radius=0, width=0):
        x, y = self._p(rect[:2])
        r = pygame.Rect(x, y, rect[2] * SS, rect[3] * SS)
        rad = int(radius * SS)
        if width:
            self._outline(fill, lambda s, c: pygame.draw.rect(s, c, r, self._w(width), border_radius=rad))
        else:
            self._fill(fill, lambda s, col: pygame.draw.rect(s, col, r, border_radius=rad))

    def line(self, color, a, b, width=1):
        self._outline(color, lambda s, c: pygame.draw.line(s, c, self._p(a), self._p(b), self._w(width)))

    def lines(self, color, pts, width=1, closed=False):
        pts = [self._p(p) for p in pts]
        self._outline(color, lambda s, c: pygame.draw.lines(s, c, closed, pts, self._w(width)))


def sprite(key, w, h, paint, pad=2):
    """The cached sprite for key: w x h pixels (plus pad on every side),
    painted by paint(pen). Shapes are drawn with (0, 0) = top left of w x h."""
    img = _CACHE.get(key)
    if img is None:
        big = pygame.Surface(((w + 2 * pad) * SS, (h + 2 * pad) * SS), pygame.SRCALPHA)
        paint(Pen(big, pad))
        img = pygame.transform.smoothscale(big, (w + 2 * pad, h + 2 * pad))
        if len(_CACHE) > 600:
            _CACHE.clear()
        _CACHE[key] = img
    return img


def tinted(img, color, key):
    """img in a flat colour (for hit flashes and outlines), cached by key."""
    out = _CACHE.get(key)
    if out is None:
        out = img.copy()
        out.fill(tuple(color[:3]) + (0,), special_flags=pygame.BLEND_RGBA_MAX)
        out.fill(tuple(color[:3]) + (255,), special_flags=pygame.BLEND_RGBA_MIN)
        _CACHE[key] = out
    return out


def outlined(img, color, key, size=2):
    """img with a coloured outline around it (for enemies another player sent)."""
    out = _CACHE.get(key)
    if out is None:
        flat = tinted(img, color, key + ("flat",))
        w, h = img.get_size()
        out = pygame.Surface((w + 2 * size, h + 2 * size), pygame.SRCALPHA)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            out.blit(flat, (size + dx * size, size + dy * size))
        out.blit(img, (size, size))
        _CACHE[key] = out
    return out


def blit_center(screen, img, x, y):
    screen.blit(img, img.get_rect(center=(int(x), int(y))))
