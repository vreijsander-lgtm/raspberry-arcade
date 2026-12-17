"""
The ICT-Academie Arcade - the animated start screen (the games menu), plus the main
menus of the games, in a space-saga style: deep space, ringed planets, a gold
title and hologram-blue panels.

This is a mixin like shooter_ui: main.py's App inherits from it, so it can use
App's helpers (self.text, self.sprite, self.draw_player_ship, self.boards, ...).

Everything expensive (gradient background, glowing logo, star burst) is drawn
once and cached; each frame only blits those and draws a few lines, so it stays
smooth on a Raspberry Pi 4. Only plain pygame 2 features are used (the Pi's
apt package is not pygame-ce).
"""
import math
import os
import random
import time

import pygame

import fx
import menu_art
from common import W, H, WHITE, GOLD
from tetris import COLORS, ROTATIONS

ARCADE_NAME = "ICT-ACADEMIE ARCADE"

# (the names are from the old neon look; the colours are the space-saga theme)
NEON_CYAN = (90, 185, 255)       # hologram blue
NEON_PINK = (255, 175, 50)       # saga gold
SKY_TOP = (1, 2, 10)
SKY_BOTTOM = (12, 18, 46)
PANEL_EDGE = (60, 90, 150)       # thin border of panels and buttons
PANEL_FILL = (6, 12, 30)

LOGO_Y = 262                     # centre line of the big ARCADE word
# The game cards: big enough to read the name of whoever made the game. When
# there are more games than fit, the list scrolls (arrows on the right).
CARD_W, CARD_H = 460, 92
CARD_STEP = 100                  # from one card to the next
CARD_Y0 = 490                    # centre of the top card
CARDS_SHOWN = 4                  # how many cards fit above the neon grid
FOLDER_Y0 = 232                  # the MORE GAMES folder: centre of its top card
FOLDER_SHOWN = 6                 # and how many cards it shows at once
HORIZON = 838                    # top of the neon grid at the bottom

# the games' main menus
MENU_W, MENU_H = 400, 56         # one neon button
MENU_STEP = 70
# behind a game's menu: a darker, blurry picture of the game itself
# (main/previews/<menu>.png, made by main/make_previews.py)
PREVIEW_DRIFT = 14                 # how far the menu's game picture drifts (pixels)
# the colour of the lights rising in each game's menu
MENU_ACCENT = {"main": (255, 90, 170), "sh_main": (80, 170, 255), "pu_main": (170, 110, 255),
               "st_main": (255, 200, 80)}
PREVIEW_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "previews")
BUTTON_FILL = (16, 10, 40)
BUTTON_EDGE = (70, 50, 130)

# all other screens
GRID_Y = 880                     # their neon grid sits a bit lower
HUD_LABEL = (140, 170, 230)
MEDALS = ((255, 205, 60), (205, 215, 235), (220, 140, 80))   # gold, silver, bronze
MENU_GAME_OF = {"main": "tetris", "sh_main": "shooter", "pu_main": "pulsar", "st_main": "toss"}
TICKER_GAMES = [("TETRIS", "tetris"), ("SPACE SHOOTER", "shooter"), ("PULSAR", "pulsar"),
                ("STAR TOSS", "toss")]


# what each of the arcade's own games' cards says:
# state -> (tag line, which scoreboard, who made it)
# (games from more_games/ use their own TITLE, AUTHOR and DESCRIPTION)
CARD_INFO = {
    "main": ("STACK THE BLOCKS", "tetris", "SANDER"),
    "sh_main": ("BLAST THE ALIENS", "shooter", "SANDER"),
    "pu_main": ("FASTER EVERY POINT", "pulsar", "SANDER"),
    "st_main": ("SPIN, THROW, FLY HIGH", "toss", "SANDER"),
    "folder": ("TETRIS, SPACE SHOOTER, PULSAR, ...", None, "SANDER"),
}

def _mix(a, b, f):
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


