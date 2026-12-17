"""Multiplayer screens of the arcade (a mixin for App in main.py): the
multiplayer menu, hosting (the host Pi or "play without host"), joining,
the lobbies, the countdown, playing and the results. The network part itself
is in multiplayer.py."""
import math
import time

import pygame

import multiplayer as mp
import shooter as sh
from arcade_games import GAME_MENUS, GAME_MODES, GAME_TITLES, HOST_GAMES, HOST_MODE, MP_MODES, MP_NOTES
from common import W, H, WHITE, GREY, GOLD, RED, GREEN
from title_ui import HUD_LABEL, MEDALS, NEON_CYAN, NEON_PINK, PANEL_FILL, _mix
from shooter import Shooter
from tetris import Tetris, BOARD_X, BOARD_Y, CELL, COLORS, COLS, MAX_START_LEVEL, ROWS

# every player's colour in the lobbies (the 1st player is blue, the 2nd gold, ...)
PLAYER_COLS = [(90, 185, 255), (255, 175, 50), (120, 230, 140), (255, 110, 170),
               (180, 140, 255), (255, 120, 90), (100, 230, 230), (240, 230, 120)]


class MultiplayerUI:
    # -- multiplayer menu
    def handle_mp(self, presses):
        r = self.menus["mp"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back" or (kind == "ok" and idx == 2):
            self.set_state(GAME_MENUS.get(self.mp_game, "main"), reset=False)
        elif kind == "ok":
            if idx == 0:
                self.start_self_host()
            elif idx == 1:
                self.start_joining()

    # -- play without host: this Pi runs the game server in the background and
    #    joins it itself, so there's no spectator Pi needed.
    def start_self_host(self):
        try:
            self.host = mp.HostSession(self.player_name, self.mp_game)
        except OSError as exc:
            self.host = None
            self.say("COULD NOT START GAME: %s" % exc)
            return
        self.mp_level = self.start_level
        self.mp_init_mode()
        self.mp_self = True
        self.client = mp.ClientSession("127.0.0.1", self.host.port, self.player_name)
        self.set_state("connecting")

    # -- the host Pi (started with --host): pick the game to host
    def handle_host_pick(self, presses):
        r = self.menus["host_pick"].handle(presses)
        if r and r[0] == "ok":
            self.mp_game = HOST_GAMES[r[1]]
            self.start_hosting()

    def host_home(self):
        """Where hosting goes back to: the host Pi's game list."""
        return "host_pick" if HOST_MODE else "mp"

    # -- hosting (spectator Pi)
    def start_hosting(self):
        try:
            self.host = mp.HostSession(self.player_name, self.mp_game)
        except OSError as exc:
            self.host = None
            self.say("COULD NOT START HOST: %s" % exc)
            return
        self.mp_level = self.start_level
        self.mp_init_mode()
        self.host_menu_open = False
        self.set_state("host_lobby")

    # -- game modes in multiplayer: the host picks one in the lobby
    def mp_init_mode(self):
        """Start with the mode picked in the game's own menu (if it works online)."""
        game = self.mp_game
        mode = self.mode_of(game) if game in GAME_MODES else "CLASSIC"
        if mode not in MP_MODES.get(game, ["CLASSIC"]):
            mode = "CLASSIC"
        self.host.set_mode(mode)

    def mp_step_mode(self, step):
        modes = MP_MODES.get(self.mp_game, ["CLASSIC"])
        cur = self.host.game_mode
        i = modes.index(cur) if cur in modes else 0
        mode = modes[(i + step) % len(modes)]
        self.host.set_mode(mode)
        names = [m for m, _d in GAME_MODES.get(self.mp_game, [])]
        if mode in names:                          # the game's menu follows along
            self.mode_idx[self.mp_game] = names.index(mode)

    def mode_text(self, game, mode):
        desc = dict(GAME_MODES.get(game, [])).get(mode, "")
        return MP_NOTES.get((game, mode), desc)

    def stop_hosting(self):
        if self.host:
            self.host.close()
            self.host = None

    def lobby_setting(self, a):
        """The host's lobby: LEFT / RIGHT = game mode, UP / DOWN = Tetris level."""
        if a in ("left", "right"):
            self.mp_step_mode(-1 if a == "left" else 1)
        elif a in ("up", "down") and self.mp_game == "tetris":
            step = 1 if a == "up" else -1
            self.mp_level = max(1, min(MAX_START_LEVEL, self.mp_level + step))

    def handle_host_lobby(self, presses):
        h = self.host
        for a in presses:
            if a == "button1":
                self.stop_hosting()
                self.set_state(self.host_home(), reset=False)
                return
            self.lobby_setting(a)
            if a == "button2":
                if h.start_game(self.mp_level if self.mp_game == "tetris" else 1):
                    self.host_menu_open = False
                    self.set_state("host_watch")
                elif h.is_coop() and len(h.players) > 2:
                    self.say("CO-OP IS FOR EXACTLY 2 PLAYERS")
                else:
                    self.say("WAITING FOR PLAYERS...")
                return

    def handle_host_watch(self, presses):
        h = self.host
        if not self.host_menu_open:
            if "button1" in presses:
                self.host_menu_open = True
                self.menus["host_pause"].sel = 0
            return
        r = self.menus["host_pause"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back" or (kind == "ok" and idx == 0):
            self.host_menu_open = False
        elif kind == "ok":
            if idx == 1:
                h.finish()
                self.host_menu_open = False
            elif idx == 2:
                self.stop_hosting()
                self.set_state(self.host_home(), reset=False)

    def handle_host_results(self, presses):
        if any(a in ("button1", "button2") for a in presses):
            self.host.back_to_lobby()
            self.set_state("host_lobby")

    # -- joining (playing Pi)
    def start_joining(self):
        if self.wifi:
            self.wifi.check_now()         # host just switched on? join its Wi-Fi now
        self.stop_finder()
        self.finder = mp.Finder()
        self.finder.start()
        self.join_hosts = []
        self.menus["join"].items = ["BACK"]
        self.set_state("join")

    def stop_finder(self):
        if self.finder:
            self.finder.stop()
            self.finder = None

    def handle_join(self, presses):
        r = self.menus["join"].handle(presses)
        if not r:
            return
        kind, idx = r
        hosts = self.join_hosts
        if kind == "back" or (kind == "ok" and idx >= len(hosts)):
            self.stop_finder()
            self.set_state("mp", reset=False)
        elif kind == "ok":
            host = hosts[idx]
            if host.get("phase") != "lobby":
                self.say("THAT GAME HAS ALREADY STARTED")
                return
            self.stop_finder()
            self.client = mp.ClientSession(host["ip"], host["port"], self.player_name)
            self.set_state("connecting")

    def handle_connecting(self, presses):
        if "button1" in presses:
            self.leave_client()
            self.start_joining()

    def handle_client_lobby(self, presses):
        if "button1" in presses:
            self.leave_client()
            self.set_state("mp", reset=False)
            return
        if not self.mp_self or not self.host:
            return
        for a in presses:                  # we are the one who starts the round
            self.lobby_setting(a)
            if a == "button2":
                if len(self.host.players) < 2:
                    self.say("WAITING FOR OTHER PLAYERS...")
                elif self.host.is_coop() and len(self.host.players) > 2:
                    self.say("CO-OP IS FOR EXACTLY 2 PLAYERS")
                else:
                    self.host.start_game(self.mp_level if self.mp_game == "tetris" else 1)
                return

    def handle_mp_countdown(self, presses):
        if "button1" in presses:
            self.leave_client()
            self.set_state("mp", reset=False)

    def handle_mp_play(self, presses):
        if self.mp_menu_open:
            r = self.menus["mp_pause"].handle(presses)
            if not r:
                return
            kind, idx = r
            if kind == "back" or (kind == "ok" and idx == 0):
                self.mp_menu_open = False
            elif kind == "ok" and idx == 1:
                self.leave_client()
                self.set_state("mp", reset=False)
            return
        if self.mp_game == "pulsar" or self.mp_coop:
            self.handle_sim_mp(presses)           # B1 = menu, the rest goes to the host
            return
        shooter = self.mp_game == "shooter"
        if self.game.game_over or shooter:       # shooter: BUTTON1 = menu, BUTTON2 = fire
            if "button1" in presses:
                self.mp_menu_open = True
                self.menus["mp_pause"].sel = 0
            return
        if self.piece_input(presses):
            self.mp_menu_open = True
            self.menus["mp_pause"].sel = 0
            self.das_dir = 0

    def handle_mp_results(self, presses):
        if any(a in ("button1", "button2") for a in presses):
            if self.mp_self and self.host and self.host.phase == "results":
                self.host.back_to_lobby()
            if self.client:
                self.set_state("client_lobby")
            else:
                self.set_state("mp", reset=False)

    def leave_client(self):
        self.mp_coop = False
        if self.client:
            self.client.close()
            self.client = None
        if self.mp_self:                   # our own server goes too
            self.mp_self = False
            self.stop_hosting()

    def drop_client(self, text):
        self.leave_client()
        self.say(text)
        self.set_state("mp", reset=False)

    def begin_mp_round(self, msg):
        try:
            seed = int(msg.get("seed", 1))
            level = max(1, min(30, int(msg.get("level", 1))))
            self.countdown = float(msg.get("countdown", 3.0))
        except (TypeError, ValueError):
            seed, level, self.countdown = 1, 1, 3.0
        gm = str(msg.get("gm", "CLASSIC"))
        self.mp_coop = msg.get("game") == "shooter" and gm == sh.COOP_MODE
        if self.mp_coop:
            self.mp_game = "shooter"
            self.game = self.sh_begin_coop(msg, seed)
        elif msg.get("game") == "shooter":
            self.mp_game = "shooter"
            self.game = Shooter(seed, multiplayer=True, mode=gm)
        elif msg.get("game") == "pulsar":
            self.mp_game = "pulsar"
            self.game = self.pu_begin_versus(msg, seed)
        else:
            self.mp_game = "tetris"
            self.game = Tetris(level, seed, mode=gm)
        self.das_dir = 0
        self.das_timer = 0
        self.mp_menu_open = False
        self.mp_sent_dead = False
        self.last_state_send = 0.0
        self.set_state("mp_countdown")

    def pump_client(self):
        c = self.client
        for kind, msg in c.poll():
            if self.client is not c:
                break
            if kind == "connected":
                if self.state == "connecting":
                    self.set_state("client_lobby")
            elif kind == "failed":
                self.drop_client("COULD NOT CONNECT")
            elif kind == "full":
                self.drop_client("GAME FULL OR ALREADY STARTED")
            elif kind == "closed":
                self.drop_client("LOST CONNECTION TO HOST")
            elif kind == "start":
                if self.state in ("client_lobby", "mp_results"):
                    self.begin_mp_round(msg)
            elif kind == "garbage":
                if (self.state == "mp_play" and self.mp_game == "tetris"
                        and self.game and not self.game.game_over):
                    self.game.queue_garbage(msg.get("hole", 0))
            elif kind == "enemy":
                if (self.state == "mp_play" and self.mp_game == "shooter"
                        and self.game and not self.game.game_over):
                    self.game.queue_enemy(msg.get("k"), msg.get("fx", 0.5))
            elif kind == "fs":
                if ((self.mp_game == "pulsar" or self.mp_coop)
                        and self.state in ("mp_play", "mp_countdown")):
                    self.game.apply(msg)
            elif kind == "over":
                if self.state in ("mp_play", "mp_countdown"):
                    ranking = msg.get("ranking", [])
                    self.mp_ranking = ranking if isinstance(ranking, list) else []
                    self.mp_menu_open = False
                    self.set_state("mp_results")
                    if self.mp_coop:
                        self.sh_coop_over(msg.get("coop"))


    def update_mp_play(self, dt):
        if self.mp_coop or self.mp_game == "pulsar":
            # the host runs the game: send our buttons, and keep the picture
            # moving smoothly between the host's snapshots
            self.send_mp_buttons()
            held = set() if self.mp_menu_open else self.input.held
            self.game.predict(dt, held)
            if self.mp_coop:
                self.game.scroll_stars(dt / 1000.0)
            return
        if self.mp_game == "shooter":
            self.update_shooter_mp(dt)
            return
        g = self.game
        c = self.client
        if c is None:
            return
        self.update_piece(dt, not self.mp_menu_open and not g.game_over)
        if g.clears_unsent:
            c.send_clear(g.clears_unsent)
            g.clears_unsent = 0
        now = time.monotonic()
        if g.game_over:
            if not self.mp_sent_dead:
                self.mp_sent_dead = True
                c.send_dead(g.snapshot(), g.score, g.lines, g.level)
        elif now - self.last_state_send >= 0.05:          # 20 times a second
            self.last_state_send = now
            c.send_state(g.snapshot(), g.score, g.lines, g.level)

    def update_mp_countdown(self, dt):
        if self.state_age / 1000.0 >= self.countdown:
            self.set_state("mp_play")

    def update_join(self, dt):
        f = self.finder
        hosts = [h for h in (f.get_hosts() if f else [])
                 if h.get("mode", "tetris") == self.mp_game]
        self.join_hosts = hosts
        items = []
        for h in hosts:
            tag = "%d IN" % h["players"] if h["phase"] == "lobby" else "STARTED"
            items.append("%s  [%s]" % (h["name"], tag))
        items.append("BACK")
        menu = self.menus["join"]
        menu.items = items
        menu.sel = min(menu.sel, len(items) - 1)

    def draw_snapshot(self, board, x, y, cell):
        """Draw a board string (200 chars) - used for the host's spectator view."""
        pygame.draw.rect(self.screen, (8, 8, 14), (x, y, COLS * cell, ROWS * cell))
        if not board:
            return
        for i, ch in enumerate(board):
            if ch != "." and ch in COLORS:
                r, c = divmod(i, COLS)
                self.screen.blit(self.sprite(COLORS[ch], cell), (x + c * cell, y + r * cell))

    # ------------------------------------------------------------------
    # Drawing: the parts every multiplayer screen uses
    # ------------------------------------------------------------------
    def mp_title(self, text, y=78, glow=NEON_PINK, size=64):
        img = self.neon_title(text, glow, size)
        self.screen.blit(img, img.get_rect(center=(W // 2, y)))

    def mp_hint(self, text, y=H - 22):
        self.text(text, self.font_tiny, (200, 190, 240), (W // 2, y), "center")

    def mp_prompt(self, text, y, color=GREEN):
        """A pulsing pill: what to press now (B2: START GAME, ...)."""
        t = time.monotonic()
        img = self.font_med.render(text, True, color)
        box = img.get_rect(center=(W // 2, y)).inflate(48, 22)
        pulse = 0.5 + 0.5 * math.sin(t * 4)
        for grow, shade in ((16, 0.18), (8, 0.36)):
            pygame.draw.rect(self.screen, _mix(PANEL_FILL, color, shade * pulse),
                             box.inflate(grow, grow), 3, border_radius=box.h // 2 + grow // 2)
        self.draw_glass(box, box.h // 2, color)
        self.screen.blit(img, img.get_rect(center=box.center))

    def mp_wait(self, text, y, color=(190, 180, 230)):
        """Waiting text with dots that walk."""
        dots = "." * (int(time.monotonic() * 2.5) % 4)
        img = self.font_small.render(text + dots, True, color)
        self.screen.blit(img, img.get_rect(midleft=(W // 2 - self.font_small.size(text)[0] // 2, y)))

    def mp_info(self, rows, y):
        """A glass panel with label / value rows (host name, IP, ...)."""
        box = pygame.Rect(40, y, W - 80, 16 + 30 * len(rows))
        self.draw_glass(box, 14)
        for i, (label, value) in enumerate(rows):
            ry = y + 23 + i * 30
            self.text(label, self.font_small, HUD_LABEL, (box.x + 20, ry), "midleft")
            self.text(value, self.font_small, WHITE, (box.right - 20, ry), "midright")
        return box.bottom

    def draw_avatar(self, i, name, center, r=18):
        """A round badge in the player's colour with their first letter."""
        col = PLAYER_COLS[i % len(PLAYER_COLS)]
        pygame.draw.circle(self.screen, _mix((0, 0, 0), col, 0.35), center, r + 3)
        pygame.draw.circle(self.screen, col, center, r)
        pygame.draw.circle(self.screen, _mix(col, WHITE, 0.55), center, r, 2)
        letter = (name.strip() or "?")[0]
        self.text(letter, self.font_med, (20, 16, 40), (center[0], center[1] + 1), "center")

    def draw_player_card(self, i, name, y, me=False, right="", right_col=GOLD):
        rect = pygame.Rect(40, y, W - 80, 50)
        self.draw_glass(rect, 14, None if me else (55, 45, 100))
        if me:
            self.draw_neon_frame(rect, 2, 14)
        self.draw_avatar(i, name, (rect.x + 32, rect.centery))
        font = self.font_med if self.font_med.size(name)[0] < 260 else self.font_small
        self.text(name, font, GOLD if me else WHITE, (rect.x + 64, rect.centery), "midleft")
        if me:
            tag = self.font_tiny.render("YOU", True, (20, 16, 40))
            pill = tag.get_rect(midleft=(rect.x + 72 + font.size(name)[0], rect.centery))
            pygame.draw.rect(self.screen, NEON_CYAN, pill.inflate(12, 6), border_radius=8)
            self.screen.blit(tag, pill)
        if right:
            self.text(right, self.font_med, right_col, (rect.right - 18, rect.centery), "midright")
        else:                                   # a "connected" light
            t = time.monotonic()
            glow = 0.55 + 0.45 * math.sin(t * 3 + i)
            pygame.draw.circle(self.screen, _mix(PANEL_FILL, GREEN, glow),
                               (rect.right - 26, rect.centery), 7)

    def draw_empty_slot(self, y):
        rect = pygame.Rect(40, y, W - 80, 50)
        t = time.monotonic()
        col = _mix((40, 40, 80), (90, 90, 150), 0.5 + 0.5 * math.sin(t * 2 + y))
        for x in range(rect.x + 8, rect.right - 8, 18):         # dashed outline
            pygame.draw.line(self.screen, col, (x, rect.y), (x + 9, rect.y), 2)
            pygame.draw.line(self.screen, col, (x, rect.bottom), (x + 9, rect.bottom), 2)
        self.text("FREE SPOT", self.font_small, col, rect.center, "center")

    def draw_roster(self, names, y0, slots=0):
        """The players in the lobby as cards (+ free spots up to `slots`)."""
        step = 58
        for i, (name, is_me) in enumerate(names):
            self.draw_player_card(i, name, y0 + i * step, is_me)
        for i in range(len(names), max(slots, 1 if not names else 0)):
            self.draw_empty_slot(y0 + i * step)
        return y0 + max(len(names), slots, 1) * step

    def draw_lobby_mode(self, mode, y, can_change):
        """The game mode in a glass panel (with < > when you can change it)."""
        cx = W // 2
        box = pygame.Rect(40, y - 26, W - 80, 74)
        self.draw_glass(box, 14, (75, 60, 130))
        self.text("MODE", self.font_tiny, HUD_LABEL, (box.x + 18, box.y + 12), "midleft")
        self.text(mode, self.font_med, GOLD, (cx, y), "center")
        if can_change:
            nudge = int(3 * math.sin(time.monotonic() * 5))
            w = self.font_med.size(mode)[0] // 2 + 26 + nudge
            for side in (-1, 1):
                x = cx + side * w
                pygame.draw.polygon(self.screen, GOLD, [(x + side * 8, y), (x - side * 6, y - 10),
                                                        (x - side * 6, y + 10)])
        self.text(self.mode_text(self.mp_game, mode), self.font_tiny, (200, 190, 240),
                  (cx, y + 30), "center")

    # ------------------------------------------------------------------
    # Drawing: the screens
    # ------------------------------------------------------------------
    def draw_mp(self):
        t = time.monotonic()
        self.mp_title("MULTIPLAYER", 82)
        self.text(GAME_TITLES.get(self.mp_game, "TETRIS"), self.font_med, NEON_CYAN,
                  (W // 2, 148), "center")
        box = pygame.Rect(40, 182, W - 80, 150)
        self.draw_glass(box, 16)
        rows = (("PLAY WITHOUT HOST", "THIS PI HOSTS AND PLAYS"),
                ("JOIN A GAME", "PLAY IN SOMEONE ELSE'S GAME"),
                ("", "OR IN THE ARCADE HOST'S GAME"))
        for i, (a, b) in enumerate(rows):
            y = box.y + 30 + i * 42
            if a:
                self.text(a, self.font_small, GOLD, (box.x + 20, y), "midleft")
            self.text(b, self.font_tiny, (200, 190, 240), (box.right - 20, y), "midright")
        for i in range(3):                       # little "network" pulses between Pis
            p = (t * 0.8 + i / 3.0) % 1.0
            x = int(box.x + 20 + p * (box.w - 40))
            pygame.draw.circle(self.screen, _mix(PANEL_FILL, NEON_CYAN, 1 - abs(p - 0.5) * 2),
                               (x, box.bottom - 6), 3)
        self.draw_menu(self.menus["mp"], top=420)

    def draw_host_lobby(self):
        h = self.host
        cx = W // 2
        self.mp_title("HOSTING", 70)
        self.text(GAME_TITLES.get(h.game, "TETRIS"), self.font_med, NEON_CYAN, (cx, 128),
                  "center")
        y = self.mp_info([("NAME", h.name), ("IP", h.ip)], 152) + 14
        self.text("PLAYERS  %d / %d" % (len(h.players), h.max_players), self.font_small, GOLD,
                  (cx, y + 10), "center")
        need = h.needed_players() or 2
        names = [(p["name"], False) for p in h.players.values()]
        self.draw_roster(names, y + 32, min(h.max_players, max(need, len(names) + 1)))
        self.draw_lobby_mode(h.game_mode, 712, True)
        if h.game == "tetris":
            self.text("START LEVEL  (UP / DOWN)  %d" % self.mp_level, self.font_small, WHITE,
                      (cx, 790), "center")
        need = h.needed_players()
        if need and len(h.players) > need:
            self.text("%s IS FOR EXACTLY %d PLAYERS" % (h.game_mode if h.is_coop() else "PULSAR",
                                                        need),
                      self.font_med, RED, (cx, 836), "center")
        elif need and len(h.players) == 1:
            self.mp_wait("WAITING FOR A 2ND PLAYER", 836)
        elif h.players:
            self.mp_prompt("B2: START GAME", 836)
        else:
            self.mp_wait("WAITING FOR PLAYERS", 836)
        self.mp_hint("B1: STOP HOSTING")

    def draw_client_lobby(self):
        c = self.client
        cx = W // 2
        own = self.mp_self and self.host
        if own:
            self.mp_title("YOUR GAME", 70, (80, 230, 120))
            y = self.mp_info([("GAME", GAME_TITLES.get(self.mp_game, "TETRIS")),
                              ("OTHERS JOIN", "JOIN A GAME > " + self.host.name)], 112)
        else:
            self.mp_title("CONNECTED", 70, (80, 230, 120))
            y = self.mp_info([("GAME", GAME_TITLES.get(self.mp_game, "TETRIS")),
                              ("HOST", c.host_name or "?")], 112)
        self.text("PLAYERS", self.font_small, GOLD, (cx, y + 24), "center")
        names = [(p.get("name", "?"), p.get("cid") == c.cid) for p in c.roster]
        self.draw_roster(names, y + 46, max(2, len(names)))
        if own:
            self.draw_lobby_mode(self.host.game_mode, 712, True)
            if self.mp_game == "tetris":
                self.text("START LEVEL  (UP / DOWN)  %d" % self.mp_level, self.font_small, WHITE,
                          (cx, 790), "center")
            if len(self.host.players) >= 2:
                self.mp_prompt("B2: START GAME", 836)
            else:
                self.mp_wait("WAITING FOR OTHER PLAYERS", 836)
        else:
            self.draw_lobby_mode(c.game_mode, 712, False)
            self.mp_wait("WAITING FOR THE HOST TO START", 800)
        self.mp_hint("B1: LEAVE")

    def draw_join(self):
        cx = W // 2
        t = time.monotonic()
        self.mp_title("JOIN " + GAME_TITLES.get(self.mp_game, "TETRIS").split()[-1], 80)
        if self.finder and self.finder.error:
            self.text("CANNOT LISTEN: %s" % self.finder.error[:30], self.font_small,
                      RED, (cx, 170), "center")
        elif not self.join_hosts:
            # a radar that sweeps around while it looks for games
            centre, r = (cx, 205), 52
            pygame.draw.circle(self.screen, (10, 30, 40), centre, r)
            for k in (1, 2, 3):
                pygame.draw.circle(self.screen, (30, 90, 110), centre, r * k // 3, 1)
            for k in range(14):
                a = t * 3 - k * 0.07
                col = _mix((10, 30, 40), (90, 255, 200), (1 - k / 14.0) ** 2)
                pygame.draw.line(self.screen, col, centre,
                                 (centre[0] + r * math.cos(a), centre[1] + r * math.sin(a)), 3)
            pygame.draw.circle(self.screen, (90, 255, 200), centre, r, 2)
            self.mp_wait("SEARCHING FOR GAMES", 280, GOLD)
            self.text("(THE HOST MUST BE IN ITS LOBBY)", self.font_tiny, GREY,
                      (cx, 306), "center")
        else:
            self.text("GAMES FOUND: %d" % len(self.join_hosts), self.font_small, GOLD,
                      (cx, 180), "center")
        self.draw_menu(self.menus["join"], top=370 if not self.join_hosts else 260)

    def draw_connecting(self):
        cx, cy = W // 2, 400
        t = time.monotonic()
        for k in range(8):                       # dots running round in a ring
            a = t * 4 + k * math.pi / 4
            s = 3 + int(5 * ((math.sin(t * 4 - k * 0.8) + 1) / 2))
            pygame.draw.circle(self.screen, _mix(NEON_CYAN, NEON_PINK, k / 7.0),
                               (int(cx + 46 * math.cos(a)), int(cy + 46 * math.sin(a))), s)
        self.mp_title("CONNECTING", 500, size=52)
        self.mp_hint("B1: CANCEL")

    def draw_mp_countdown(self):
        if self.mp_coop:
            self.draw_shooter_world(self.game)
            return
        if self.mp_game == "pulsar":
            self.draw_pulsar_world(self.game)
            return
        if self.mp_game == "shooter":
            self.draw_shooter_world(self.game, ("ALIVE", self.alive_text()))
        else:
            self.draw_play(("ALIVE", self.alive_text()))
        self.screen.blit(self.overlay, (0, 0))
        remaining = self.countdown - self.state_age / 1000.0
        n = max(1, int(math.ceil(remaining)))
        p = 1.0 - (remaining - (n - 1))             # 0 -> 1 during each second
        cx, cy = W // 2, H // 2
        ring = int(70 + 90 * p)                      # a ring that flies outwards
        col = _mix(NEON_CYAN, PANEL_FILL, p)
        pygame.draw.circle(self.screen, col, (cx, cy), ring, max(1, int(8 * (1 - p))))
        size = int(150 - 40 * min(1.0, p * 2.5))     # the number lands big, then settles
        img = self.neon_title(str(n), NEON_PINK, max(60, size // 6 * 6))
        self.screen.blit(img, img.get_rect(center=(cx, cy)))
        self.mp_title("GET READY!", cy - 170, (255, 170, 40), 56)

    def draw_ranking(self, ranking, me, coop=False):
        if coop:
            self.draw_coop_results(ranking, me)          # CO-OP: one team, one score
            return
        cx = W // 2
        t = time.monotonic()
        self.mp_title("ROUND OVER", 70, (255, 170, 40))
        if ranking:                                       # the winner, big
            win = str(ranking[0].get("name", "?"))
            self.draw_sparkles(t, 250)
            crown_y = 132 + int(4 * math.sin(t * 3))
            pts = [(cx - 30, crown_y + 22), (cx - 30, crown_y), (cx - 15, crown_y + 12),
                   (cx, crown_y - 6), (cx + 15, crown_y + 12), (cx + 30, crown_y),
                   (cx + 30, crown_y + 22)]
            pygame.draw.polygon(self.screen, MEDALS[0], pts)
            pygame.draw.polygon(self.screen, WHITE, pts, 2)
            img = self.neon_title(win, (255, 170, 40), 58, (255, 240, 200))
            self.screen.blit(img, img.get_rect(center=(cx, 196)))
            self.text("WINS!", self.font_med, GOLD, (cx, 246), "center")
        for i, r in enumerate(ranking[:mp.MAX_PLAYERS]):
            y = 290 + i * 62
            mine = me is not None and r.get("cid") == me
            rect = pygame.Rect(30, y, W - 60, 52)
            self.draw_glass(rect, 14, None if mine else (55, 45, 100))
            if mine:
                self.draw_neon_frame(rect, 2, 14)
            place = r.get("place", i + 1)
            if i < 3:
                pygame.draw.circle(self.screen, MEDALS[i], (rect.x + 30, rect.centery), 18)
                pygame.draw.circle(self.screen, WHITE, (rect.x + 30, rect.centery), 18, 2)
                self.text(str(place), self.font_small, (40, 20, 40),
                          (rect.x + 30, rect.centery + 1), "center")
            else:
                self.text(str(place), self.font_med, (160, 150, 200),
                          (rect.x + 30, rect.centery), "center")
            col = MEDALS[i] if i < 3 else WHITE
            self.text(str(r.get("name", "?")), self.font_med, col, (rect.x + 62, rect.centery),
                      "midleft")
            self.text(str(r.get("score", 0)), self.font_med, col,
                      (rect.right - 18, rect.centery), "midright")

    def draw_host_results(self):
        self.draw_ranking(self.host.ranking, None, getattr(self.host.fight, "coop", False))
        self.mp_hint("B1 / B2: BACK TO LOBBY")

    def draw_mp_results(self):
        me = self.client.cid if self.client else None
        self.draw_ranking(self.mp_ranking, me, self.mp_coop)
        self.mp_hint("B1 / B2: BACK TO LOBBY")

    def draw_host_pick(self):
        cx = W // 2
        img = self.neon_title("ARCADE HOST", size=72)
        self.screen.blit(img, img.get_rect(center=(cx, 90)))
        self.text("PICK A GAME TO HOST", self.font_med, GOLD, (cx, 160), "center")
        self.text("THE ARCADES JOIN WITH  MULTIPLAYER > JOIN A GAME", self.font_tiny,
                  (190, 180, 230), (cx, 196), "center")
        self.draw_menu(self.menus["host_pick"], top=280)
        self.text("NAME: %s     IP: %s" % (self.player_name, mp.local_ip()), self.font_tiny,
                  (160, 150, 205), (cx, H - 50), "center")

    def host_layout(self, n, uw=COLS, uh=ROWS, integer=True):
        """Best (scale, columns, rows) to fit n screens of uw x uh units.

        Tetris: units are cells (scale = cell size in pixels, whole numbers).
        Shooter: units are playfield pixels (scale is a fraction)."""
        area_w, area_h = W - 20, H - 130
        n = max(1, n)
        best, best_scale = (4 if integer else 0.1, 1, n), -1
        for cols in range(1, n + 1):
            rows = -(-n // cols)
            scale = min((area_w / cols - 12) / uw, (area_h / rows - 56) / uh)
            if integer:
                scale = int(scale)
            if scale > best_scale:
                best_scale = scale
                best = (max(4 if integer else 0.1, scale), cols, rows)
        return best

    def draw_host_watch(self):
        h = self.host
        if h.game == "pulsar":
            self.draw_pu_host_watch()
            return
        if h.fight is not None and h.game == "shooter":    # CO-OP: the host runs it
            self.draw_sh_host_watch()
            return
        now = time.monotonic()
        cx = W // 2
        players = list(h.players.values())
        alive = sum(1 for p in players if p["alive"])
        elapsed = int(max(0, now - h.t_go))
        bar = pygame.Rect(8, 6, W - 16, 100)
        self.draw_glass(bar, 14)
        img = self.neon_title("LIVE VIEW", NEON_PINK, 44)
        self.screen.blit(img, img.get_rect(center=(cx, 40)))
        if int(now * 2) % 2 == 0:                       # blinking "on air" light
            pygame.draw.circle(self.screen, RED, (bar.x + 22, 40), 7)
        self.text("%d / %d ALIVE" % (alive, len(players)), self.font_small, GREEN,
                  (bar.x + 18, 82), "midleft")
        self.text("%d:%02d" % (elapsed // 60, elapsed % 60), self.font_small, WHITE,
                  (bar.right - 18, 82), "midright")
        shooter = h.game == "shooter"
        if shooter:
            scale, cols, rows = self.host_layout(len(players), sh.SW, sh.SH, False)
            bw, bh = int(sh.SW * scale), int(sh.SH * scale)
        else:
            scale, cols, rows = self.host_layout(len(players))
            bw, bh = COLS * scale, ROWS * scale
        header = 56
        area_top = 118
        tile_w = (W - 20) / cols
        tile_h = (H - area_top - 10) / rows
        font = self.font_small if bw >= 170 else self.font_tiny
        for i, p in enumerate(players):
            col, row = i % cols, i // cols
            x = int(10 + col * tile_w + (tile_w - bw) / 2)
            y = int(area_top + row * tile_h + (tile_h - bh - header) / 2) + header
            info = str(p["score"])
            if shooter and isinstance(p["board"], dict):
                info += "  x%s" % p["board"].get("l", "?")
            self.text(p["name"], font, WHITE, (x + bw // 2, y - header + 2), "midtop")
            self.text(info, font, GOLD,
                      (x + bw // 2, y - header + 4 + font.get_height()), "midtop")
            if shooter:
                self.draw_shooter_snapshot(p["board"], x, y, scale)
            else:
                self.draw_snapshot(p["board"], x, y, scale)
            if now - p["hit"] < 0.6:
                border = RED
            elif now - p["sent"] < 0.6:
                border = GREEN
            else:
                border = GREY
            pygame.draw.rect(self.screen, border, (x - 3, y - 3, bw + 6, bh + 6), 3)
            if not p["alive"]:
                self.dim(bw, bh, x, y)
                self.text("LEFT" if p["gone"] else "OUT", self.font_med if bw < 170 else self.font_big,
                          RED, (x + bw // 2, y + bh // 2), "center")
        if not players:
            self.text("NO PLAYERS", self.font_med, GREY, (cx, H // 2), "center")
        remaining = h.t_go - now
        if remaining > 0:
            self.screen.blit(self.overlay, (0, 0))
            self.text(str(int(math.ceil(remaining))), self.font_huge, WHITE,
                      (cx, H // 2), "center")
        if self.host_menu_open:
            self.screen.blit(self.overlay, (0, 0))
            self.draw_menu(self.menus["host_pause"], "HOST MENU", top=330)

    def alive_text(self):
        roster = self.client.roster if self.client else []
        if not roster:
            return "-"
        return "%d/%d" % (sum(1 for p in roster if p.get("alive")), len(roster))

    def draw_mp_play(self):
        g = self.game
        if self.mp_game == "pulsar" or self.mp_coop:
            if self.mp_coop:
                self.draw_shooter_world(g)
            else:
                self.draw_pulsar_world(g)
            if self.mp_menu_open:
                self.screen.blit(self.overlay, (0, 0))
                self.draw_menu(self.menus["mp_pause"], "MENU",
                               lines=["THE GAME KEEPS GOING!"], top=330)
            return
        if self.mp_game == "shooter":
            self.draw_shooter_world(g, ("ALIVE", self.alive_text()))
            if g.game_over and not self.mp_menu_open:
                self.screen.blit(self.overlay, (0, 0))
        else:
            self.draw_play(("ALIVE", self.alive_text()))
            if g.game_over and not self.mp_menu_open:
                self.dim(COLS * CELL, ROWS * CELL, BOARD_X, BOARD_Y)
        if g.game_over and not self.mp_menu_open:
            self.text("YOU ARE OUT!", self.font_big, RED, (W // 2, 480), "center")
            self.text("WAITING FOR THE OTHERS...", self.font_small, WHITE,
                      (W // 2, 530), "center")
        if self.mp_menu_open:
            self.screen.blit(self.overlay, (0, 0))
            self.draw_menu(self.menus["mp_pause"], "MENU",
                           lines=["THE GAME KEEPS RUNNING!"], top=330)

