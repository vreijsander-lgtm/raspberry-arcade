"""
Screens, menus and drawing for the Space Shooter.
This is a mixin: main.py's App inherits from it, so everything here can use
App's helpers (self.text, self.draw_menu, self.set_state, ...).

CO-OP (two Pis, one game, one shared score): the host runs shooter.ShooterCoop
and sends snapshots, like Pulsar multiplayer. Both ships are drawn here; each
has its own colour and the player's name under it.
"""
import math
import time

import pygame

import fx as lights
import sprite_kit as kit
from sprite_kit import Gradient
import shooter as sh
from common import W, H, WHITE, GREY, GOLD, RED, GREEN

SPACE_BG = (5, 5, 16)
SENT_COLOR = (255, 60, 200)            # outline of enemies sent by another player
# by enemy code: 0 drone, 1 fighter, 2 tank, 3 splitter, 4 mini, 5 diver, 6 rock, 7 curse
ENEMY_COLORS = {0: (230, 70, 70), 1: (240, 150, 40), 2: (160, 80, 210),
                3: (80, 200, 110), 4: (150, 240, 150), 5: (255, 110, 60),
                6: (130, 125, 120), 7: (150, 60, 200)}
ENEMY_SIZE = {code: (sh.ENEMIES[k]["w"], sh.ENEMIES[k]["h"])
              for k, code in sh.ENEMY_CODE.items()}
CURSE_COLOR = (150, 60, 200)
UPGRADE_COLORS = {
    "bullets": (255, 220, 70),
    "damage": (255, 100, 90),
    "rate": (255, 160, 50),
    "pierce": (120, 255, 200),
    "homing": (255, 130, 220),
    "size": (200, 150, 255),
    "speed": (90, 220, 255),
    "shield": (110, 170, 255),
    "life": (110, 255, 120),
    # rare ones
    "wingman": (120, 230, 255),
    "phase": (190, 140, 255),
    "boom": (255, 140, 40),
    "halo": (255, 230, 120),
    "phoenix": (255, 120, 40),
    "slow": (130, 180, 255),
}
SHIP_COLORS = ((90, 220, 255), (255, 170, 60))   # co-op: player 1 / player 2
SHIP_STRIPES = (None, (255, 190, 40))            # player 2's ship has gold stripes
UPGRADE_SHORT = {"bullets": "BUL", "damage": "DMG", "rate": "RATE", "pierce": "PRC",
                 "homing": "HOM", "size": "BIG", "speed": "SPD", "shield": "SHD",
                 "wingman": "WING", "phase": "PHASE", "boom": "BOOM",
                 "halo": "HALO", "phoenix": "PHOENIX", "slow": "SLOW"}