def _draw_planet(surf, cx, cy, r, light, dark, ring=None, bands=True):
    """A shaded planet (light from the top right), maybe with a ring."""
    if ring:                                       # back half of the ring
        rr = pygame.Rect(0, 0, int(r * 3.4), int(r * 0.8))
        rr.center = (cx, cy)
        pygame.draw.ellipse(surf, ring, rr, max(2, r // 18))
    for i in range(r, 0, -2):
        f = i / float(r)
        pygame.draw.circle(surf, _mix(light, dark, f ** 1.6),
                           (int(cx + (1 - f) * r * 0.35), int(cy - (1 - f) * r * 0.35)), i)
    if bands:
        for k in range(-3, 4):
            y = cy + k * r // 4
            half = int(math.sqrt(max(0, r * r - (y - cy) ** 2)) * 0.92)
            if half > 4:
                pygame.draw.line(surf, _mix(dark, light, 0.35), (cx - half, y), (cx + half, y), 2)
    pygame.draw.circle(surf, _mix(light, (255, 255, 255), 0.4), (cx, cy), r, 2)
    if ring:                                       # front half of the ring
        rr = pygame.Rect(0, 0, int(r * 3.4), int(r * 0.8))
        rr.center = (cx, cy)
        clip = surf.get_clip()
        surf.set_clip(pygame.Rect(0, cy, surf.get_width(), surf.get_height()))
        pygame.draw.ellipse(surf, ring, rr, max(2, r // 18))
        surf.set_clip(clip)


def _blur(surf, factor):
    """Cheap blur: shrink and grow again (works in every pygame 2)."""
    w, h = surf.get_size()
    small = pygame.transform.smoothscale(surf, (max(1, w // factor), max(1, h // factor)))
    return pygame.transform.smoothscale(small, (w, h))


class TitleUI:
    # ------------------------------------------------------------------
    # Cached artwork
    # ------------------------------------------------------------------
    def _spaced(self, font, text, color, spacing):
        """Text with extra room between the letters."""
        imgs = [font.render(ch, True, color) for ch in text]
        w = sum(i.get_width() for i in imgs) + spacing * (len(imgs) - 1)
        h = max(i.get_height() for i in imgs)
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        x = 0
        for img in imgs:
            surf.blit(img, (x, 0))
            x += img.get_width() + spacing
        return surf

    def _neon(self, core, glow_color, pad=28, strength=3):
        """Put a soft neon glow around an already rendered text surface.
        glow_color None = every letter glows in its own colour."""
        w, h = core.get_size()
        out = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)
        tinted = core.copy()
        if glow_color is not None:
            tinted.fill(glow_color + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        glow = pygame.Surface(out.get_size(), pygame.SRCALPHA)
        glow.blit(tinted, (pad, pad))
        glow = _blur(glow, 7)
        for _ in range(strength):
            out.blit(glow, (0, 0))
        out.blit(core, (pad, pad))
        return out

    def _gradient_text(self, font, text, top, bottom, spacing):
        mask = self._spaced(font, text, WHITE, spacing)
        w, h = mask.get_size()
        grad = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            f = max(0.0, min(1.0, (y - h * 0.18) / (h * 0.62)))
            pygame.draw.line(grad, _mix(top, bottom, f) + (255,), (0, y), (w, y))
        grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return grad

    def _title_assets(self):
        a = self.__dict__.get("_title_art")
        if a:
            return a
        a = {}
        # sky
        bg = pygame.Surface((W, H)).convert()
        for y in range(H):
            pygame.draw.line(bg, _mix(SKY_TOP, SKY_BOTTOM, y / float(H)), (0, y), (W, y))
        import side_art                            # (soft nebula clouds)
        side_art._nebula(bg, [(50, 20, 100), (20, 50, 110), (90, 25, 80)], 14, 4, (0.3, 0.7))
        fx.glow(bg, 470, 640, 170, (70, 100, 200), 0.7)         # the planets' atmosphere
        _draw_planet(bg, 470, 640, 120, (120, 150, 220), (14, 20, 60), ring=(150, 170, 220))
        fx.glow(bg, 70, 455, 56, (230, 150, 90), 0.45)
        fx.glow(bg, W // 2, HORIZON, 200, (255, 80, 160), 0.35)  # light on the horizon
        _draw_planet(bg, 70, 455, 34, (230, 190, 140), (60, 35, 25), bands=False)
        a["bg"] = bg
        # stars: (x, y, speed, brightness, size)
        rng = random.Random(7)
        a["stars"] = [(rng.uniform(0, W), rng.uniform(0, H), rng.choice((10, 22, 40)),
                       rng.randint(110, 255), rng.choice((1, 1, 2)))
                      for _ in range(140)]
        # soft glow of the star
        R = 250
        glow = pygame.Surface((R * 2, R * 2), pygame.SRCALPHA)
        for r in range(R, 0, -3):
            f = 1 - r / float(R)
            color = _mix((40, 70, 180), (255, 245, 220), f ** 2)
            pygame.draw.circle(glow, color + (int(150 * f ** 2.2),), (R, R), r)
        a["glow"] = glow
        # star burst rays (rotated every frame)
        S = 520
        rays = pygame.Surface((S, S), pygame.SRCALPHA)
        c = S // 2
        for i in range(16):
            ang = i * math.tau / 16
            length = c if i % 2 == 0 else c * 0.62
            half = 0.05 if i % 2 == 0 else 0.035
            pts = [(c + math.cos(ang - half) * 18, c + math.sin(ang - half) * 18),
                   (c + math.cos(ang) * length, c + math.sin(ang) * length),
                   (c + math.cos(ang + half) * 18, c + math.sin(ang + half) * 18)]
            pygame.draw.polygon(rays, (255, 210, 150, 46 if i % 2 == 0 else 30), pts)
        a["rays"] = _blur(rays, 2)
        # logo
        f_school = pygame.font.Font(None, 60)
        f_big = pygame.font.Font(None, 150)
        a["school"] = self._neon(self._spaced(f_school, "ICT-ACADEMIE", (220, 240, 255), 6),
                                 NEON_CYAN, 24, 3)
        big = self._gradient_text(f_big, "ARCADE", (255, 250, 215), (225, 130, 20), 4)
        shadow = self._spaced(f_big, "ARCADE", (45, 25, 0), 4)
        both = pygame.Surface((big.get_width(), big.get_height() + 8), pygame.SRCALPHA)
        both.blit(shadow, (0, 8))
        both.blit(big, (0, 0))
        a["logo"] = self._neon(both, NEON_PINK, 30, 3)
        # the star sits inside the "D" of ARCADE: work out where that is
        d_img = f_big.render("D", True, WHITE)
        total = sum(f_big.size(ch)[0] for ch in "ARCADE") + 4 * 5
        dx = (sum(f_big.size(ch)[0] for ch in "ARCA") + 4 * 4 + d_img.get_width() / 2.0
              - total / 2.0)
        dy = d_img.get_bounding_rect().centery - d_img.get_height() / 2.0 - 4
        a["o_offset"] = (int(round(dx)), int(round(dy)))
        # the glow never moves, so paint it into the sky once
        gx, gy = W // 2 + a["o_offset"][0], LOGO_Y + a["o_offset"][1]
        bg.blit(glow, glow.get_rect(center=(gx, gy)))
        a["rays_cache"] = (None, None)
        # fonts and the card panel
        a["f_card"] = pygame.font.Font(None, 52)
        a["f_card_s"] = pygame.font.Font(None, 40)
        panel = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
        pygame.draw.rect(panel, PANEL_FILL + (225,), panel.get_rect(), border_radius=18)
        a["panel"] = panel
        self.__dict__["_title_art"] = a
        return a

    # ------------------------------------------------------------------
    # The screen
    # ------------------------------------------------------------------
    def draw_games(self):
        a = self._title_assets()
        scr = self.screen
        t = time.monotonic()
        scr.blit(a["bg"], (0, 0))
        # drifting, twinkling stars
        for sx, sy, sp, br, size in a["stars"]:
            y = (sy + t * sp) % H
            if y > HORIZON:
                continue
            tw = 0.65 + 0.35 * math.sin(t * 2.5 + sx)
            b = int(br * tw)
            pygame.draw.rect(scr, (b, b, min(255, b + 20)), (int(sx), int(y), size, size))
            if br > 235 and size == 2:                    # the brightest ones twinkle
                fx.glow(scr, sx, y, 9, (150, 180, 255), tw - 0.3)
        self.draw_shooting_stars(t)
        self.draw_satellite(t)
        self.draw_score_ticker(t)
        self.draw_hud_corners(t, 44, HORIZON - 12)

        # the star: a slowly turning star burst coming out of the "D"
        cx = W // 2
        ox, oy = a["o_offset"]
        sx, sy = cx + ox, LOGO_Y + oy
        angle = round((t * 7) % 45 * 2) / 2.0      # 16 rays repeat every 45 degrees
        if a["rays_cache"][0] != angle:            # only re-turn when it changed
            a["rays_cache"] = (angle, pygame.transform.rotate(a["rays"], angle))
        rays = a["rays_cache"][1]
        scr.blit(rays, rays.get_rect(center=(sx, sy)))

        # the logo, gently floating; the star shines through the D
        bob = int(4 * math.sin(t * 1.6))
        pulse = 0.5 + 0.5 * math.sin(t * 2.4)
        pygame.draw.circle(scr, (150, 200, 255), (sx, sy + bob), int(19 + 4 * pulse))
        pygame.draw.circle(scr, (240, 248, 255), (sx, sy + bob), int(11 + 3 * pulse))
        fx.glow(scr, sx, sy + bob, 60, (200, 220, 255), 0.4 + 0.3 * pulse)
        scr.blit(a["school"], a["school"].get_rect(center=(cx, 150 + bob)))
        logo_rect = a["logo"].get_rect(center=(cx, LOGO_Y + bob))
        scr.blit(a["logo"], logo_rect)
        # a shine that runs over the logo every few seconds
        sweep = (t * 0.5) % 3.0
        if sweep < 1.0:
            scr.set_clip(logo_rect.inflate(-30, -50))
            gx = logo_rect.x + sweep * logo_rect.w
            for k in range(-3, 4):
                fx.glow(scr, gx + k * 10, LOGO_Y + bob + k * 16, 34, (255, 230, 180), 0.3)
            scr.set_clip(None)
        self.draw_sparkles(t)

        self.text("-  CHOOSE YOUR GAME  -", self.font_small, (190, 180, 230), (cx, 416),
                  "center")
        self.draw_card_list("games", self.games, CARD_Y0, CARDS_SHOWN, t, a)
        self.draw_neon_grid(t)
        # the horizon line glowing
        fx.bar_glow(scr, pygame.Rect(0, HORIZON - 1, W, 3), NEON_CYAN, 14,
                    0.45 + 0.15 * math.sin(t * 2))
        self.draw_random_button(t)
        self.text("UP / DOWN : CHOOSE        B2 : PLAY", self.font_tiny, (200, 190, 240),
                  (cx, H - 22), "center")

    def draw_shooting_stars(self, t):
        """Now and then a shooting star flies over the sky (no memory needed:
        where it is follows from the time)."""
        for n in range(2):
            period = 5.0 + n * 2.3
            k = ((t + n * 1.7) % period) / 0.9          # flies for 0.9 s per period
            if k >= 1:
                continue
            i = int((t + n * 1.7) / period)              # a new path every time
            rng = random.Random(i * 7 + n)
            x0, y0 = rng.uniform(60, W - 60), rng.uniform(30, 300)
            dx = rng.choice((-1, 1)) * 330
            dy = 150
            x, y = x0 + dx * k, y0 + dy * k
            fade = math.sin(k * math.pi)
            for j in range(1, 9):                        # the tail
                f = j / 9.0
                fx.glow(self.screen, x - dx * 0.05 * j, y - dy * 0.05 * j, 6 * (1 - f) + 2,
                        (170, 200, 255), fade * (1 - f))
            fx.glow(self.screen, x, y, 12, (230, 240, 255), fade)

    def draw_random_button(self, t):
        """RANDOM GAME button on the floor below the cards."""
        scr = self.screen
        roll = getattr(self, "roll", None)
        sel = self.menus["games"].sel == len(self.games) or roll is not None
        rect = pygame.Rect(0, 0, 300, 50)
        rect.center = (W // 2, 878)
        if sel:
            glow_col = _mix(NEON_CYAN, NEON_PINK, 0.5 + 0.5 * math.sin(t * 3))
            fx.bar_glow(scr, rect, glow_col, 16, 0.6, hollow=True)
        panel = self.__dict__.get("_random_panel")
        if panel is None:
            panel = self.__dict__["_random_panel"] = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.rect(panel, PANEL_FILL + (235,), panel.get_rect(), border_radius=16)
        scr.blit(panel, rect)
        pygame.draw.rect(scr, glow_col if sel else PANEL_EDGE, rect, 3 if sel else 2, border_radius=16)
        # a die (it tumbles while the roulette spins)
        spin = (t * 9) if roll else (math.sin(t * 2) * 0.25 if sel else 0.0)
        face = (int(t * 12) % 6) + 1 if roll else 5
        self.draw_die(rect.x + 34, rect.centery, 15, spin, face)
        label = "ROLLING..." if roll else "RANDOM GAME"
        self.text(label, self.font_med, GOLD if sel else (195, 190, 225), (rect.centerx + 16, rect.centery),
                  "center")
        if sel and not roll:
            ax = rect.x - 22 + int(4 * math.sin(t * 6))
            pygame.draw.polygon(scr, GOLD, [(ax, rect.centery - 11), (ax + 14, rect.centery),
                                            (ax, rect.centery + 11)])

    def draw_die(self, cx, cy, half, angle, face):
        scr = self.screen
        c, s_ = math.cos(angle), math.sin(angle)

        def rot(dx, dy):
            return (cx + dx * c - dy * s_, cy + dx * s_ + dy * c)
        corners = [rot(-half, -half), rot(half, -half), rot(half, half), rot(-half, half)]
        pygame.draw.polygon(scr, (240, 240, 250), corners)
        pygame.draw.polygon(scr, NEON_PINK, corners, 2)
        k = half * 0.5
        pips = {1: [(0, 0)], 2: [(-k, -k), (k, k)], 3: [(-k, -k), (0, 0), (k, k)],
                4: [(-k, -k), (k, -k), (-k, k), (k, k)],
                5: [(-k, -k), (k, -k), (0, 0), (-k, k), (k, k)],
                6: [(-k, -k), (k, -k), (-k, 0), (k, 0), (-k, k), (k, k)]}[face]
        for dx, dy in pips:
            px, py = rot(dx, dy)
            pygame.draw.circle(scr, (30, 30, 50), (int(px), int(py)), max(2, half // 6))

    def draw_sparkles(self, t, ymax=400):
        """A few little twinkles that pop up around the logo."""
        for i in range(6):
            phase = (t * 0.7 + i * 0.37) % 1.0
            rng = random.Random(int(t * 0.7 + i * 0.37) * 31 + i)
            x = rng.uniform(60, W - 60)
            y = rng.uniform(95, ymax)
            s = int(9 * math.sin(phase * math.pi))
            if s <= 1:
                continue
            col = (255, 250, 220)
            pygame.draw.line(self.screen, col, (x - s, y), (x + s, y), 2)
            pygame.draw.line(self.screen, col, (x, y - s), (x, y + s), 2)

    def draw_card_list(self, which, items, y0, shown, t, a):
        """The game cards of menu `which` (start screen or folder), scrolling
        so the chosen one is always in view, with arrows when there's more."""
        top = self.card_scroll(which, items, shown)
        for i in range(top, min(len(items), top + shown)):
            name, state = items[i]
            self.draw_game_card(i, name, state, t, a, which, y0 + (i - top) * CARD_STEP)
        bounce = int(3 * math.sin(t * 4))
        ax = W - 18
        if top > 0:
            y = y0 - CARD_H // 2 + 10 - bounce
            pygame.draw.polygon(self.screen, GOLD, [(ax - 9, y + 10), (ax + 9, y + 10), (ax, y)])
        if top + shown < len(items):
            y = y0 + (shown - 1) * CARD_STEP + CARD_H // 2 - 10 + bounce
            pygame.draw.polygon(self.screen, GOLD, [(ax - 9, y - 10), (ax + 9, y - 10), (ax, y)])

    def card_scroll(self, which, items, shown):
        """Index of the top card shown: keeps the chosen card in view."""
        tops = self.__dict__.setdefault("_card_tops", {})
        top = tops.get(which, 0)
        sel = self.menus[which].sel
        if sel < len(items):
            top = min(top, sel)
            top = max(top, sel - shown + 1)
        top = max(0, min(top, len(items) - shown))
        tops[which] = top
        return top

    def _card_art(self):
        """The game card's glass panel (made once): lighter at the top with a
        thin shine line; the chosen one is a bit brighter and more violet."""
        art = self.__dict__.get("_card_art_cache")
        if art:
            return art
        art = {}
        for name, top, bottom in (("off", (22, 24, 56), (6, 10, 28)),
                                  ("on", (52, 42, 120), (14, 18, 54))):
            band = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
            for yy in range(CARD_H):
                pygame.draw.line(band, _mix(top, bottom, yy / float(CARD_H)) + (232,),
                                 (0, yy), (CARD_W, yy))
            mask = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=18)
            band.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            pygame.draw.line(band, _mix(top, WHITE, 0.3) + (160,), (20, 4), (CARD_W - 20, 4), 2)
            art[name] = band
        self.__dict__["_card_art_cache"] = art
        return art

    def draw_folder(self):
        """MORE GAMES: a folder with the arcade's own games."""
        a = self._title_assets()
        t = time.monotonic()
        cx = W // 2
        img = self.neon_title("MORE GAMES", size=64)
        self.screen.blit(img, img.get_rect(center=(cx, 82)))
        self.text("THE ARCADE'S OWN GAMES", self.font_small, (190, 180, 230), (cx, 140), "center")
        self.draw_card_list("folder", self.folder_games, FOLDER_Y0, FOLDER_SHOWN, t, a)
        m = self._menu_assets()
        self.draw_menu_button("BACK", self.menus["folder"].sel == len(self.folder_games),
                              836, t, m)
        self.text("UP / DOWN : CHOOSE     B2 : PLAY     B1 : BACK", self.font_tiny,
                  (200, 190, 240), (cx, H - 22), "center")

    def fit_text(self, font, text, width):
        """text, cut short with '..' if it is wider than width pixels."""
        if font.size(text)[0] <= width:
            return text
        while text and font.size(text + "..")[0] > width:
            text = text[:-1]
        return text.rstrip() + ".."

    def card_info(self, state):
        """(tag line, scoreboard or None, maker) of a start screen card."""
        if state.startswith("sg:"):
            for g in getattr(self, "sg_games", []):
                if "sg:" + g["key"] == state:
                    return g["about"], self.board(g["key"]), g["author"]
            return "", None, ""
        tag, board, maker = CARD_INFO.get(state, ("", None, ""))
        return tag, self.boards.get(board), maker

    def draw_card_icon(self, state, box, t):
        if state == "main":
            self.draw_tetris_icon(box, t)
        elif state == "pu_main":
            self.draw_pulsar_icon(box, t)
        elif state == "st_main":
            self.draw_toss_icon(box, t)
        elif state == "sg:sg-blipdash":
            menu_art.blip_icon(self.screen, box, t)
        elif state == "sg:sg-coreguard":
            menu_art.core_icon(self.screen, box, t)
        elif state.startswith("sg:"):
            self.draw_more_icon(box, t)
        elif state == "folder":
            self.draw_folder_icon(box, t)
        else:
            self.draw_shooter_icon(box, t)

    def draw_game_card(self, i, name, state, t, a, which="games", y=CARD_Y0):
        """One big card: icon, game name, who made it, tag line, top score."""
        scr = self.screen
        sel = self.menus[which].sel == i
        rect = pygame.Rect(0, 0, CARD_W, CARD_H)
        rect.center = (W // 2, y)
        cards = self._card_art()
        if sel:                                   # light around it + pulsing neon frame
            glow_col = _mix(NEON_CYAN, NEON_PINK, 0.5 + 0.5 * math.sin(t * 3))
            fx.bar_glow(scr, rect, glow_col, 18, 0.45 + 0.15 * math.sin(t * 4), hollow=True)
            scr.blit(cards["on"], rect)
            sweep = (t * 0.6 + i * 0.3) % 2.6     # a shine running over the card
            if sweep < 1.0:
                scr.set_clip(rect.inflate(-8, -8))
                gx = rect.x - 40 + sweep * (rect.w + 80)
                for k in range(-2, 3):
                    fx.glow(scr, gx + k * 10, rect.centery + k * 18, 30, (255, 255, 255), 0.16)
                scr.set_clip(None)
            pygame.draw.rect(scr, glow_col, rect, 4, border_radius=18)
        else:
            scr.blit(cards["off"], rect)
            pygame.draw.rect(scr, PANEL_EDGE, rect, 2, border_radius=18)

        # the icons are made for 100 x 100: draw them there, then shrink
        size = CARD_H - 24
        icon = pygame.Rect(rect.x + 12, rect.y + 12, size, size)
        tmp = a.get("icon_tmp")
        if tmp is None:
            tmp = a["icon_tmp"] = pygame.Surface((100, 100)).convert()
        tmp.fill((6, 6, 20))
        real = self.screen
        self.screen = tmp
        try:
            self.draw_card_icon(state, pygame.Rect(0, 0, 100, 100), t if sel else 0.0)
        finally:
            self.screen = real
        scr.blit(pygame.transform.smoothscale(tmp, (size, size)), icon)
        pygame.draw.rect(scr, (50, 70, 120), icon, 2, border_radius=12)

        tag, scores, maker = self.card_info(state)
        tx = icon.right + 16
        room = rect.right - 14 - tx
        # line 1: the game's name
        font = a["f_card_s"]
        img = font.render(self.fit_text(font, name, room), True,
                          WHITE if sel else (185, 180, 215))
        scr.blit(img, (tx, rect.y + 8))
        # line 2: who made it
        if maker:
            self.text(self.fit_text(self.font_small, "BY " + maker, room), self.font_small,
                      NEON_PINK if sel else (175, 140, 90), (tx, rect.y + 38))
        # line 3: what it is, and the top score on the right
        best = scores.best() if scores else 0
        score = "TOP %d" % best if best else "NEW!"
        if state == "folder":                     # the folder: how many games
            n = len(getattr(self, "folder_games", []))
            score = "%d GAMES" % n
        self.text(score, self.font_tiny, GOLD if sel else (150, 130, 80),
                  (rect.right - 14, rect.y + 66), "topright")
        room_tag = room - self.font_tiny.size(score)[0] - 12
        self.text(self.fit_text(self.font_tiny, tag, room_tag), self.font_tiny,
                  NEON_CYAN if sel else (120, 140, 170), (tx, rect.y + 66))

        if sel:                                   # bouncing arrow
            ax = rect.x - 22 + int(4 * math.sin(t * 6))
            ay = rect.centery
            pygame.draw.polygon(scr, GOLD, [(ax, ay - 11), (ax + 14, ay), (ax, ay + 11)])

    def draw_folder_icon(self, box, t):
        """Card icon of the MORE GAMES folder: a folder with games peeking out."""
        scr = self.screen
        x, y = box.x + 10, box.y + 22
        pygame.draw.rect(scr, (200, 140, 40), (x, y, 34, 14), border_radius=4)      # the tab
        # a Tetris block and a little ship sticking out of the folder
        lift = int(5 * math.sin(t * 3)) if t else 0
        for c, r in ((0, 0), (1, 0), (1, 1), (2, 1)):
            scr.blit(self.sprite(COLORS["Z"], 14), (x + 16 + c * 14, y - 4 + r * 14 - lift))
        self.draw_player_ship(x + 64, y + 14 + lift)
        pygame.draw.rect(scr, (255, 185, 60), (x, y + 18, 80, 52), border_radius=6)  # the front
        pygame.draw.rect(scr, (255, 225, 140), (x, y + 18, 80, 52), 2, border_radius=6)
        pygame.draw.line(scr, (200, 140, 40), (x + 8, y + 32), (x + 72, y + 32), 2)

    def draw_tetris_icon(self, box, t):
        cell = 18
        x0, y0 = box.x + 5, box.y + 1
        # a little stack at the bottom
        stack = [".....", "J...L", "JZZ.L", "JJZZL", "OOTIT"]
        for r, row in enumerate(stack):
            for c, ch in enumerate(row):
                if ch != ".":
                    self.screen.blit(self.sprite(COLORS[ch], cell),
                                     (x0 + c * cell, y0 + (r + 0.5) * cell))
        # a T piece falling into the gap, again and again
        fall = (t * 1.2) % 1.0 if t else 0.35
        py = y0 - 2 * cell + int(fall * 3.2 * cell)
        spr = self.sprite(COLORS["T"], cell)
        for c, r in ((2, 0), (3, 0), (4, 0), (3, 1)):
            self.screen.blit(spr, (x0 + c * cell - cell, py + r * cell))

    def draw_shooter_icon(self, box, t):
        cx = box.centerx
        # enemy sliding left and right
        ex = cx + int(26 * math.sin(t * 2.2))
        ey = box.y + 22
        self.draw_enemy(0, ex, ey, False)
        # laser bolts flying up
        for k in range(3):
            by = box.bottom - 34 - ((t * 160 + k * 33) % 70)
            self.draw_laser_bolt(cx, by, (255, 80, 60), 12, 3)
        self.draw_player_ship(cx, box.bottom - 26)

    def draw_neon_grid(self, t, horizon=HORIZON):
        """Retro perspective grid scrolling towards you."""
        scr = self.screen
        pygame.draw.rect(scr, (3, 7, 20), (0, horizon, W, H - horizon))
        cx = W // 2
        depth = H - horizon
        for i in range(-9, 10):                   # lines running into the distance
            xb = cx + i * 90
            pygame.draw.line(scr, (30, 70, 140), (cx + i * 10, horizon), (xb, H), 2)
        phase = (t * 0.55) % 1.0
        for j in range(9):                        # lines coming closer
            d = (j + phase) / 9.0
            y = horizon + int(depth * d * d)
            col = _mix((12, 30, 70), NEON_CYAN, d)
            pygame.draw.line(scr, col, (0, y), (W, y), 1 if d < 0.35 else 2)
        pygame.draw.line(scr, NEON_CYAN, (0, horizon), (W, horizon), 3)
        pygame.draw.line(scr, (200, 235, 255), (0, horizon - 2), (W, horizon - 2), 1)

    # ------------------------------------------------------------------
    # The games' main menus, in the same style
    # ------------------------------------------------------------------
    def _menu_assets(self):
        m = self.__dict__.get("_menu_art")
        if m:
            return m
        a = self._title_assets()
        m = {}
        # same sky, with the soft glow behind the game logo instead of the D
        bg = pygame.Surface((W, H)).convert()
        for y in range(H):
            pygame.draw.line(bg, _mix(SKY_TOP, SKY_BOTTOM, y / float(H)), (0, y), (W, y))
        bg.blit(a["glow"], a["glow"].get_rect(center=(W // 2, 175)))
        _draw_planet(bg, 505, 252, 34, (200, 120, 90), (40, 15, 20), ring=(220, 170, 130))
        m["bg"] = bg
        m["brand"] = self._neon(self._spaced(self.font_tiny, "ICT-ACADEMIE ARCADE",
                                             (220, 240, 255), 6), NEON_CYAN, 12, 2)
        # TETRIS: every letter in the colour of a block, glowing in its own colour
        f = pygame.font.Font(None, 150)
        letters = [(ch, COLORS[k]) for ch, k in zip("TETRIS", "TOSZIL")]
        letters[1] = ("E", (235, 200, 95))       # soft gold instead of bright yellow
        # each letter: light at the top -> its block colour -> deeper at the bottom
        imgs = [self._gradient_text(f, ch, _mix(col, (255, 255, 255), 0.55),
                                    tuple(min(255, int(c * 1.1)) for c in col), 0)
                for ch, col in letters]
        shadows = [f.render(ch, True, (40, 0, 50)) for ch, _ in letters]
        gap = 6
        w = sum(i.get_width() for i in imgs) + gap * (len(imgs) - 1)
        core = pygame.Surface((w, imgs[0].get_height() + 8), pygame.SRCALPHA)
        x = 0
        for img, sh in zip(imgs, shadows):
            core.blit(sh, (x, 8))
            core.blit(img, (x, 0))
            x += img.get_width() + gap
        m["logo_main"] = [self._neon(core, None, 30, 3)]
        # SPACE / SHOOTER: two gradient words, cyan and pink neon
        f = pygame.font.Font(None, 118)
        words = []
        for word, top, bottom, glow in (("SPACE", (225, 245, 255), (60, 140, 255), NEON_CYAN),
                                        ("SHOOTER", (255, 250, 215), (225, 130, 20), NEON_PINK)):
            grad = self._gradient_text(f, word, top, bottom, 5)
            shadow = self._spaced(f, word, (40, 0, 50), 5)
            both = pygame.Surface((grad.get_width(), grad.get_height() + 6), pygame.SRCALPHA)
            both.blit(shadow, (0, 6))
            both.blit(grad, (0, 0))
            words.append(self._neon(both, glow, 26, 3))
        m["logo_sh_main"] = words
        # PULSAR: one word, blue-white with a violet glow
        f_big = pygame.font.Font(None, 150)
        grad = self._gradient_text(f_big, "PULSAR", (240, 245, 255), (90, 140, 255), 6)
        shadow = self._spaced(f_big, "PULSAR", (20, 10, 50), 6)
        both = pygame.Surface((grad.get_width(), grad.get_height() + 8), pygame.SRCALPHA)
        both.blit(shadow, (0, 8))
        both.blit(grad, (0, 0))
        m["logo_pu_main"] = [self._neon(both, (170, 110, 255), 30, 3)]
        # STAR / TOSS: gold and green
        words = []
        for word, top, bottom, glow in (("STAR", (255, 252, 220), (255, 190, 50), NEON_PINK),
                                        ("TOSS", (230, 255, 240), (80, 220, 170), (90, 230, 180))):
            grad = self._gradient_text(f, word, top, bottom, 5)
            shadow = self._spaced(f, word, (40, 0, 50), 5)
            both = pygame.Surface((grad.get_width(), grad.get_height() + 6), pygame.SRCALPHA)
            both.blit(shadow, (0, 6))
            both.blit(grad, (0, 0))
            words.append(self._neon(both, glow, 26, 3))
        m["logo_st_main"] = words
        panel = pygame.Surface((MENU_W, MENU_H), pygame.SRCALPHA)
        pygame.draw.rect(panel, PANEL_FILL + (238,), panel.get_rect(), border_radius=16)
        m["panel"] = panel
        for which in ("main", "sh_main", "pu_main", "st_main"):
            shot = self._menu_preview(which)
            if shot is not None:
                m["preview_" + which] = shot
        self.__dict__["_menu_art"] = m
        return m

    def _menu_preview(self, which):
        """The game's preview picture: a bit bigger and blurry (so it is not exactly
        the game), darker, and darkest behind the title and the help text."""
        try:
            shot = pygame.image.load(os.path.join(PREVIEW_DIR, which + ".png")).convert()
        except (pygame.error, FileNotFoundError):
            return None
        # leave out the game's score bar at the top, and make it bigger than the
        # screen so it can drift slowly (draw_game_menu)
        top = 125
        shot = shot.subsurface(pygame.Rect(0, top, W, H - top)).copy()
        PW, PH = W + 2 * PREVIEW_DRIFT, H + 2 * PREVIEW_DRIFT
        scale = max(PW / float(W), PH / float(H - top))
        big = pygame.transform.smoothscale(shot, (int(W * scale) + 1, int((H - top) * scale) + 1))
        shot = big.subsurface(pygame.Rect((big.get_width() - PW) // 2,
                                          (big.get_height() - PH) // 2, PW, PH)).copy()
        shot = _blur(shot, 2)
        H_ = PH
        for y in range(0, H_, 4):
            light = 0.34                                    # the whole picture darker
            if y < 300:
                light *= 0.45 + 0.55 * y / 300.0            # darkest behind the logo
            elif y > H_ - 190:
                light *= 0.45 + 0.55 * (H_ - y) / 190.0    # and behind the help text
            c = int(255 * light)
            shot.fill((c, c, min(255, int(c * 1.15))), (0, y, PW, 4),
                      special_flags=pygame.BLEND_RGB_MULT)
        return shot

    def draw_game_menu(self, which, menu, top):
        """Main menu of one game ("main" = Tetris, "sh_main" = Space Shooter,
        "pu_main" = Pulsar, "st_main" = Star Toss)."""
        a = self._title_assets()
        m = self._menu_assets()
        scr = self.screen
        t = time.monotonic()
        cx = W // 2
        preview = m.get("preview_" + which)
        if preview is not None:                       # the game itself, dark and blurry,
            d = PREVIEW_DRIFT                          # drifting slowly
            scr.blit(preview, (int(-d + d * math.sin(t * 0.13)),
                               int(-d + d * math.cos(t * 0.11))))
        else:
            scr.blit(m["bg"], (0, 0))
            for sx, sy, sp, br, size in a["stars"]:
                y = (sy + t * sp) % H
                if y > HORIZON:
                    continue
                b = int(br * (0.65 + 0.35 * math.sin(t * 2.5 + sx)))
                pygame.draw.rect(scr, (b, b, min(255, b + 20)), (int(sx), int(y), size, size))
        if preview is not None:
            pass
        elif which == "main":
            self.draw_falling_pieces(t)
        elif which == "pu_main":
            self.draw_pulsar_scene(t)
        elif which == "st_main":
            self.draw_toss_scene(t)
        else:
            self.draw_space_fight(t)

        # little lights rising slowly in the game's colour
        accent = MENU_ACCENT.get(which, NEON_CYAN)
        for i in range(16):
            sp = 22 + (i * 37) % 30
            y = H + 20 - (t * sp + i * 173) % (H + 40)
            x = (i * 97 + 30 * math.sin(t * 0.7 + i)) % W
            fx.glow(scr, x, y, 7 + i % 3 * 3, accent, 0.35 + 0.3 * math.sin(t * 2 + i))
        bob = int(4 * math.sin(t * 1.6))
        fx.glow(scr, cx, 170 + bob, 150, accent, 0.25 + 0.08 * math.sin(t * 1.6))
        scr.blit(m["brand"], m["brand"].get_rect(center=(cx, 42)))
        logo = m["logo_" + which]
        if len(logo) == 1:
            scr.blit(logo[0], logo[0].get_rect(center=(cx, 160 + bob)))
        else:
            scr.blit(logo[0], logo[0].get_rect(center=(cx, 125 + bob)))
            scr.blit(logo[1], logo[1].get_rect(center=(cx, 222 + bob)))
        if preview is None:
            self.draw_sparkles(t, 280)

        panel = self.draw_button_panel(top, len(menu.items), MENU_STEP, accent)
        for i, item in enumerate(menu.items):
            self.draw_menu_button(self.menu_label(i, item), menu.sel == i,
                                  top + i * MENU_STEP, t, m)
        self.draw_best_panel(which, panel.bottom + 14, H - 84)
        if preview is None:
            self.draw_neon_grid(t)
        desc = self.mode_desc(which) if hasattr(self, "mode_desc") else ""
        if desc:
            font = self.font_small
            if font.size("MODE: " + desc)[0] > W - 30:      # long text: smaller letters
                font = self.font_tiny
            self.text("MODE: " + desc, font, GOLD, (cx, H - 62), "center")
        self.text("UP / DOWN : CHOOSE     B2 : OK     B1 : BACK", self.font_tiny,
                  (200, 190, 240), (cx, H - 24), "center")

    def draw_menu_button(self, label, sel, y, t, m):
        """One neon button (the same look as in the games' own menus): glass
        with corner brackets, light slots and a small icon for what it does."""
        scr = self.screen
        rect = pygame.Rect(0, 0, MENU_W, MENU_H)
        rect.center = (W // 2, y)
        art = self._button_art()
        name = menu_art.icon_name(label)
        if sel:
            pulse = 0.6 + 0.4 * math.sin(t * 5)
            fx.bar_glow(scr, rect, NEON_CYAN, 16, 0.35 + 0.25 * pulse, hollow=True)   # light around it
            scr.blit(menu_art.button(MENU_W, MENU_H, True, NEON_CYAN), rect)
            # a shine that sweeps over the button now and then
            sweep = (t * 0.8) % 2.2
            if sweep < 1.0:
                scr.set_clip(rect.inflate(-6, -6))
                sx = rect.x - 40 + sweep * (rect.w + 80)
                for k in range(-2, 3):
                    fx.glow(scr, sx + k * 9, y + k * 12, 26, (255, 255, 255), 0.22)
                scr.set_clip(None)
            for x in (rect.x + 17, rect.right - 17):         # the light slots glow
                fx.glow(scr, x, y, 14, NEON_CYAN, 0.35 + 0.4 * pulse)
            bob = int(4 * math.sin(t * 6))
            for side in (-1, 1):                             # arrows on both sides
                ax = rect.centerx + side * (rect.w // 2 + 22 + bob)
                pts = [(ax - side * 7, y - 11), (ax + side * 7, y), (ax - side * 7, y + 11)]
                fx.glow(scr, ax, y, 16, GOLD, 0.5)
                pygame.draw.polygon(scr, GOLD, pts)
            img = art["font"].render(label, True, (255, 255, 255))
            fx.glow(scr, W // 2, y, 34, NEON_CYAN, 0.3)
            ic = menu_art.icon(name, GOLD)
        else:
            scr.blit(menu_art.button(MENU_W, MENU_H, False, NEON_CYAN), rect)
            img = art["font"].render(label, True, (175, 170, 210))
            ic = menu_art.icon(name, (120, 110, 175))
        scr.blit(ic, ic.get_rect(center=(rect.x + 46, y)))
        scr.blit(img, img.get_rect(center=(W // 2 + 8, y + 1)))

    def draw_button_panel(self, top, count, step=MENU_STEP, accent=NEON_CYAN):
        """The framed glass panel behind a column of buttons."""
        h = (count - 1) * step + MENU_H + 44
        rect = pygame.Rect(0, 0, MENU_W + 104, h)
        rect.midtop = (W // 2, top - MENU_H // 2 - 22)
        self.screen.blit(menu_art.panel(rect.w, rect.h, accent), rect)
        return rect

    def draw_best_panel(self, which, y0, y1):
        """The game's best 3 scores (in the chosen mode) under its menu."""
        game = MENU_GAME_OF.get(which)
        if not game or y1 - y0 < 100:
            return
        try:
            mode = self.mode_of(game)
        except KeyError:                       # a game without modes (Star Toss)
            mode = "CLASSIC"
        board = self.board(self.board_key(game, mode))
        accent = MENU_ACCENT.get(which, NEON_CYAN)
        rows = max(1, min(3, (y1 - y0 - 48) // 30))
        rect = pygame.Rect(0, 0, MENU_W + 104, 48 + rows * 30)
        rect.midtop = (W // 2, y0)
        self.screen.blit(menu_art.panel(rect.w, rect.h, accent, header=True), rect)
        trophy = menu_art.icon("trophy", GOLD, 20)
        self.screen.blit(trophy, (rect.x + 22, rect.y + 10))
        self.text("BEST SCORES", self.font_small, GOLD, (rect.x + 50, rect.y + 21), "midleft")
        self.text(mode, self.font_tiny, _mix(accent, WHITE, 0.4),
                  (rect.right - 22, rect.y + 21), "midright")
        entries = board.entries[:rows] if board else []
        if not entries:
            self.text("NO SCORES YET", self.font_small, (150, 145, 190),
                      (rect.centerx, rect.y + 44 + rows * 15), "center")
            return
        for i, e in enumerate(entries):
            y = rect.y + 58 + i * 30
            md = menu_art.medal(i, 22)
            self.screen.blit(md, md.get_rect(center=(rect.x + 34, y)))
            self.text(str(i + 1), self.font_tiny, (30, 24, 40), (rect.x + 34, y + 1), "center")
            self.text(e["name"], self.font_small, WHITE if i == 0 else (205, 200, 235),
                      (rect.x + 56, y), "midleft")
            self.text(str(e["score"]), self.font_small, GOLD if i == 0 else (230, 200, 120),
                      (rect.right - 24, y), "midright")

    def draw_score_ticker(self, t):
        """A strip at the top of the start screen with every game's top score
        scrolling by (only when there are scores)."""
        parts = []
        for title, key in TICKER_GAMES + [(g["title"], g["key"]) for g in getattr(self, "sg_games", [])]:
            b = self.boards.get(key)
            if b and b.entries:
                parts.append((title, b.entries[0]["name"], b.entries[0]["score"]))
        if not parts:
            return
        cache = self.__dict__.setdefault("_ticker", {})
        key = tuple(parts)
        strip = cache.get(key)
        if strip is None:
            cache.clear()
            f = self.font_tiny
            imgs = []
            for title, name, score in parts:
                for txt, col in ((title, NEON_CYAN), ("  " + name + "  ", WHITE), (str(score), GOLD),
                                 ("      *      ", (110, 100, 170))):
                    imgs.append(f.render(txt, True, col))
            w = sum(i.get_width() for i in imgs)
            strip = pygame.Surface((max(w, W), f.get_height()), pygame.SRCALPHA)
            x = 0
            for img in imgs:
                strip.blit(img, (x, 0))
                x += img.get_width()
            cache[key] = strip
        scr = self.screen
        bar = pygame.Rect(0, 6, W, 26)
        scr.blit(menu_art.panel(W + 8, 26, (90, 120, 200)), (-4, 6))
        scr.set_clip(pygame.Rect(48, bar.y, W - 62, bar.h))
        sw = strip.get_width()
        x = -int(t * 40) % sw
        for k in (-1, 0, 1):
            scr.blit(strip, (48 + x + k * sw, bar.centery - strip.get_height() // 2))
        scr.set_clip(None)
        # a gold badge with a trophy at the left end
        badge = pygame.Rect(8, bar.y + 2, 36, bar.h - 4)
        pygame.draw.rect(scr, (40, 28, 8), badge, border_radius=8)
        pygame.draw.rect(scr, GOLD, badge, 1, border_radius=8)
        trophy = menu_art.icon("trophy", GOLD, 18)
        fx.glow(scr, badge.centerx, bar.centery, 18, GOLD, 0.4)
        scr.blit(trophy, trophy.get_rect(center=badge.center))

    def draw_hud_corners(self, t, top=40, bottom=H - 40):
        """Thin sci-fi brackets in the corners of the screen, like a viewfinder."""
        col = _mix(NEON_CYAN, (20, 30, 60), 0.35 + 0.1 * math.sin(t * 2))
        for x, dx in ((6, 1), (W - 7, -1)):
            for y, dy in ((top, 1), (bottom, -1)):
                pygame.draw.lines(self.screen, col, False,
                                  [(x, y + dy * 34), (x, y), (x + dx * 34, y)], 2)
                pygame.draw.circle(self.screen, col, (x + dx * 6, y + dy * 6), 2)
        for k in range(6):                               # a little scale on both sides
            y = (top + bottom) // 2 - 50 + k * 20
            for x, dx in ((6, 1), (W - 7, -1)):
                pygame.draw.line(self.screen, _mix(col, (0, 0, 0), 0.4), (x, y), (x + dx * (8 if k % 2 else 4), y))

    def draw_satellite(self, t):
        """A small satellite circling the big planet (behind the cards)."""
        a = t * 0.35
        x = 470 + math.cos(a) * 170
        y = 640 + math.sin(a) * 52
        if math.sin(a) < -0.2 and abs(x - 470) < 120:     # behind the planet
            return
        scr = self.screen
        for side in (-1, 1):                              # solar panels
            pygame.draw.rect(scr, (50, 80, 160), (int(x + side * 9 - (8 if side < 0 else 0)), int(y - 3), 8, 6))
            pygame.draw.rect(scr, (130, 170, 240), (int(x + side * 9 - (8 if side < 0 else 0)), int(y - 3), 8, 6), 1)
        pygame.draw.circle(scr, (200, 205, 220), (int(x), int(y)), 4)
        if int(t * 2) % 2:
            fx.glow(scr, x, y - 5, 10, (255, 80, 80), 0.9)

    def _button_art(self):
        """The two button pictures (made once): a glass bar that is lighter at
        the top, with a thin shine line; the selected one glows blue-violet."""
        art = self.__dict__.get("_button_art_cache")
        if art:
            return art
        art = {"font": self.font_med}
        for name, top, bottom, edge in (("off", (30, 22, 66), (12, 8, 32), BUTTON_EDGE),
                                        ("on", (70, 50, 150), (24, 30, 90), None)):
            s = pygame.Surface((MENU_W, MENU_H), pygame.SRCALPHA)
            band = pygame.Surface((MENU_W, MENU_H), pygame.SRCALPHA)
            for yy in range(MENU_H):
                pygame.draw.line(band, _mix(top, bottom, yy / float(MENU_H)) + (235,),
                                 (0, yy), (MENU_W, yy))
            mask = pygame.Surface((MENU_W, MENU_H), pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=16)
            band.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            s.blit(band, (0, 0))
            pygame.draw.line(s, _mix(top, WHITE, 0.35) + (180,), (18, 4), (MENU_W - 18, 4), 2)
            if edge:
                pygame.draw.rect(s, edge, s.get_rect(), 2, border_radius=16)
            art[name] = s
        self.__dict__["_button_art_cache"] = art
        return art

    def draw_falling_pieces(self, t):
        """Tetris menu: dim blocks slowly falling behind everything."""
        cell = 18
        kinds = "ITSZOLJ"
        for i in range(9):
            kind = kinds[i % 7]
            spr = self.sprite(_mix(SKY_BOTTOM, COLORS[kind], 0.30), cell)
            speed = 28 + (i * 13) % 30
            x = 18 + (i * 61) % (W - 90)
            y = (i * 197 + t * speed) % (HORIZON + 120) - 100
            for c, r in ROTATIONS[kind][(int(t * 0.25) + i) % 4]:
                py = y + r * cell
                if py < HORIZON - cell:
                    self.screen.blit(spr, (x + c * cell, int(py)))

    def draw_space_fight(self, t):
        """Space Shooter menu: a ship near the bottom shooting at an alien."""
        ex = W // 2 + int(150 * math.sin(t * 0.9))
        ey = 728
        sx = W // 2 + int(150 * math.sin(t * 0.9 - 0.5))
        sy = 785
        for k in range(4):
            by = sy - 30 - ((t * 220 + k * 18) % 55)
            self.draw_laser_bolt(sx, by, (255, 80, 60), 14)
        self.draw_enemy(0, ex, ey, False)
        self.draw_player_ship(sx, sy)

    # ------------------------------------------------------------------
    # Shared pieces for all the other screens
    # ------------------------------------------------------------------
    def _screen_assets(self):
        s = self.__dict__.get("_screen_art")
        if s:
            return s
        s = {}
        sky = pygame.Surface((W, H)).convert()
        for y in range(H):
            pygame.draw.line(sky, _mix(SKY_TOP, SKY_BOTTOM, y / float(H)), (0, y), (W, y))
        s["sky"] = sky
        space = pygame.Surface((W, H)).convert()
        for y in range(H):
            pygame.draw.line(space, _mix((1, 2, 10), (10, 14, 36), y / float(H)), (0, y), (W, y))
        _draw_planet(space, 70, 300, 110, (60, 80, 130), (6, 9, 26), ring=(50, 65, 100))
        s["space"] = space
        s["titles"] = {}
        s["glass"] = {}
        s["fonts"] = {}
        self.__dict__["_screen_art"] = s
        return s

    def space_bg(self):
        """Background of the Space Shooter playfield (a dark gradient)."""
        return self._screen_assets()["space"]

    def draw_backdrop(self, grid=True):
        """Space sky + drifting stars (+ the neon grid) behind a screen."""
        a = self._title_assets()
        s = self._screen_assets()
        scr = self.screen
        t = time.monotonic()
        scr.blit(s["sky"], (0, 0))
        bottom = GRID_Y if grid else H
        for sx, sy, sp, br, size in a["stars"]:
            y = (sy + t * sp) % H
            if y > bottom:
                continue
            b = int(br * (0.65 + 0.35 * math.sin(t * 2.5 + sx)))
            pygame.draw.rect(scr, (b, b, min(255, b + 20)), (int(sx), int(y), size, size))
        if grid:
            self.draw_neon_grid(t, GRID_Y)

    def font_size(self, size):
        fonts = self._screen_assets()["fonts"]
        if size not in fonts:
            fonts[size] = pygame.font.Font(None, size)
        return fonts[size]

    def neon_title(self, text, glow=NEON_PINK, size=84, color=WHITE):
        """Big glowing title text (made once, then reused)."""
        cache = self._screen_assets()["titles"]
        key = (text, glow, size, color)
        img = cache.get(key)
        if img is None:
            core = self._spaced(self.font_size(size), text, color, 4)
            img = cache[key] = self._neon(core, glow, 24, 3)
        return img

    def draw_glass(self, rect, radius=14, border=PANEL_EDGE):
        """See-through dark panel with a thin border."""
        cache = self._screen_assets()["glass"]
        key = (rect.w, rect.h, radius)
        surf = cache.get(key)
        if surf is None:
            surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
            pygame.draw.rect(surf, PANEL_FILL + (215,), surf.get_rect(), border_radius=radius)
            cache[key] = surf
        self.screen.blit(surf, rect)
        if border:
            pygame.draw.rect(self.screen, border, rect, 2, border_radius=radius)

    def draw_neon_frame(self, rect, width=3, radius=6):
        """Pulsing cyan/pink frame with a soft glow (selected things, the board)."""
        t = time.monotonic()
        col = _mix(NEON_CYAN, NEON_PINK, 0.5 + 0.5 * math.sin(t * 2))
        for grow, shade in ((12, 0.22), (6, 0.45)):
            pygame.draw.rect(self.screen, _mix(SKY_BOTTOM, col, shade),
                             rect.inflate(grow, grow), 2, border_radius=radius + grow // 2)
        pygame.draw.rect(self.screen, col, rect, width, border_radius=radius)

    # ------------------------------------------------------------------
    # The black bars beside the game (wide fullscreen monitors)
    # ------------------------------------------------------------------
    def side_theme(self):
        """Which picture the bars beside the game show (see side_art.py)."""
        s = self.state
        game = getattr(self, "mp_game", "tetris")
        if s in ("mp_play", "mp_countdown", "host_watch"):
            return {"shooter": "shooter", "pulsar": "pulsar"}.get(game, "tetris")
        if s.startswith("sh_"):
            return "shooter"
        if s.startswith("pu_"):
            return "pulsar"
        if s.startswith("st_"):
            return "toss"
        if s in ("main", "play", "pause", "gameover"):
            return "tetris"
        return "arcade"

    def _draw_side_qr(self, disp, off):
        """A QR code to the GitHub page, in the left bar (start screen only).
        The picture is qr_github.png next to this file (1 pixel per QR square)."""
        qr = self.__dict__.get("_qr_img")
        if qr is None:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qr_github.png")
            try:
                qr = pygame.image.load(path).convert()
            except (pygame.error, OSError):
                qr = False                          # no picture: just skip it
            self.__dict__["_qr_img"] = qr
        if not qr or off < 120:                     # bar too narrow for a readable code
            return
        n = qr.get_width()
        scale = max(2, min(off - 60, 260) // n)     # whole pixels per square = sharp code
        size = n * scale
        cx, h = off // 2, disp.get_height()
        card = pygame.Rect(0, 0, size + 24, size + 84)
        card.midtop = (cx, int(h * 0.50))           # below the planet
        pygame.draw.rect(disp, NEON_CYAN, card.inflate(10, 10), 3, border_radius=18)
        pygame.draw.rect(disp, WHITE, card, border_radius=14)
        disp.blit(pygame.transform.scale(qr, (size, size)), (card.x + 12, card.y + 12))
        for i, (txt, font) in enumerate((("SCAN ME", self.font_small),
                                         ("github.com/vreijsander-lgtm", self.font_tiny))):
            img = font.render(txt, True, (20, 24, 50))
            if img.get_width() > card.w - 12:       # long link on a narrow card
                img = pygame.transform.smoothscale(
                    img, (card.w - 12, int(img.get_height() * (card.w - 12) / img.get_width())))
            disp.blit(img, img.get_rect(center=(cx, card.y + size + 34 + i * 26)))

    def draw_sides(self, disp, off):
        """Fill the bars left and right of the game with the world of the game
        on screen (side_art.py). It is drawn once per game; every frame only
        the glowing edges are redrawn."""
        show_qr = self.state == "games"           # QR code: only on the start screen
        theme = self.side_theme()
        key = (disp.get_size(), off, show_qr, theme)
        if self.__dict__.get("_sides_key") != key:
            self.__dict__["_sides_key"] = key
            cache = self.__dict__.setdefault("_sides_bg", {})
            bg = cache.get((disp.get_size(), theme))
            if bg is None:                         # each game's picture is made once
                import side_art
                bg = cache[(disp.get_size(), theme)] = side_art.build(disp.get_size(), theme)
            disp.blit(bg, (0, 0))
            if show_qr:
                self._draw_side_qr(disp, off)
        t = time.monotonic()
        col = _mix(NEON_CYAN, NEON_PINK, 0.5 + 0.5 * math.sin(t * 2))
        h = disp.get_height()
        for x, inward in ((off - 1, -1), (off + W, 1)):
            for k, shade in ((6, 0.2), (3, 0.45)):
                xx = x - inward * k
                pygame.draw.line(disp, _mix(SKY_BOTTOM, col, shade), (xx, 0), (xx, h), 2)
            pygame.draw.line(disp, col, (x, 0), (x, h), 2)