def _dim(c):
    return tuple(v // 3 for v in c)


def _light(c, amount=70):
    return tuple(min(255, v + amount) for v in c)


class ShooterUI:
    # ------------------------------------------------------------------
    # Single player flow
    # ------------------------------------------------------------------
    def start_shooter(self):
        mode = self.mode_of("shooter")              # (CO-OP needs 2 Pis: plays CLASSIC)
        self.game = sh.Shooter(mode=mode if mode in sh.MODES else "CLASSIC")
        self.set_state("sh_play")

    def handle_sh_main(self, presses):
        r = self.menus["sh_main"].handle(presses)
        if not r:
            return
        kind, idx = r
        if self.mode_menu_input("sh_main", kind, idx):
            return
        if idx > 1:
            idx -= 1                      # (item 1 is MODE)
        if kind == "back":
            self.set_state("folder", reset=False)
        elif kind == "ok":
            if idx == 0 and self.mode_of("shooter") == sh.COOP_MODE:
                self.mp_game = "shooter"                 # co-op is played on 2 Pis
                self.set_state("mp")
                self.say("CO-OP: PLAY WITHOUT HOST, THE OTHER PI JOINS", 3.5)
            elif idx == 0:
                self.start_shooter()
            elif idx == 1:
                self.mp_game = "shooter"
                self.set_state("mp")
            elif idx == 2:
                self.show_scores("sh_main", game=self.board_key("shooter", self.mode_of("shooter")))
            elif idx == 3:
                self.set_state("folder", reset=False)

    def handle_sh_play(self, presses):
        if "button1" in presses:                 # BUTTON1 = menu (like Tetris)
            self.set_state("sh_pause")

    def handle_sh_pause(self, presses):
        self.pause_menu(presses, "sh_pause", "sh_play",
                        self.start_shooter, self.board_key("shooter", self.game.mode), "sh_main")

    def handle_sh_over(self, presses):
        self.over_menu(presses, "sh_over", self.start_shooter,
                       self.board_key("shooter", self.game.mode), "sh_main")

    def update_sh_play(self, dt):
        g = self.game
        held = self.input.held
        g.update(dt, "left" in held, "right" in held, "button2" in held,
                 "up" in held, "down" in held)
        if g.game_over:
            self.finish_run("shooter", g, g.kills, g.wave, "sh_over")

    # ------------------------------------------------------------------
    # Multiplayer (player side)
    # ------------------------------------------------------------------
    def update_shooter_mp(self, dt):
        g = self.game
        c = self.client
        if c is None:
            return
        held = self.input.held
        active = not self.mp_menu_open and not g.game_over
        g.update(dt, active and "left" in held, active and "right" in held,
                 active and "button2" in held, active and "up" in held,
                 active and "down" in held)
        for kind, fx in g.kills_unsent:
            c.send_kill(kind, fx)
        g.kills_unsent = []
        now = time.monotonic()
        if g.game_over:
            if not self.mp_sent_dead:
                self.mp_sent_dead = True
                c.send_dead(g.snapshot(), g.score, g.kills, g.wave)
        elif now - self.last_state_send >= 0.033:       # ~30 updates per second
            self.last_state_send = now
            c.send_state(g.snapshot(), g.score, g.kills, g.wave)

    # ------------------------------------------------------------------
    # CO-OP (the host runs the game, see multiplayer.py)
    # ------------------------------------------------------------------
    def sh_begin_coop(self, msg, seed):
        names = msg.get("names")
        sides = msg.get("sides")
        if not (isinstance(names, list) and len(names) == 2):
            names = ["P1", "P2"]
        me = None
        if isinstance(sides, list) and self.client and self.client.cid in sides:
            me = sides.index(self.client.cid)
        self.__dict__["_fg_sent"] = (None, 0.0)
        return sh.ShooterCoop(seed, names, me)

    def sh_coop_over(self, info):
        """The team's run ended. Player 1's Pi saves the shared score (one
        entry for the team, in the CO-OP top 10); the shared scoreboard
        sends it to the other Pis."""
        g = self.game
        if isinstance(info, dict):
            try:
                g.score = max(g.score, int(info.get("score", 0)))
                g.kills = max(g.kills, int(info.get("kills", 0)))
            except (TypeError, ValueError):
                pass
        if g.me != 0:
            return
        key = self.board_key("shooter", sh.COOP_MODE)
        scores = self.board(key)
        if g.score > 0 and scores.qualifies(g.score):
            self.entry_ctx = {"scores": scores, "score": g.score, "lines": g.kills,
                              "level": g.wave, "ret": "mp_results", "game": key,
                              "prompt": "ENTER YOUR TEAM NAME"}
            self.set_state("entry")

    def draw_sh_host_watch(self):
        self.draw_shooter_world(self.host.fight)
        if self.host_menu_open:
            self.screen.blit(self.overlay, (0, 0))
            self.draw_menu(self.menus["host_pause"], "HOST MENU", top=330)

    def draw_coop_results(self, ranking, me):
        cx = W // 2
        img = self.neon_title("CO-OP OVER", (255, 170, 40), 64)
        self.screen.blit(img, img.get_rect(center=(cx, 80)))
        score = ranking[0].get("score", 0) if ranking else 0
        box = pygame.Rect(60, 140, W - 120, 160)
        self.draw_glass(box, 18)
        self.draw_neon_frame(box, 2, 18)
        self.text("TEAM SCORE", self.font_small, (140, 170, 230), (cx, 168), "center")
        self.text(str(score), self.font_huge, GOLD, (cx, 240), "center")
        for i, r in enumerate(ranking[:2]):
            mine = me is not None and r.get("cid") == me
            self.draw_player_card(i, "P%d  %s" % (i + 1, r.get("name", "?")), 340 + i * 60,
                                  mine)
        g = self.game
        if getattr(g, "coop", False):
            self.text("KILLS %d    WAVE %d" % (g.kills, g.wave), self.font_med, WHITE,
                      (cx, 500), "center")

    # ------------------------------------------------------------------
    # Drawing: menus
    # ------------------------------------------------------------------
    def draw_sh_main(self):
        self.draw_game_menu("sh_main", self.menus["sh_main"], top=345)

    def draw_sh_play(self):
        self.draw_shooter_world(self.game)

    def draw_sh_pause(self):
        self.draw_shooter_world(self.game)
        self.screen.blit(self.overlay, (0, 0))
        self.draw_menu(self.menus["sh_pause"], "PAUSED", top=290)

    def draw_sh_over(self):
        self.draw_shooter_world(self.game)
        self.screen.blit(self.overlay, (0, 0))
        self.draw_menu(self.menus["sh_over"], "GAME OVER",
                       lines=["SCORE  %d" % self.game.score,
                              "KILLS  %d" % self.game.kills], top=360)

    # ------------------------------------------------------------------
    # Drawing: the game world
    # ------------------------------------------------------------------
    def draw_shooter_world(self, g, extra=None):
        scr = self.screen
        self.draw_sh_space()
        for sx, sy, sp in g.stars:                # near (fast) stars are streaks
            c = int(70 + sp * 0.5)
            tint = (c, c, min(255, c + 30))
            if sp > 100:
                pygame.draw.line(scr, tint, (int(sx), int(sy - sp * 0.05)), (int(sx), int(sy)), 2)
                if sp > 150:
                    lights.glow(scr, sx, sy, 6, (120, 150, 255), 0.5)
            else:
                pygame.draw.rect(scr, tint, (int(sx), int(sy), 1, 1))

        for e in g.enemies:                      # curse auras under everything
            if e["k"] == "curse":
                self.draw_aura(e["x"], e["y"], sh.CURSE_R, CURSE_COLOR, 45)
                pygame.draw.circle(scr, (110, 50, 150), (int(e["x"]), int(e["y"])),
                                   sh.CURSE_R, 2)
        if g.ups.get("halo") and not g.game_over:
            for _i in self.shooter_ships(g):
                self.draw_aura(g.x, int(g.y), sh.HALO_R, (255, 200, 60), 34)
                pygame.draw.circle(scr, (255, 220, 110), (int(g.x), int(g.y)), sh.HALO_R, 1)

        for o in g.boxes:
            self.draw_upgrade_box(g, o)
        if g.boxes:
            self.draw_reroll_cube(g)
        if g.boss:
            self.draw_boss(g.boss)
        for e in g.enemies:
            code = sh.ENEMY_CODE[e["k"]]
            self.draw_enemy(code, e["x"], e["y"], not e["native"], e)
            if e["max"] > 1 and e["hp"] < e["max"] and e["k"] != "rock":
                w = ENEMY_SIZE[code][0]
                frac = max(0.0, e["hp"] / float(e["max"]))
                pygame.draw.rect(scr, (60, 0, 0), (e["x"] - w / 2, e["y"] - 36, w, 5))
                pygame.draw.rect(scr, GREEN, (e["x"] - w / 2, e["y"] - 36, w * frac, 5))
        for b in g.bullets:
            self.draw_player_bullet(b)
        for q in g.ebullets:
            self.draw_laser_bolt(q["x"], q["y"], (80, 255, 110), 16, 5)
        for c in g.coin_drops:
            self.draw_coin(c["x"], c["y"], sh.COIN_R, spin=c["t"])

        coop = getattr(g, "coop", False)
        for i in self.shooter_ships(g):
            if not g.game_over:
                if g.ups.get("wingman"):
                    self.draw_wingman(g.wing_x, int(g.y) + 14)
                if coop:                                 # name tag under each ship
                    tag = "YOU" if g.me == i else g.names[i]
                    self.text(tag, self.font_tiny, SHIP_COLORS[i],
                              (int(g.x), int(g.y) + 40), "midtop")
            if not g.game_over and not (g.invuln > 0 and int(g.invuln * 12) % 2 == 0):
                self.draw_player_ship(g.x, int(g.y), g, SHIP_STRIPES[i] if coop else None)
                if g.shield > 0:
                    pygame.draw.circle(scr, (110, 170, 255), (int(g.x), int(g.y)),
                                       34, 2 + g.shield)

        for x, y, age, max_age, color in g.effects:
            if age < 0:
                continue
            f = min(1.0, age / max_age)
            r = int(6 + 28 * f)
            big = max_age >= 0.3                    # (small ones: bullets hitting rocks)
            lights.flash(scr, x, y, f, color, 60 if big else 26)
            if big:
                lights.sparks(scr, x, y, f, color, 9, 58, seed=int(x * 7 + y * 3), size=3)
            pygame.draw.circle(scr, color, (int(x), int(y)), r, max(1, int(3 * (1 - f)) + 1))
        for _i in self.shooter_ships(g):
            if g.cursed and not g.game_over:
                self.text("CURSED - CAN'T SHOOT", self.font_small, (200, 120, 255),
                          (int(g.x), int(g.y) - 62), "center")

        self.draw_shooter_hud(g, extra)
        if coop and g.ready > 0 and not g.game_over:
            self.text("CO-OP!", self.font_big, GOLD, (W // 2, 330), "center")
            self.text("GET READY %d" % math.ceil(g.ready), self.font_med, WHITE,
                      (W // 2, 390), "center")

    def draw_sh_space(self):
        """Deep space with coloured nebula clouds that scroll slowly by.
        Made once (twice as high as the screen, the clouds wrap round), then
        every frame it is just copied: fast on the Pi."""
        bg = self.__dict__.get("_sh_space")
        if bg is None:
            import random
            rng = random.Random(7)
            hw, hh = W // 2, H                     # made at half size, then blown up = softer
            small = pygame.Surface((hw, hh))
            small.fill((2, 3, 12))
            cols = [(40, 20, 90), (15, 45, 100), (80, 20, 70), (20, 60, 80)]
            for _ in range(26):
                x, y = rng.uniform(0, hw), rng.uniform(0, hh)
                r = rng.choice((24, 36, 48, 60))
                col = rng.choice(cols)
                for oy in (-hh, 0, hh):            # wrap round, so the loop has no seam
                    lights.glow(small, x, y + oy, r, col, rng.uniform(0.5, 1.0))
            for _ in range(90):                    # far away, still stars
                c = rng.randint(50, 120)
                small.set_at((rng.randrange(hw), rng.randrange(hh)), (c, c, c + 20))
            bg = pygame.transform.smoothscale(small, (W, 2 * H)).convert()
            self.__dict__["_sh_space"] = bg
        y = int(time.monotonic() * 12) % (2 * H)
        self.screen.blit(bg, (0, y - 2 * H))
        if y > 0:
            self.screen.blit(bg, (0, y), (0, 0, W, H - y if y < H else 0))

    def shooter_ships(self, g):
        """Yields every ship's index; for co-op the ship is loaded into g
        first, so the drawing code can use g.x, g.y, g.invuln, ... as usual."""
        if getattr(g, "coop", False):
            for i in g.each_ship():
                yield i
            g._load(g.ships[g.me or 0])
        else:
            yield 0

    def draw_shooter_hud(self, g, extra):
        scr = self.screen
        if getattr(g, "coop", False):
            self.text("TEAM %d" % g.score, self.font_small, WHITE, (16, 12))
            self.text("CO-OP", self.font_tiny, GOLD, (W - 16, 44), "topright")
        else:
            self.text("SCORE %d" % g.score, self.font_small, WHITE, (16, 12))
        if g.boss:
            self.text("WAVE %d - BOSS" % g.boss_wave, self.font_small, RED,
                      (W // 2, 12), "midtop")
            # boss health bar
            frac = max(0.0, g.boss["hp"] / float(g.boss["max"]))
            bar = pygame.Rect(0, 0, 360, 12)
            bar.midtop = (W // 2, 96)
            pygame.draw.rect(scr, (60, 0, 0), bar, border_radius=4)
            pygame.draw.rect(scr, RED, (bar.x, bar.y, int(bar.w * frac), bar.h),
                             border_radius=4)
            pygame.draw.rect(scr, WHITE, bar, 1, border_radius=4)
        else:
            self.text("WAVE %d" % g.wave, self.font_small, GREY, (W // 2, 12), "midtop")
        if getattr(g, "coop", False):                    # team lives: one ship + count
            x = W - 28
            pygame.draw.polygon(scr, GOLD, [(x, 12), (x - 12, 34), (x, 28), (x + 12, 34)])
            self.text("%d x" % max(0, g.lives), self.font_small, GOLD, (x - 18, 24), "midright")
        else:
            for i in range(max(0, g.lives)):             # lives as small ships
                x = W - 28 - i * 32
                pygame.draw.polygon(scr, (90, 220, 255),
                                    [(x, 12), (x - 12, 34), (x, 28), (x + 12, 34)])
        # progress bar to the next upgrade choice
        frac = g.upgrade_progress
        pygame.draw.rect(scr, (40, 40, 60), (16, 44, 160, 8))
        pygame.draw.rect(scr, GOLD if frac >= 1 else (120, 255, 160),
                         (16, 44, 160 * frac, 8))
        # coins, right next to the bar
        self.draw_coin(196, 48, 8)
        self.text("%d" % g.coins, self.font_small, GOLD, (210, 48), "midleft")
        # upgrade levels taken this run
        x, y = 16, 60
        for k in sh.UPGRADE_KINDS:
            lvl = g.ups.get(k, 0)
            if k == "life" or not lvl:
                continue
            rare = sh.UPGRADES[k].get("rare")
            label = UPGRADE_SHORT[k] if rare else "%s%d" % (UPGRADE_SHORT[k], lvl)
            color = UPGRADE_COLORS[k]
            if k == "phoenix" and g.phoenix_used:
                color = (90, 90, 110)
            lw = self.font_tiny.size(label)[0]
            if x + lw > W - 16:                      # next line
                x, y = 16, y + 16
            if rare:
                pygame.draw.rect(scr, (60, 45, 10), (x - 3, y - 1, lw + 6, 15),
                                 border_radius=3)
            self.text(label, self.font_tiny, color, (x, y))
            x += lw + 10
        if g.choosing and g.picks_total > 1:
            self.text("BOSS REWARD  -  PICK %d OF %d"
                      % (g.picks_total - g.picks_left + 1, g.picks_total),
                      self.font_med, (255, 120, 120),
                      (W // 2, sh.BOX_Y - sh.BOX_H // 2 - 50), "midtop")
        if g.choosing:
            if g.pick_lock > 0:                      # can't shoot yet
                self.text("WAVE CLEAR!  GET READY %d" % math.ceil(g.pick_lock),
                          self.font_med, GREY,
                          (W // 2, sh.BOX_Y + sh.BOX_H // 2 + 40), "midtop")
        if g.banner:
            self.text(g.banner[0], self.font_big, (120, 255, 160),
                      (W // 2, 400), "center")
        if extra:
            self.text("%s %s" % extra, self.font_small, WHITE, (W - 16, 44), "topright")
        if g.incoming:
            self.text("INCOMING %d" % len(g.incoming), self.font_small, RED,
                      (W - 16, 70), "topright")

    def draw_aura(self, x, y, r, color, alpha):
        """See-through filled circle (cached, so it stays fast on the Pi)."""
        cache = self.__dict__.setdefault("_aura_cache", {})
        key = (r, color, alpha)
        surf = cache.get(key)
        if surf is None:
            surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, color + (alpha,), (r, r), r)
            cache[key] = surf
        self.screen.blit(surf, (int(x) - r, int(y) - r))

    def draw_player_ship(self, x, y, g=None, stripe=None):
        """The ship. Every upgrade adds something you can see:
        more bullets = more gun holes, damage = red stripes, fire rate = more
        engines, speed = wider wings and fins, pierce = green spike, homing =
        antennas, big bullets = a fat nose cannon, shield = blue panels, and
        each rare upgrade has its own part (halo, bomb pods...)."""
        scr = self.screen
        ups = g.ups if g else {}

        def u(k):
            return ups.get(k, 0)

        t = time.monotonic()
        x, y = int(x), int(y)
        span = 24 + 3 * u("speed")
        hull = (150, 90, 200) if (g and g.cursed) else (90, 220, 255)
        # engines (more with fire rate)
        engines = 1 + (u("rate") + 1) // 2
        flame = 12 + 2 * u("rate") + (8 if int(t * 20) % 2 else 0)
        lights.glow(scr, x, y + 20 + flame // 2, 16 + 3 * engines, (70, 130, 255), 0.75)
        for i in range(engines):
            ex = x + (i - (engines - 1) / 2.0) * 9
            pygame.draw.polygon(scr, (90, 160, 255),
                                [(ex - 5, y + 16), (ex + 5, y + 16), (ex, y + 16 + flame)])
            pygame.draw.polygon(scr, (230, 245, 255),
                                [(ex - 2, y + 16), (ex + 2, y + 16), (ex, y + 10 + flame // 2)])
        # phoenix: burning wings until it has been used
        if u("phoenix") and g and not g.phoenix_used:
            lick = 5 * math.sin(t * 12)
            for side in (-1, 1):
                pygame.draw.polygon(scr, (255, 120, 40),
                                    [(x + side * 8, y + 4), (x + side * (span + 16), y - 8 + lick),
                                     (x + side * (span - 2), y + 24)])
                pygame.draw.polygon(scr, (255, 220, 90),
                                    [(x + side * 8, y + 6), (x + side * (span + 6), y - 2 + lick),
                                     (x + side * (span - 4), y + 20)])
        # speed: swept-back fins
        for i in range(u("speed")):
            for side in (-1, 1):
                fx = x + side * (span - 6 - i * 5)
                pygame.draw.line(scr, (90, 220, 255), (fx, y + 18), (fx + side * 6, y + 30), 2)
        # phase: ghostly copy of the hull
        pts = [(x, y - 22), (x - span, y + 20), (x, y + 10), (x + span, y + 20)]
        if u("phase"):
            off = 3 * math.sin(t * 5)
            ghost = [(px + off, py - 3) for px, py in pts]
            pygame.draw.polygon(scr, (190, 140, 255), ghost, 2)
        self.draw_starfighter(x, y, span, cursed=bool(g and g.cursed), stripe=stripe)
        # damage: red chevrons on the body
        for i in range(min(4, u("damage"))):
            yy = y + 6 - i * 6
            pygame.draw.lines(scr, (255, 80, 80), False,
                              [(x - 5, yy + 4), (x, yy), (x + 5, yy + 4)], 2)
        # shield: blue panels on the wings
        for i in range(u("shield")):
            for side in (-1, 1):
                pygame.draw.rect(scr, (110, 170, 255),
                                 (x + side * (11 + i * 5) - 2, y + 12 - i, 4, 5))
        # homing: antennas on the wing tips
        for i in range(u("homing")):
            for side in (-1, 1):
                ax = x + side * (span - 3 - i * 5)
                pygame.draw.line(scr, (255, 130, 220), (ax, y + 18), (ax, y + 4 - i * 2), 2)
                pygame.draw.circle(scr, (255, 200, 240), (ax, y + 3 - i * 2), 2)
        # boom shots: bomb pods under the wings
        if u("boom"):
            for side in (-1, 1):
                pygame.draw.circle(scr, (255, 140, 40), (x + side * 15, y + 22), 5)
                pygame.draw.circle(scr, (90, 40, 10), (x + side * 15, y + 22), 5, 1)
        # slow time: a little clock
        if u("slow"):
            pygame.draw.circle(scr, (230, 240, 255), (x, y + 2), 6)
            pygame.draw.circle(scr, (90, 130, 230), (x, y + 2), 6, 1)
            ang = t * 2
            pygame.draw.line(scr, (40, 60, 120), (x, y + 2),
                             (x + 4 * math.cos(ang), y + 2 + 4 * math.sin(ang)), 1)
        # more bullets: a gun rack with one hole per bullet
        n = 1 + u("bullets")
        if n > 1:
            bw = 6 + 7 * n
            pygame.draw.rect(scr, (40, 50, 70), (x - bw // 2, y - 2, bw, 7), border_radius=3)
            for i in range(n):
                hx = x + int((i - (n - 1) / 2.0) * 7)
                pygame.draw.circle(scr, (255, 235, 90), (hx, y + 1), 2)
        # big bullets: fat nose cannon
        if u("size"):
            cw = 4 + 3 * u("size")
            pygame.draw.rect(scr, (200, 150, 255), (x - cw // 2, y - 30, cw, 12), border_radius=2)
        # pierce: green spike on the nose
        if u("pierce"):
            tip = y - 26 - 4 * u("pierce")
            pygame.draw.polygon(scr, (120, 255, 200), [(x - 3, y - 18), (x + 3, y - 18), (x, tip)])
        # holy halo above the ship
        if u("halo"):
            pygame.draw.ellipse(scr, (255, 230, 120), (x - 15, y - 42, 30, 9), 3)
        # cursed: a cross over the guns
        if g and g.cursed:
            pygame.draw.line(scr, (220, 60, 255), (x - 8, y - 18), (x + 8, y - 2), 3)
            pygame.draw.line(scr, (220, 60, 255), (x + 8, y - 18), (x - 8, y - 2), 3)

    def draw_starfighter(self, x, y, span=24, cursed=False, scale=1.0, stripe=None):
        """The player's starfighter (nose up): swept wings with a red stripe and
        cannons on the tips, a long nose and a blue canopy. A smooth sprite,
        painted once per look (see sprite_kit.py)."""
        s = scale
        stripe = (200, 60, 210) if cursed else (stripe or (225, 60, 50))
        sp = span * s
        w, h = int(2 * sp + 6), int(52 * s + 4)
        key = ("sh_fighter", span, cursed, round(s, 2), stripe)
        img = kit.sprite(key, w, h, lambda p: paint_starfighter(p, sp, s, cursed, stripe), pad=2)
        # the sprite's (0, 0) is (x - w/2, y - 30s - 2)
        self.screen.blit(img, (int(x - w / 2) - 2, int(y - 30 * s - 2) - 2))

    def draw_laser_bolt(self, x, y, color, length=16, width=4):
        """A glowing laser bolt (vertical): coloured glow, white-hot core."""
        lights.glow(self.screen, x, y, length * 0.8 + 4, color, 0.4)
        r = pygame.Rect(0, 0, width + 4, length + 4)
        r.center = (int(x), int(y))
        pygame.draw.rect(self.screen, _dim(color), r, border_radius=(width + 4) // 2)
        r = pygame.Rect(0, 0, width, length)
        r.center = (int(x), int(y))
        pygame.draw.rect(self.screen, color, r, border_radius=width // 2)
        core = pygame.Rect(0, 0, max(1, width // 2), max(2, length - 4))
        core.center = (int(x), int(y))
        pygame.draw.rect(self.screen, (255, 245, 240), core, border_radius=1)

    def draw_wingman(self, x, y):
        x, y = int(x), int(y)
        flame = 4 if int(time.monotonic() * 20) % 2 else 0
        pygame.draw.polygon(self.screen, (90, 160, 255),
                            [(x - 3, y + 10), (x + 3, y + 10), (x, y + 16 + flame)])
        self.draw_starfighter(x, y, 15, scale=0.55)

    # ------------------------------------------------------------------
    # Enemies: smooth shaded sprites (painted once, see sprite_kit.py);
    # only the glowing bits (engines, eyes) are drawn live.
    # ------------------------------------------------------------------
    def enemy_sprite(self, code):
        w, h = ENEMY_SIZE[code]
        return kit.sprite(("sh_enemy", code), w, h, ENEMY_PAINT[code], pad=3)

    def draw_enemy(self, code, x, y, sent, e=None):
        scr = self.screen
        t = time.monotonic()
        w, h = ENEMY_SIZE[code]
        x, y = int(x), int(y)
        color = ENEMY_COLORS[code]
        flick = 0.75 + 0.25 * math.sin(t * 23 + x)
        # engines glow at the back (the top: they fly down at you)
        for ex, ey, r in ENEMY_ENGINES.get(code, ()):
            lights.glow(scr, x + ex, y - h / 2 + ey, r * 2.6, (255, 120, 50), 0.8 * flick)
        if code == 5 and e and e.get("mode") == "dash":        # diver: a fiery trail
            sp = math.hypot(e["vx"], e["vy"]) or 1.0
            for i in range(1, 5):
                lights.glow(scr, x - e["vx"] / sp * 13 * i, y - e["vy"] / sp * 13 * i,
                            16 - 2 * i, (255, 130, 60), 0.9 - 0.18 * i)
        if code == 6:                                          # rock: turns slowly
            ph = e["phase"] if e else 0.0
            spin = (e["t"] if e else 0.0) * 0.8 + ph
            step = int(math.degrees(spin) / 10) % 36
            img = kit.sprite(("sh_rock", int(ph * 3) % 4, step), 64, 60,
                             lambda p, a=step * 10, v=int(ph * 3) % 4: paint_rock(p, a, v), pad=4)
        else:
            img = self.enemy_sprite(code)
        if code == 5 and e and e.get("mode") == "aim" and int(t * 14) % 2:
            img = kit.tinted(img, (255, 240, 230), ("sh_enemy_white", code))
        if sent:
            key = ("sh_sent", code) + ((step, int(ph * 3) % 4) if code == 6 else ())
            img = kit.outlined(img, SENT_COLOR, key, 2)
        kit.blit_center(scr, img, x, y)
        # the live eye / core
        pulse = 0.5 + 0.5 * math.sin(t * 7 + y * 0.05)
        if code in (0, 1, 2, 4):
            ey = y + {0: 3, 1: 4, 2: 2, 4: 1}[code]
            lights.glow(scr, x, ey, 10 + 4 * pulse + (6 if code == 2 else 0), (255, 50, 40), 0.9)
            pygame.draw.circle(scr, (255, 225, 215), (x, ey), 2)
        elif code == 3:
            lights.glow(scr, x, y, 18 + 6 * pulse, color, 0.6)
        elif code == 7:
            lights.glow(scr, x, y, 34 + 8 * pulse, CURSE_COLOR, 0.7)
            look = math.sin(t * 1.3) * 5
            pygame.draw.circle(scr, (140, 0, 50), (int(x + look), y), 7)
            pygame.draw.circle(scr, (10, 0, 12), (int(x + look), y), 3)
            pygame.draw.circle(scr, WHITE, (int(x + look) - 2, y - 2), 1)

    def draw_player_bullet(self, b):
        w, h = b["w"], b["h"]
        color = (255, 130, 220) if b["homing"] else (255, 80, 60)
        if b["pierce"]:
            color = (120, 255, 200)
        if b.get("boom"):
            color = (255, 150, 50)
        if b.get("phase"):
            color = (200, 160, 255)
        self.draw_laser_bolt(b["x"], b["y"], color, max(10, int(h) + 6), max(3, int(w)))

    def draw_boss(self, b):
        """Big mothership. Colour changes with every boss; flashes when hit."""
        scr = self.screen
        x, y = int(b["x"]), int(b["y"])
        accent = BOSS_ACCENTS[(b["n"] - 1) % len(BOSS_ACCENTS)]
        hw, hh = sh.BOSS_W // 2, sh.BOSS_H // 2
        img = kit.sprite(("sh_boss", accent), sh.BOSS_W + 40, sh.BOSS_H + 12,
                         lambda p: paint_boss(p, accent), pad=4)
        if b["flash"] > 0:
            img = kit.tinted(img, WHITE, ("sh_boss_flash", accent))
        t = time.monotonic()
        for side in (-1, 1):                                 # engines on top
            lights.glow(scr, x + side * 40, y - hh, 22 + 4 * math.sin(t * 20 + side), (255, 130, 60), 0.7)
        scr.blit(img, (x - hw - 20 - 4, y - hh - 4))
        pulse = 4 * math.sin(t * 6)
        lights.glow(scr, x, y, 46 + pulse * 2, accent, 0.9)
        pygame.draw.circle(scr, accent, (x, y), int(15 + pulse))
        pygame.draw.circle(scr, WHITE, (x, y), int(6 + pulse / 2))

    def draw_coin(self, x, y, r, spin=None):
        """A gold coin. With spin (seconds) it flips while it flies."""
        w = r if spin is None else max(2, int(r * abs(math.cos(spin * 9))))
        rect = pygame.Rect(0, 0, w * 2, r * 2)
        rect.center = (int(x), int(y))
        pygame.draw.ellipse(self.screen, GOLD, rect)
        pygame.draw.ellipse(self.screen, (255, 245, 170), rect.inflate(-w, -r), 0)
        pygame.draw.ellipse(self.screen, (170, 120, 20), rect, 2)

    def draw_reroll_cube(self, g):
        """The little reroll cube at the far left while choosing."""
        ready = g.can_reroll() and g.pick_lock <= 0
        size = sh.REROLL_SIZE
        bob = int(3 * math.sin(time.monotonic() * 4)) if ready else 0
        rect = pygame.Rect(0, 0, size, size)
        rect.center = (sh.REROLL_X, sh.REROLL_Y + bob)
        color = GOLD if ready else (80, 80, 100)
        pygame.draw.rect(self.screen, (18, 18, 38), rect, border_radius=8)
        pygame.draw.rect(self.screen, color, rect, 4 if ready else 2, border_radius=8)
        # circular arrow = "roll again"
        cx, cy, rr = rect.centerx, rect.centery - 4, 13
        arc = pygame.Rect(cx - rr, cy - rr, rr * 2, rr * 2)
        pygame.draw.arc(self.screen, color, arc, math.radians(40), math.radians(330), 3)
        tip = (cx + rr * math.cos(math.radians(40)), cy - rr * math.sin(math.radians(40)))
        pygame.draw.polygon(self.screen, color, [(tip[0] - 7, tip[1] - 4),
                                                 (tip[0] + 6, tip[1] - 6),
                                                 (tip[0] + 2, tip[1] + 7)])
        self.text("%d" % sh.REROLL_COST, self.font_tiny, color,
                  (rect.centerx + 5, rect.bottom - 10), "center")
        self.draw_coin(rect.centerx - 6, rect.bottom - 10, 5)
        self.text("REROLL", self.font_tiny, color, (rect.centerx, rect.bottom + 4), "midtop")

    def draw_upgrade_box(self, g, o):
        k = o["k"]
        color = UPGRADE_COLORS[k]
        rare = g.is_rare_pick(k)
        t = time.monotonic()
        ready = o["y"] >= sh.BOX_Y and o["arm"] <= 0 and g.pick_lock <= 0
        bob = int(4 * math.sin(t * 3 + o["x"])) if ready else 0
        rect = pygame.Rect(0, 0, sh.BOX_W, sh.BOX_H)
        rect.center = (int(o["x"]), int(o["y"]) + bob)
        pygame.draw.rect(self.screen, (44, 34, 12) if rare else (18, 18, 38), rect,
                         border_radius=14)
        pulse = 5 if ready and int(t * 5) % 2 else 3
        if rare:                                   # gold frame + sparkles
            frame = GOLD if int(t * 4) % 2 else color
            pygame.draw.rect(self.screen, frame, rect.inflate(8, 8), 3, border_radius=17)
            pygame.draw.rect(self.screen, color, rect, pulse, border_radius=14)
            for i in range(4):
                a = t * 1.6 + i * math.tau / 4
                sx = rect.centerx + math.cos(a) * (rect.w / 2 + 6)
                sy = rect.centery + math.sin(a) * (rect.h / 2 + 6)
                pygame.draw.circle(self.screen, WHITE, (int(sx), int(sy)), 3)
            tag = pygame.Rect(0, 0, 64, 20)
            tag.center = (rect.centerx, rect.top)
            pygame.draw.rect(self.screen, GOLD, tag, border_radius=6)
            self.text("RARE", self.font_tiny, (40, 25, 0), tag.center, "center")
        else:
            pygame.draw.rect(self.screen, color if ready else GREY, rect, pulse,
                             border_radius=14)
        top, bottom = sh.UPGRADES[k]["name"]
        if bottom:
            self.text(top, self.font_med, color, (rect.centerx, rect.centery - 32), "center")
            self.text(bottom, self.font_med, color, (rect.centerx, rect.centery), "center")
        else:
            self.text(top, self.font_med, color, (rect.centerx, rect.centery - 16), "center")
        if rare:
            lvl_text = "ONE OF A KIND"
        elif k == "life":
            lvl_text = "LIVES %d" % g.lives
        else:
            lvl_text = "LV %d > %d" % (g.ups[k], g.ups[k] + 1)
        self.text(lvl_text, self.font_tiny, WHITE, (rect.centerx, rect.bottom - 26), "center")

    # ------------------------------------------------------------------
    # Drawing: the host's spectator view of one player's screen
    # ------------------------------------------------------------------
    def draw_shooter_snapshot(self, snap, x, y, s):
        scr = self.screen
        rect = pygame.Rect(x, y, int(sh.SW * s), int(sh.SH * s))
        pygame.draw.rect(scr, SPACE_BG, rect)
        if not isinstance(snap, dict):
            return
        scr.set_clip(rect)
        try:
            for ox, oy, kind in snap.get("o", []):
                bw, bh = max(6, int(sh.BOX_W * s)), max(6, int(sh.BOX_H * s))
                color = UPGRADE_COLORS[sh.UPGRADE_KINDS[kind]]
                pygame.draw.rect(scr, color, (x + ox * s - bw / 2, y + oy * s - bh / 2,
                                              bw, bh), 2)
            z = snap.get("z")
            if z:                                  # boss
                zx, zy, pct = z
                bw, bh = max(10, int(sh.BOSS_W * s)), max(8, int(sh.BOSS_H * s))
                r = pygame.Rect(0, 0, bw, bh)
                r.center = (int(x + zx * s), int(y + zy * s))
                pygame.draw.rect(scr, (200, 60, 90), r)
                pygame.draw.rect(scr, RED, (rect.x + 4, rect.y + 4,
                                            int((rect.w - 8) * pct / 100.0), 4))
            for code, ex, ey, sent in snap.get("e", []):
                w, h = ENEMY_SIZE[code]
                w, h = max(4, int(w * s)), max(4, int(h * s))
                r = pygame.Rect(0, 0, w, h)
                r.center = (int(x + ex * s), int(y + ey * s))
                pygame.draw.rect(scr, ENEMY_COLORS[code], r)
                if sent:
                    pygame.draw.rect(scr, SENT_COLOR, r, 2)
            for bx, by, big in snap.get("b", []):
                bw, bh = (max(3, int(9 * s)), max(6, int(70 * s))) if big else \
                         (max(2, int(5 * s)), max(3, int(16 * s)))
                pygame.draw.rect(scr, (255, 235, 90), (x + bx * s - bw / 2,
                                                       y + by * s - bh / 2, bw, bh))
            for qx, qy in snap.get("q", []):
                pygame.draw.rect(scr, RED, (x + qx * s - 2, y + qy * s - 2, 4, 4))
            if snap.get("l", 1) > 0:
                px, py = x + snap["x"] * s, y + snap.get("y", sh.PLAYER_Y) * s
                k = max(8, int(26 * s))
                pygame.draw.polygon(scr, (90, 220, 255),
                                    [(px, py - k), (px - k, py + k * 0.8),
                                     (px, py + k * 0.4), (px + k, py + k * 0.8)])
        except (TypeError, ValueError, IndexError, KeyError, AttributeError):
            pass
        finally:
            scr.set_clip(None)


# where each enemy's engines are: (x from the middle, y from the top, size)
ENEMY_ENGINES = {0: ((0, 3, 5),), 1: ((-9, 3, 5), (9, 3, 5)),
                 2: ((-20, 3, 6), (0, 1, 6), (20, 3, 6)), 4: ((0, 2, 4),),
                 5: ((-6, 2, 4), (6, 2, 4))}

METAL = (150, 158, 180)
DARK = (32, 34, 46)


def paint_drone(p):                    # 38 x 34: a sharp red dart
    w, h = 38, 34
    p.poly(p.shade(METAL, 1.25, 0.45), [(1, 2), (w / 2, 8), (w - 1, 2), (w / 2, h - 1)])
    p.poly(p.shade((230, 70, 70), 1.2, 0.6), [(7, 5), (w / 2, 11), (w - 7, 5), (w / 2, h - 9)])
    p.poly(DARK, [(w / 2 - 4, 14), (w / 2 + 4, 14), (w / 2, h - 3)])
    p.poly((255, 255, 255, 120), [(3, 3), (w / 2, 9), (w / 2 - 2, 12), (6, 5)])
    p.poly((20, 22, 30), [(1, 2), (w / 2, 8), (w - 1, 2), (w / 2, h - 1)], 1)
    p.rect(p.shade((90, 94, 110)), (w / 2 - 5, 0, 10, 6), 2)


def paint_fighter(p):                  # 46 x 40: wide wings, orange stripes
    w, h = 46, 40
    cx = w / 2
    for s in (-1, 1):
        p.poly(p.shade(METAL, 1.2, 0.5), [(cx + s * 6, 6), (cx + s * 23, 14), (cx + s * 21, 26),
                                          (cx + s * 7, 30)])
        p.line((240, 150, 40), (cx + s * 9, 14), (cx + s * 20, 18), 3)
        p.rect(DARK, (cx + s * 19 - 2, 20, 4, 14), 1)
    p.poly(p.shade((120, 126, 145), 1.3, 0.5), [(cx - 8, 0), (cx + 8, 0), (cx + 9, 22),
                                                (cx, h - 1), (cx - 9, 22)])
    p.poly(p.shade((240, 150, 40), 1.1, 0.6), [(cx - 5, 4), (cx + 5, 4), (cx + 4, 14), (cx - 4, 14)])
    p.ellipse(p.shade((40, 30, 30), 1, 1), (cx - 6, 18, 12, 14))
    p.poly((20, 22, 30), [(cx - 8, 0), (cx + 8, 0), (cx + 9, 22), (cx, h - 1), (cx - 9, 22)], 1)


def paint_tank(p):                     # 70 x 56: armoured gunship
    w, h = 70, 56
    cx = w / 2
    hull = [(0, 16), (13, 0), (w - 13, 0), (w, 16), (w, 40), (w - 13, h - 4), (13, h - 4), (0, 40)]
    for s in (-1, 1):                                  # gun barrels
        p.rect(p.shade((60, 62, 76), 1.3, 0.6), (cx + s * 20 - 3, 38, 6, 18), 2)
        p.rect((255, 120, 90), (cx + s * 20 - 2, h - 2, 4, 2), 1)
    p.poly(p.shade((100, 104, 122), 1.35, 0.45), hull)
    p.poly(p.shade((160, 80, 210), 1.2, 0.55), [(8, 18), (18, 8), (w - 18, 8), (w - 8, 18),
                                                (w - 8, 34), (8, 34)])
    for k in (14, 22, 30):                              # armour plates
        p.line((70, 40, 100), (10, k), (w - 10, k), 1)
    p.circle(p.shade((60, 60, 72), 1.3, 0.6), (cx, 28), 11)
    p.circle((25, 18, 30), (cx, 28), 8)
    p.poly((255, 255, 255, 70), [(14, 2), (w - 14, 2), (w - 18, 6), (18, 6)])
    p.poly((18, 18, 26), hull, 1)


def paint_splitter(p):                 # 46 x 42: green crystal
    w, h = 46, 42
    cx, cy = w / 2, h / 2
    pts = [(cx, 0), (w, cy), (cx, h), (0, cy)]
    p.poly(p.shade((80, 200, 110), 1.5, 0.45), pts)
    p.poly(p.shade((150, 255, 170), 1.2, 0.7), [(cx, 4), (cx + 10, cy), (cx, cy + 6), (cx - 10, cy)])
    p.poly((255, 255, 255, 90), [(cx, 1), (cx - 18, cy - 2), (cx - 8, cy - 2)])
    p.lines((20, 70, 35), [(cx, 0), (cx - 4, cy - 6), (cx + 4, cy + 6), (cx, h)], 2)
    p.poly((30, 90, 45), pts, 1.5)


def paint_mini(p):                     # 24 x 22: little green dart
    w, h = 24, 22
    p.poly(p.shade((150, 240, 150), 1.3, 0.5), [(0, 1), (w / 2, 6), (w, 1), (w / 2, h)])
    p.poly(DARK, [(w / 2 - 3, 8), (w / 2 + 3, 8), (w / 2, h - 3)])
    p.poly((40, 80, 40), [(0, 1), (w / 2, 6), (w, 1), (w / 2, h)], 1)


def paint_diver(p):                    # 40 x 46: an orange arrow
    w, h = 40, 46
    cx = w / 2
    pts = [(cx, h), (0, 14), (cx - 8, 19), (cx - 8, 0), (cx + 8, 0), (cx + 8, 19), (w, 14)]
    p.poly(p.shade((255, 110, 60), 1.3, 0.55), pts)
    p.poly(p.shade(METAL, 1.2, 0.5), [(cx - 5, 2), (cx + 5, 2), (cx + 5, 22), (cx, 30), (cx - 5, 22)])
    p.ellipse(p.shade((255, 220, 120), 1.1, 0.5), (cx - 3, 22, 6, 12))
    p.poly((255, 255, 255, 80), [(2, 15), (cx - 8, 20), (cx - 2, 30)])
    p.poly((70, 25, 10), pts, 1.2)


def paint_rock(p, angle, variant):     # 64 x 60: a lumpy grey rock with craters
    cx, cy = 32, 30
    rnd = [1.0, 0.86, 1.05, 0.93, 0.98, 0.84, 1.04, 0.9, 1.0, 0.88, 0.97]
    pts = []
    n = len(rnd)
    for i in range(n):
        a = math.radians(angle) + i * math.tau / n
        r = 27 * rnd[(i + variant * 3) % n]
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    p.poly(Gradient((168, 160, 150), (70, 64, 60)), pts)
    p.poly((50, 46, 44), pts, 1.5)
    for dx, dy, cr in ((-8, -6, 6), (9, 5, 5), (-3, 11, 4), (10, -10, 3)):
        a = math.radians(angle)
        x = cx + dx * math.cos(a) - dy * math.sin(a)
        y = cy + dx * math.sin(a) + dy * math.cos(a)
        p.circle((86, 80, 76), (x, y), cr)
        p.circle((140, 132, 124), (x - cr * 0.25, y - cr * 0.25), cr * 0.6)
        p.circle((96, 90, 84), (x + cr * 0.15, y + cr * 0.15), cr * 0.6)


def paint_curse(p):                    # 52 x 52: the purple curse eye
    c = 26
    p.circle(Gradient((110, 50, 170), (40, 12, 70)), (c, c), 25)
    for i in range(8):                                 # little spikes
        a = i * math.tau / 8
        p.poly((90, 30, 140), [(c + math.cos(a - 0.2) * 22, c + math.sin(a - 0.2) * 22),
                               (c + math.cos(a) * 26, c + math.sin(a) * 26),
                               (c + math.cos(a + 0.2) * 22, c + math.sin(a + 0.2) * 22)])
    p.ellipse(Gradient((255, 250, 255), (200, 180, 230)), (c - 16, c - 9, 32, 18))
    p.ellipse((70, 20, 110), (c - 16, c - 9, 32, 18), 1.5)
    p.circle((210, 150, 255), (c, c), 23, 1.5)


ENEMY_PAINT = {0: paint_drone, 1: paint_fighter, 2: paint_tank, 3: paint_splitter,
               4: paint_mini, 5: paint_diver, 7: paint_curse}


def paint_starfighter(p, sp, s, cursed, stripe):
    """The player's ship on a sprite; ox, oy = where the ship's middle is."""
    ox, oy = sp + 3, 30 * s + 2
    metal = (170, 150, 210) if cursed else (215, 220, 232)
    dark = (70, 74, 92)

    for side in (-1, 1):
        wing = [(ox + side * 5 * s, oy - 2 * s), (ox + side * sp, oy + 12 * s),
                (ox + side * sp, oy + 21 * s), (ox + side * 6 * s, oy + 15 * s)]
        p.poly(Gradient(kit.scale(metal, 1.1), kit.scale(metal, 0.55)), wing)
        p.poly(dark, wing, 0.8 * s)
        p.line(stripe, (ox + side * 9 * s, oy + 6 * s), (ox + side * (sp - 3 * s), oy + 15 * s), 3 * s)
        gx = ox + side * (sp - 1 * s)                               # wingtip cannon
        p.rect(Gradient((120, 124, 140), (50, 52, 64)), (gx - 1.6 * s, oy - 8 * s, 3.2 * s, 27 * s), 1 * s)
        p.rect((255, 120, 100), (gx - 1.2 * s, oy - 10 * s, 2.4 * s, 3 * s), 1 * s)
    nose = [(ox, oy - 28 * s), (ox - 6 * s, oy - 8 * s), (ox - 7 * s, oy + 18 * s),
            (ox + 7 * s, oy + 18 * s), (ox + 6 * s, oy - 8 * s)]
    p.poly(Gradient(kit.scale(metal, 1.15), kit.scale(metal, 0.6)), nose)
    p.poly((255, 255, 255, 110), [(ox - 1 * s, oy - 26 * s), (ox - 5 * s, oy - 8 * s),
                                  (ox - 5.5 * s, oy + 16 * s), (ox - 2.5 * s, oy + 16 * s)])
    p.poly(dark, nose, 0.8 * s)
    p.line(stripe, (ox, oy - 26 * s), (ox, oy - 16 * s), 2 * s)
    p.ellipse(Gradient((150, 210, 255), (30, 80, 170)), (ox - 4 * s, oy - 10.5 * s, 8 * s, 13 * s))
    p.ellipse((235, 250, 255), (ox - 2.4 * s, oy - 9 * s, 2.6 * s, 5 * s))


BOSS_ACCENTS = [(220, 60, 60), (90, 140, 255), (80, 220, 140), (255, 170, 50)]


def paint_boss(p, accent):
    hw, hh = sh.BOSS_W // 2, sh.BOSS_H // 2
    ox, oy = hw + 20, hh
    hull = [(ox - hw, oy - 10), (ox - hw + 40, oy - hh), (ox + hw - 40, oy - hh),
            (ox + hw, oy - 10), (ox + hw - 25, oy + hh - 20), (ox + 30, oy + hh),
            (ox - 30, oy + hh), (ox - hw + 25, oy + hh - 20)]
    for side in (-1, 1):                     # wings with guns
        wing = [(ox + side * hw, oy - 10), (ox + side * (hw + 18), oy + 20),
                (ox + side * (hw - 25), oy + hh - 20)]
        p.poly(Gradient((120, 126, 146), (44, 46, 58)), wing)
        p.poly((30, 32, 42), wing, 1)
        p.rect(Gradient((80, 82, 98), (26, 26, 34)), (ox + side * 55 - 6, oy + hh - 18, 12, 26), 3)
        p.rect(accent, (ox + side * 55 - 4, oy + hh + 5, 8, 3), 1)
    p.poly(Gradient((132, 138, 160), (40, 42, 54), (84, 88, 106)), hull)
    inner = [(ox - hw + 22, oy - 6), (ox - hw + 50, oy - hh + 12), (ox + hw - 50, oy - hh + 12),
             (ox + hw - 22, oy - 6), (ox + hw - 40, oy + hh - 26), (ox - hw + 40, oy + hh - 26)]
    p.poly(Gradient(kit.scale(accent, 0.55), kit.scale(accent, 0.2)), inner)
    for k in range(-2, 3):                   # armour plating lines
        p.line((70, 74, 90), (ox - hw + 34, oy + k * 12), (ox + hw - 34, oy + k * 12), 1)
    for k in range(-3, 4):                   # rows of lit windows
        p.rect(kit.scale(accent, 1.3), (ox + k * 22 - 3, oy - hh + 6, 6, 3), 1)
    p.poly((255, 255, 255, 60), [(ox - hw + 42, oy - hh + 1), (ox + hw - 42, oy - hh + 1),
                                 (ox + hw - 36, oy - hh + 5), (ox - hw + 36, oy - hh + 5)])
    p.poly((24, 26, 34), hull, 1.5)
    p.circle(Gradient((70, 72, 86), (16, 16, 22)), (ox, oy), 27)
    p.circle((14, 14, 20), (ox, oy), 21)
