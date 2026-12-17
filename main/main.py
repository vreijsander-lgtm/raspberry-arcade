#!/usr/bin/env python3
"""
The ICT-Academie Arcade: the start screen, the arcade's own games, the
scoreboards and LAN multiplayer, on a portrait screen. run.sh starts this file.

Six inputs (keyboard, USB arcade stick / gamepad and/or GPIO buttons):
    UP       menu: move up
    DOWN     menu: move down        | in game: soft drop (hold)
    LEFT     menu: change value     | in game: move left
    RIGHT    menu: change value     | in game: move right
    BUTTON1  open the menu (in game) / go back
    BUTTON2  rotate piece (in game) / OK (in menus)

Where things are (all in main/ unless said otherwise):
    main.py           App: the screens, Tetris, scoreboard and name entry
    arcade_core.py    config.json, scoreboards, controls, menus
    arcade_games.py   the list of the arcade's own games and their modes
    title_ui.py       the start screen and the arcade look
    mp_ui.py          the multiplayer screens (network: multiplayer.py)
    more_games_ui.py  the students' games from more_games/
    fx.py             glows and sparks used by the arcade's own games
    side_art.py       the pictures beside the game on a wide monitor
    ../spaceshooter/shooter_ui.py, ../pulsar/pulsar_ui.py,
    ../startoss/toss_ui.py: the screens of those games
"""
import math
import os
import random
import socket
import sys
import time

import pygame

# (arcade_core comes first: it puts the game folders on the import path)
from arcade_core import BASE_DIR, Input, Menu, Scores, load_config
import fx as lights
import sprite_kit as kit
import menu_art
from sprite_kit import Gradient
import multiplayer as mp
from arcade_games import (FOLDER, GAME_MODES, GAME_STARTS, GAME_TITLES, GAME_VIEWS, GAMES,
                          HOST_GAMES, HOST_MODE, MENU_GAME, OWN_AUTHORS, OWN_BACKGROUND,
                          RANDOM_ITEM)
from common import W, H, WHITE, GOLD, RED
from mp_ui import MultiplayerUI
from shooter_ui import ShooterUI
from pulsar_ui import PulsarUI
from toss_ui import TossUI
from more_games_ui import MoreGamesUI
from title_ui import TitleUI, ARCADE_NAME, HUD_LABEL, MEDALS, NEON_CYAN, NEON_PINK
from tetris import Tetris, BOARD_X, BOARD_Y, CELL, COLORS, COLS, DAS_DELAY, DAS_RATE, MAX_START_LEVEL, NAME_LEN, ROWS
from name_filter import is_allowed
from shared_scores import ScoreSync
from arcade_wifi import WifiWatcher

# the scoreboard file of every game's normal mode (other modes:
# highscores_<game>_<mode>.json, see App.board_key)
BOARD_FILES = {"tetris": "highscores.json", "shooter": "highscores_shooter.json",
               "pulsar": "highscores_pulsar.json", "toss": "highscores_toss.json"}

# The name keyboard: a grid of big keys you walk over with the stick.
KEY_ROWS = ("1234567890", "QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM")      # QWERTY
KEY_SHIFT = (0.0, 0.0, 0.5, 1.5)  # how many keys each row starts to the right
KEY_ACTIONS = ("SPACE", "DEL", "OK")
GUARDED_STATES = ("entry", "gameover", "sh_over", "pu_over", "st_over", "sg_over", "mp_results",
                  "host_results")


def paint_block(p, color, size):
    """A Tetris block on a sprite_kit Pen: rounded, lit from the top, with a light strip."""
    def mix(a, b, f):
        return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))
    r = max(1.5, size / 7)
    edge = max(1.0, size / 16)
    p.rect(mix(color, (0, 0, 0), 0.6), (0.5, 0.5, size - 1, size - 1), r)
    p.rect(Gradient(mix(color, (255, 255, 255), 0.45), mix(color, (0, 0, 0), 0.35), color),
           (edge, edge, size - 2 * edge, size - 2 * edge), r - edge / 2)
    if size >= 10:
        p.rect((255, 255, 255, 70), (edge + 2, edge + 1, size - 2 * edge - 4, size * 0.28), r / 2)
        sw = max(2.0, size / 6)
        strip = (size * 0.22, size / 2 - sw / 2 + size * 0.06, size * 0.56, sw)
        p.rect(mix(color, (0, 0, 0), 0.45), (strip[0] - 1, strip[1] - 1, strip[2] + 2, strip[3] + 2), sw / 2)
        p.rect(mix(color, (255, 255, 255), 0.7), strip, sw / 2)
    if size >= 18:
        for rx in (edge + 3.5, size - edge - 3.5):
            for ry in (edge + 3.5, size - edge - 3.5):
                p.circle(mix(color, (0, 0, 0), 0.5), (rx, ry), 1.6)
                p.circle(mix(color, (255, 255, 255), 0.6), (rx - 0.4, ry - 0.4), 0.9)


class App(MultiplayerUI, ShooterUI, PulsarUI, TossUI, MoreGamesUI, TitleUI):
    def __init__(self):
        self.cfg = load_config()
        pygame.display.init()
        pygame.font.init()
        self.display = None
        self.rot = 0
        self.apply_display()
        pygame.display.set_caption(ARCADE_NAME.title())
        # everything is drawn on this canvas, then shown (maybe rotated)
        self.canvas = pygame.Surface((W, H)).convert()
        self.screen = self.canvas

        self.font_huge = pygame.font.Font(None, 110)
        self.font_big = pygame.font.Font(None, 60)
        self.font_med = pygame.font.Font(None, 38)
        self.font_small = pygame.font.Font(None, 27)
        self.font_tiny = pygame.font.Font(None, 20)
        self.overlay = pygame.Surface((W, H), pygame.SRCALPHA).convert_alpha()
        self.overlay.fill((2, 6, 18, 215))
        self.sprites = {}
        self.dim_cache = {}
        self.board_bg = None

        self.input = Input(self.cfg)
        # every scoreboard by its key: "tetris", "shooter", ... and one for every
        # other game mode ("tetris_chaos" = highscores_tetris_chaos.json, ...)
        self.boards = {key: Scores(os.path.join(BASE_DIR, name))
                       for key, name in BOARD_FILES.items()}
        self.mode_idx = {game: 0 for game in GAME_MODES}
        for game, modes in GAME_MODES.items():
            for mode, _desc in modes[1:]:
                key = self.board_key(game, mode)
                self.boards[key] = Scores(os.path.join(BASE_DIR, "highscores_%s.json" % key))
        # games made by other people (more_games/, see more_games_ui.py)
        self.init_more_games(Scores, BASE_DIR)
        # the start screen (title_ui.py): students' games, then the MORE GAMES
        # folder with the arcade's own games
        mine = [(g["title"], "sg:" + g["key"]) for g in self.sg_games
                if g["author"] in OWN_AUTHORS]
        self.games = [(g["title"], "sg:" + g["key"]) for g in self.sg_games
                      if g["author"] not in OWN_AUTHORS] + [FOLDER]
        self.folder_games = GAMES + mine
        self.sg_home = "games"            # where a more_games/ game goes back to
        self.sync = None                  # shared scoreboard (shared_scores.py)
        self.sync_timer = 1000
        if self.cfg.get("shared_scores", True):
            try:
                self.sync = ScoreSync(self.cfg.get("score_group", "ict-academie-arcade"),
                                      self.cfg.get("score_peers", []))
            except OSError as exc:
                print("Shared scores off:", exc)
        self.player_name = mp.clean_name(
            self.cfg.get("player_name") or ("ARCADE HOST" if HOST_MODE else socket.gethostname()))
        self.menus = {
            "games": Menu([name for name, _state in self.games] + [RANDOM_ITEM]),
            "folder": Menu([name for name, _state in self.folder_games] + ["BACK"]),
            "main": Menu(["SINGLE PLAYER", "MODE", "LEVEL", "MULTIPLAYER",
                          "SCOREBOARD", "BACK"]),
            "pause": Menu(["RESUME", "RESTART", "SCOREBOARD", "MAIN MENU"]),
            "gameover": Menu(["PLAY AGAIN", "SCOREBOARD", "MAIN MENU"]),
            "sh_main": Menu(["SINGLE PLAYER", "MODE", "MULTIPLAYER", "SCOREBOARD",
                             "BACK"]),
            "sh_pause": Menu(["RESUME", "RESTART", "SCOREBOARD", "MAIN MENU"]),
            "sh_over": Menu(["PLAY AGAIN", "SCOREBOARD", "MAIN MENU"]),
            "pu_main": Menu(["SINGLE PLAYER", "MODE", "MULTIPLAYER", "SCOREBOARD", "BACK"]),
            "pu_pause": Menu(["RESUME", "RESTART", "SCOREBOARD", "MAIN MENU"]),
            "pu_over": Menu(["PLAY AGAIN", "SCOREBOARD", "MAIN MENU"]),
            "st_main": Menu(["SINGLE PLAYER", "SCOREBOARD", "BACK"]),
            "st_pause": Menu(["RESUME", "RESTART", "SCOREBOARD", "MAIN MENU"]),
            "st_over": Menu(["PLAY AGAIN", "SCOREBOARD", "MAIN MENU"]),
            "sg_pause": Menu(["RESUME", "RESTART", "SCOREBOARD", "MAIN MENU"]),
            "sg_over": Menu(["PLAY AGAIN", "SCOREBOARD", "MAIN MENU"]),
            "mp": Menu(["PLAY WITHOUT HOST", "JOIN A GAME", "BACK"]),
            "host_pick": Menu([GAME_TITLES[g] for g in HOST_GAMES]),
            "mp_pause": Menu(["RESUME", "LEAVE GAME"]),
            "host_pause": Menu(["RESUME VIEW", "END THIS ROUND", "STOP HOSTING"]),
            "join": Menu(["BACK"]),
        }
        self.roll = None                  # RANDOM: the roulette running on the start screen
        self.start_level = 1
        self.game = None
        self.running = True
        self.state = "host_pick" if HOST_MODE else "games"
        self.state_age = 0
        self.das_dir = 0
        self.das_timer = 0
        self.entry = ["A"] + [" "] * (NAME_LEN - 1)
        self.cursor = 0
        self.highlight = None
        self.scores_return = "main"
        self.scores_game = "tetris"       # which scoreboard the scores screen shows
        self.scores_slide = None          # (old board key, -1 / 1, start time): swipe animation
        self.score_card = None            # see-through surface the sliding cards are drawn on
        self.entry_ctx = None             # what the name-entry screen is saving
        self.notice = ("", 0.0)

        # multiplayer
        self.host = None
        self.client = None
        self.finder = None
        self.join_hosts = []
        self.mp_game = "tetris"           # which game multiplayer is about
        self.mp_level = 1
        self.mp_menu_open = False
        self.host_menu_open = False
        self.mp_sent_dead = False
        self.last_state_send = 0.0
        self.countdown = 3.0
        self.mp_ranking = []
        self.mp_self = False              # "play without host": this Pi hosts AND plays
        self.mp_coop = False              # this round is Space Shooter CO-OP
        # arcade Pis switch to the host's Wi-Fi by themselves when it shows up
        # (never in the middle of a multiplayer game); the host Pi makes that Wi-Fi
        self.wifi = None
        if not HOST_MODE:
            self.wifi = WifiWatcher(lambda: self.host is not None or self.client is not None)
            self.wifi.start()

    # -- display
    def apply_display(self):
        rot = int(self.cfg.get("rotate", 0)) % 360
        if rot not in (0, 90, 180, 270):
            rot = 0
        self.rot = rot
        size = (W, H) if rot in (0, 180) else (H, W)
        flags = pygame.SCALED
        fullscreen = bool(self.cfg.get("fullscreen"))
        if fullscreen:
            flags |= pygame.FULLSCREEN
        # On a wide monitor the tall game leaves bars left and right: make the
        # window as wide as the monitor and draw arcade art there instead.
        self.side = 0
        if fullscreen and rot in (0, 180) and self.cfg.get("fill_sides", True):
            dw, dh = self.desktop_size()
            if dw * H > dh * W * 1.02:
                self.side = (int(round(H * dw / float(dh))) - W) // 2
                size = (W + 2 * self.side, H)
        self.__dict__.pop("_sides_key", None)
        self.display = pygame.display.set_mode(size, flags)
        pygame.mouse.set_visible(not fullscreen)

    def desktop_size(self):
        if not hasattr(self, "_desktop"):
            try:
                self._desktop = pygame.display.get_desktop_sizes()[0]
            except (AttributeError, IndexError, pygame.error):
                info = pygame.display.Info()
                self._desktop = (info.current_w, info.current_h)
        return self._desktop

    def present(self):
        if self.side:
            self.draw_sides(self.display, self.side)
        if self.rot == 0:
            self.display.blit(self.canvas, (self.side, 0))
        else:
            self.display.blit(pygame.transform.rotate(self.canvas, self.rot), (self.side, 0))
        pygame.display.flip()

    # -- state helpers
    def set_state(self, name, reset=True):
        self.state = name
        self.state_age = 0
        if name == "entry":
            self.entry_begin()
        if reset and name in self.menus:
            self.menus[name].sel = 0

    # -- game modes
    @staticmethod
    def board_key(game, mode="CLASSIC"):
        """Scoreboard name: "tetris" for the normal game, "tetris_chaos" ..."""
        return game if mode == "CLASSIC" else "%s_%s" % (game, mode.lower().replace(" ", ""))

    def board(self, key):
        return self.boards.get(key) or self.boards["tetris"]

    def mode_of(self, game):
        return GAME_MODES[game][self.mode_idx[game]][0]

    def mode_desc(self, which):
        game = MENU_GAME.get(which)
        return GAME_MODES[game][self.mode_idx[game]][1] if game else ""

    def mode_menu_input(self, which, kind, idx):
        """MODE item: LEFT / RIGHT (or B2) picks the next mode."""
        if self.menus[which].items[idx] != "MODE" or kind not in ("left", "right", "ok"):
            return False
        game = MENU_GAME[which]
        step = -1 if kind == "left" else 1
        self.mode_idx[game] = (self.mode_idx[game] + step) % len(GAME_MODES[game])
        return True

    def finish_run(self, game, g, lines, level, ret):
        """A single player run ended: name entry if it made that mode's top 10."""
        key = self.board_key(game, getattr(g, "mode", "CLASSIC"))
        scores = self.board(key)
        if scores.qualifies(g.score):
            self.entry_ctx = {"scores": scores, "score": g.score, "lines": lines,
                              "level": level, "ret": ret, "game": key}
            self.cursor = 0
            self.set_state("entry")
        else:
            self.set_state(ret)

    def say(self, text, secs=4.0):
        self.notice = (text, time.monotonic() + secs)

    def start_game(self):
        self.game = Tetris(self.start_level, mode=self.mode_of("tetris"))
        self.das_dir = 0
        self.das_timer = 0
        self.set_state("play")

    def show_scores(self, return_to, highlight=None, game="tetris"):
        self.scores_return = return_to
        self.scores_game = game
        self.scores_slide = None
        self.highlight = highlight
        self.set_state("scores")

    # -- main loop
    def run(self):
        clock = pygame.time.Clock()
        while self.running:
            dt = min(clock.tick(60), 100)
            presses = self.input.poll()
            if self.input.quit:
                break
            self.state_age += dt
            self.handle(presses)
            self.update(dt)
            self.draw()
            self.present()
        self.shutdown()

    def shutdown(self):
        if self.sync:
            self.sync.stop()
        if self.wifi:
            self.wifi.stop()
        self.stop_finder()
        self.stop_hosting()
        self.leave_client()
        pygame.quit()

    # ------------------------------------------------------------------
    # Input handling
    # ------------------------------------------------------------------
    def handle(self, presses):
        s = self.state
        if s in GUARDED_STATES and self.state_age < 700:
            return  # ignore button mashing right after a round ends
        fn = getattr(self, "handle_" + s, None)
        if fn:
            fn(presses)

    def handle_games(self, presses):
        if self.roll:
            return                        # the roulette is spinning
        r = self.menus["games"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "ok" and idx < len(self.games):
            self.open_game(self.games[idx][1])
        elif kind == "ok" and idx == len(self.games):
            self.start_roll()

    def open_game(self, state):
        """A card was picked: open the folder or the game's menu, or for a
        more_games/ game ("sg:<key>") start it right away."""
        if state == "folder":
            self.set_state("folder", reset=False)
        elif state.startswith("sg:"):
            if self.state in ("games", "folder"):
                self.sg_home = self.state         # BACK leads here again
            self.start_more_game(self.sg_entry(state[3:]))
        else:
            self.set_state(state)

    def handle_folder(self, presses):
        """MORE GAMES: the folder with the arcade's own games."""
        r = self.menus["folder"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back" or (kind == "ok" and idx == len(self.folder_games)):
            self.set_state("games", reset=False)
        elif kind == "ok":
            self.open_game(self.folder_games[idx][1])

    # -- RANDOM: the highlight spins over the game cards, slows down and
    #    stops on a random game, which then starts in single player
    def start_roll(self):
        pick = random.randrange(len(self.games))
        times, t, gap = [], 0.0, 55.0
        while t < 1300:
            times.append(t)
            t += gap
            gap *= 1.16
        n = len(times)
        steps = [(tt, (pick - (n - 1 - k)) % len(self.games)) for k, tt in enumerate(times)]
        self.roll = {"t": 0.0, "steps": steps, "pick": pick, "end": t + 450}

    def update_roll(self, dt):
        roll = self.roll
        roll["t"] += dt
        for tt, idx in roll["steps"]:
            if tt <= roll["t"]:
                self.menus["games"].sel = idx
        if roll["t"] >= roll["end"]:
            self.roll = None
            name, state = self.games[roll["pick"]]
            self.menus["games"].sel = roll["pick"]
            if state == "folder":                 # the folder: one of its games
                self.sg_home = "folder"
                name, state = random.choice(self.folder_games)
            if state.startswith("sg:"):
                self.open_game(state)
                return
            self.set_state(state)                 # BACK from the game leads to its menu
            getattr(self, GAME_STARTS[state])()

    def handle_main(self, presses):
        r = self.menus["main"].handle(presses)
        if not r:
            return
        kind, idx = r
        if self.mode_menu_input("main", kind, idx):
            return
        if idx > 1:
            idx -= 1                      # (item 1 is MODE)
        if kind == "back":
            self.set_state("folder", reset=False)
        elif kind == "ok":
            if idx == 0:
                self.start_game()
            elif idx == 2:
                self.mp_game = "tetris"
                self.set_state("mp")
            elif idx == 3:
                self.show_scores("main", game=self.board_key("tetris", self.mode_of("tetris")))
            elif idx == 4:
                self.set_state("folder", reset=False)
        elif kind in ("left", "right"):
            if idx == 1:
                step = -1 if kind == "left" else 1
                self.start_level = max(1, min(MAX_START_LEVEL, self.start_level + step))

    # -- piece control shared by single player and multiplayer
    def piece_input(self, presses):
        """Apply this frame's presses. Returns True if BUTTON1 was pressed."""
        g = self.game
        for a in presses:
            if a == "button1":
                return True
            if a == "button2":
                g.rotate()
            elif a == "left":
                g.move(-1)
                self.das_dir = -1
                self.das_timer = DAS_RATE - DAS_DELAY
            elif a == "right":
                g.move(1)
                self.das_dir = 1
                self.das_timer = DAS_RATE - DAS_DELAY
        return False

    def update_piece(self, dt, enabled):
        g = self.game
        held = self.input.held
        if enabled:
            if self.das_dir == -1 and "left" not in held:
                self.das_dir = 0
            if self.das_dir == 1 and "right" not in held:
                self.das_dir = 0
            if self.das_dir == 0:
                if "left" in held and "right" not in held:
                    self.das_dir, self.das_timer = -1, DAS_RATE - DAS_DELAY
                elif "right" in held and "left" not in held:
                    self.das_dir, self.das_timer = 1, DAS_RATE - DAS_DELAY
            if self.das_dir:
                self.das_timer += dt
                while self.das_timer >= DAS_RATE:
                    self.das_timer -= DAS_RATE
                    g.move(self.das_dir)
        else:
            self.das_dir = 0
        g.update(dt, enabled and "down" in held)

    # -- the pause and game over menus, the same in every game
    def pause_menu(self, presses, menu, play, restart, board, home, reset=True):
        """RESUME / RESTART / SCOREBOARD / MAIN MENU. play = the state to go
        back to, restart() = a new round, board = the scoreboard key, home =
        the game's own menu."""
        r = self.menus[menu].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back" or (kind == "ok" and idx == 0):
            self.set_state(play)
        elif kind == "ok" and idx == 1:
            restart()
        elif kind == "ok" and idx == 2:
            self.show_scores(menu, game=board)
        elif kind == "ok" and idx == 3:
            self.set_state(home, reset=reset)

    def over_menu(self, presses, menu, restart, board, home, reset=True):
        """PLAY AGAIN / SCOREBOARD / MAIN MENU (B1 = MAIN MENU too)."""
        r = self.menus[menu].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "ok" and idx == 0:
            restart()
        elif kind == "ok" and idx == 1:
            self.show_scores(menu, game=board)
        elif kind == "back" or (kind == "ok" and idx == 2):
            self.set_state(home, reset=reset)

    # -- single player
    def handle_play(self, presses):
        if self.piece_input(presses):
            self.set_state("pause")

    def handle_pause(self, presses):
        self.pause_menu(presses, "pause", "play",
                        self.start_game, self.board_key("tetris", self.game.mode), "main")

    def handle_gameover(self, presses):
        self.over_menu(presses, "gameover", self.start_game,
                       self.board_key("tetris", self.game.mode), "main")

    def handle_scores(self, presses):
        if any(a in ("button1", "button2") for a in presses):
            self.set_state(self.scores_return, reset=False)
            return
        step = ("right" in presses) - ("left" in presses)
        modes = self.score_modes(self.scores_game)
        if step and len(modes) > 1:             # LEFT / RIGHT: the other modes' boards
            keys = [k for _m, k in modes]
            idx = keys.index(self.scores_game) if self.scores_game in keys else 0
            self.scores_slide = (self.scores_game, step, time.monotonic())
            self.scores_game = keys[(idx + step) % len(keys)]

    def score_modes(self, key):
        """[(mode, board key)] of every mode of the game that board `key` is of
        (one item for a game without modes)."""
        extra = self.sg_of_key(key)
        if extra:
            return [(m, self.sg_mode_key(extra, m)) for m in extra["modes"] or [""]]
        base = key.split("_")[0]
        if base in GAME_MODES:
            return [(m, self.board_key(base, m)) for m, _d in GAME_MODES[base]]
        return [("", key)]

    def sg_of_key(self, key):
        """The more_games/ game a board key belongs to (None for the arcade's games)."""
        return next((g for g in self.sg_games
                     if key == g["key"] or key.startswith(g["key"] + "_")), None)

    def entry_begin(self):
        """Name keyboard opens: keep the last name, cursor on OK if there is one."""
        self.name_text = getattr(self, "name_text", "")
        if self.name_text:
            self.key_pos = (len(KEY_ROWS), 2)          # the OK key
        else:
            self.key_pos = (1, 0)                      # the Q key

    def entry_key(self, pos=None):
        """What the key at (row, col) does: a letter, "SPACE", "DEL" or "OK"."""
        r, c = pos or self.key_pos
        if r < len(KEY_ROWS):
            return KEY_ROWS[r][c]
        return KEY_ACTIONS[c]

    def handle_entry(self, presses):
        rows = len(KEY_ROWS) + 1
        for a in presses:
            r, c = self.key_pos
            if a in ("up", "down"):
                # the rows are not straight above each other (QWERTY): go to
                # the key in the next row that is closest to this one
                x = self.key_rect(r, c).centerx
                r = (r + (1 if a == "down" else -1)) % rows
                width = len(KEY_ACTIONS) if r == len(KEY_ROWS) else len(KEY_ROWS[r])
                c = min(range(width), key=lambda k: (abs(self.key_rect(r, k).centerx - x), -k))
                self.key_pos = (r, c)
            elif a in ("left", "right"):
                width = len(KEY_ACTIONS) if r == len(KEY_ROWS) else len(KEY_ROWS[r])
                self.key_pos = (r, (c + (1 if a == "right" else -1)) % width)
            elif a == "button1":                       # B1 = rub out the last letter
                self.name_text = self.name_text[:-1]
            elif a == "button2":
                key = self.entry_key()
                if key == "DEL":
                    self.name_text = self.name_text[:-1]
                elif key == "OK":
                    self.save_entry()
                    return
                elif len(self.name_text) < NAME_LEN:
                    ch = " " if key == "SPACE" else key
                    if not (ch == " " and (not self.name_text or self.name_text.endswith(" "))):
                        self.name_text += ch
                    if len(self.name_text) >= NAME_LEN:     # full: jump to OK
                        self.key_pos = (len(KEY_ROWS), 2)
                else:
                    self.say("NAME IS FULL - PRESS OK", 2.0)

    def save_entry(self):
        name = " ".join(self.name_text.split())
        if not name:
            self.say("TYPE A NAME FIRST", 2.5)
            return
        if not is_allowed(name):
            self.say("THAT NAME IS NOT ALLOWED", 3.0)
            return
        self.name_text = name
        ctx = self.entry_ctx
        hl = ctx["scores"].add(name, ctx["score"], ctx["lines"], ctx["level"])
        self.sync_timer = 0            # tell the other Pis right away
        self.show_scores(ctx["ret"], highlight=hl, game=ctx["game"])

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def sync_scores(self, dt):
        """Shared scoreboard: take in other Pis' scores, send ours now and then."""
        if not self.sync:
            return
        for boards in self.sync.poll():
            for key, board in self.boards.items():
                board.merge(boards.get(key))
        self.sync_timer -= dt
        if self.sync_timer <= 0:
            self.sync_timer = 5000
            self.sync.send({key: b.entries for key, b in self.boards.items() if b.entries})

    def update(self, dt):
        self.sync_scores(dt)
        if self.client is not None:
            self.pump_client()
        if self.host is not None:
            self.host.poll()
            if self.state == "host_watch" and self.host.phase == "results":
                self.host_menu_open = False
                self.set_state("host_results")

        fn = getattr(self, "update_" + self.state, None)
        if fn:
            fn(dt)

    def update_games(self, dt):
        if self.roll:
            self.update_roll(dt)

    def update_play(self, dt):
        g = self.game
        self.update_piece(dt, True)
        if g.game_over:
            self.finish_run("tetris", g, g.lines, g.level, "gameover")

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------
    def text(self, s, font, color, pos, anchor="topleft"):
        img = font.render(s, True, color)
        self.screen.blit(img, img.get_rect(**{anchor: pos}))

    def sprite(self, color, size):
        """One Tetris block: a glossy rounded tile in the piece colour with a
        glowing light strip (smooth: painted big by sprite_kit, then cached)."""
        key = (color, size)
        spr = self.sprites.get(key)
        if spr is None:
            spr = pygame.Surface((size, size), pygame.SRCALPHA)
            spr.blit(kit.sprite(("tetris_block", color, size), size, size,
                                lambda p: paint_block(p, color, size), pad=0), (0, 0))
            self.sprites[key] = spr.convert_alpha()
        return self.sprites[key]

    def ghost_cell(self, color):
        """Where the piece will land: a see-through tile with a bright edge."""
        key = ("ghost", color)
        spr = self.sprites.get(key)
        if spr is None:
            spr = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
            pygame.draw.rect(spr, color + (45,), (2, 2, CELL - 4, CELL - 4), border_radius=5)
            pygame.draw.rect(spr, color + (200,), (2, 2, CELL - 4, CELL - 4), 2, border_radius=5)
            spr = self.sprites[key] = spr.convert_alpha()
        return spr

    def dim(self, w, h, x, y):
        key = (w, h)
        surf = self.dim_cache.get(key)
        if surf is None:
            surf = pygame.Surface((w, h), pygame.SRCALPHA).convert_alpha()
            surf.fill((0, 0, 0, 165))
            self.dim_cache[key] = surf
        self.screen.blit(surf, (x, y))

    def get_board_bg(self):
        if self.board_bg is None:
            bg = pygame.Surface((COLS * CELL, ROWS * CELL)).convert()
            h = ROWS * CELL
            for y in range(h):                       # deep blue glass, a bit lighter low down
                f = y / h
                bg.fill((int(7 + 7 * f), int(8 + 8 * f), int(16 + 18 * f)), (0, y, COLS * CELL, 1))
            for c in range(1, COLS):
                pygame.draw.line(bg, (24, 28, 48), (c * CELL, 0), (c * CELL, h))
            for r in range(1, ROWS):
                pygame.draw.line(bg, (24, 28, 48), (0, r * CELL), (COLS * CELL, r * CELL))
            for c in range(1, COLS):                 # small bright dots where lines cross
                for r in range(1, ROWS):
                    bg.set_at((c * CELL, r * CELL), (60, 70, 110))
            self.board_bg = bg
        return self.board_bg

    def draw_board(self, g):
        self.screen.blit(self.get_board_bg(), (BOARD_X, BOARD_Y))
        for r in range(ROWS):
            row = g.grid[r]
            for c in range(COLS):
                kind = row[c]
                if kind:
                    self.screen.blit(self.sprite(COLORS[kind], CELL),
                                     (BOARD_X + c * CELL, BOARD_Y + r * CELL))
        if not g.game_over:
            gy = g.ghost_y()
            col = COLORS[g.kind]
            ghost = self.ghost_cell(col)
            for gx, cy in g.cells(y=gy):
                if cy >= 0:
                    self.screen.blit(ghost, (BOARD_X + gx * CELL, BOARD_Y + cy * CELL))
            spr = self.sprite(col, CELL)
            for gx, cy in g.cells():
                if cy >= 0:
                    self.screen.blit(spr, (BOARD_X + gx * CELL, BOARD_Y + cy * CELL))
                    lights.glow(self.screen, BOARD_X + gx * CELL + CELL // 2,
                                BOARD_Y + cy * CELL + CELL // 2, CELL, col, 0.22)
        self.draw_board_fx(g)
        frame = pygame.Rect(BOARD_X, BOARD_Y, COLS * CELL, ROWS * CELL)
        self.draw_neon_frame(frame.inflate(6, 6), 3, 4)

    def draw_board_fx(self, g):
        """Light effects on the Tetris board: a piece that lands lights up,
        full rows flash white and burst into sparks, LEVEL UP shows."""
        now = time.monotonic()
        fxs = self.__dict__.setdefault("_board_fx", [])
        for kind, cells, piece in g.events:
            fxs.append((kind, cells, COLORS.get(piece, WHITE), now))
        g.events = []
        last = self.__dict__.get("_fx_level")
        if last and last[0] is g and g.level > last[1]:
            fxs.append(("level", g.level, GOLD, now))
        self.__dict__["_fx_level"] = (g, g.level)
        keep = []
        for kind, data, col, start in fxs:
            age = now - start
            if kind == "lock" and age < 0.22:
                f = age / 0.22
                for gx, gy in data:
                    lights.glow(self.screen, BOARD_X + gx * CELL + CELL // 2,
                                BOARD_Y + gy * CELL + CELL // 2, CELL * 1.2, WHITE, 0.6 * (1 - f))
                keep.append((kind, data, col, start))
            elif kind == "clear" and age < 0.6:
                f = age / 0.6
                for r in data:
                    row = pygame.Rect(BOARD_X, BOARD_Y + r * CELL, COLS * CELL, CELL)
                    lights.bar_glow(self.screen, row.inflate(-4, -CELL // 2), WHITE, 16,
                                    max(0.0, 1 - f * 1.6))
                    for c in range(0, COLS, 2):
                        lights.sparks(self.screen, row.x + c * CELL + CELL, row.centery, f, col,
                                      4, 70 + 15 * len(data), seed=r * 31 + c, size=3, up=90)
                keep.append((kind, data, col, start))
            elif kind == "level" and age < 1.4:
                f = age / 1.4
                img = self.neon_title("LEVEL %d" % data, (255, 170, 40), 64)
                self.screen.blit(img, img.get_rect(center=(W // 2, BOARD_Y + 420 - 60 * f)))
                keep.append((kind, data, col, start))
        fxs[:] = keep

    def menu_label(self, i, item):
        if item == "MODE" and self.state in MENU_GAME:
            return "MODE  <  %s  >" % self.mode_of(MENU_GAME[self.state])
        if self.state in ("main", "sh_main"):
            if item == "LEVEL":
                return "LEVEL  <  %d  >" % self.start_level
        return item

    def draw_menu(self, menu, title=None, lines=(), top=300, step=68):
        cx = W // 2
        t = time.monotonic()
        if title:
            glow = (255, 60, 90) if title in ("GAME OVER", "YOU ARE OUT!") else NEON_PINK
            img = self.neon_title(title, glow)
            self.screen.blit(img, img.get_rect(center=(cx, 105)))
        for i, line in enumerate(lines):
            self.text(line, self.font_med if i == 0 else self.font_small,
                      GOLD if i == 0 else (190, 180, 230), (cx, 168 + i * 34), "center")
        m = self._menu_assets()
        self.draw_button_panel(top, len(menu.items), step,
                               (255, 70, 90) if title in ("GAME OVER", "YOU ARE OUT!") else NEON_CYAN)
        for i, item in enumerate(menu.items):
            self.draw_menu_button(self.menu_label(i, item), i == menu.sel,
                                  top + i * step, t, m)
        self.text("UP / DOWN : CHOOSE     B2 : OK", self.font_tiny, (200, 190, 240),
                  (cx, H - 22), "center")

    def draw_notice(self):
        text, until = self.notice
        if text and time.monotonic() < until:
            img = self.font_small.render(text, True, (255, 110, 120))
            box = img.get_rect(center=(W // 2, H - 80)).inflate(36, 20)
            self.draw_glass(box, 12, RED)
            self.screen.blit(img, img.get_rect(center=box.center))

    # ------------------------------------------------------------------
    # Drawing screens
    # ------------------------------------------------------------------
    def draw(self):
        fn = getattr(self, "draw_" + self.state, None)
        if self.state in OWN_BACKGROUND:
            pass                            # these paint the whole screen themselves
        else:
            self.draw_backdrop(grid=self.state not in GAME_VIEWS)
        if fn:
            fn()
        self.draw_notice()

    def draw_main(self):
        self.draw_game_menu("main", self.menus["main"], top=345)

    def draw_play(self, extra=None):
        g = self.game
        self.draw_board(g)
        # next piece
        self.draw_glass(pygame.Rect(8, 4, W - 16, 128))
        self.text("NEXT", self.font_small, HUD_LABEL, (20, 12))
        box = pygame.Rect(20, 36, 124, 88)
        pygame.draw.rect(self.screen, (8, 8, 14), box, border_radius=8)
        pygame.draw.rect(self.screen, (75, 60, 130), box, 2, border_radius=8)
        cells = g.next_rots[0]
        minx = min(c[0] for c in cells)
        maxx = max(c[0] for c in cells)
        miny = min(c[1] for c in cells)
        maxy = max(c[1] for c in cells)
        cs = 24
        ox = box.centerx - ((maxx - minx + 1) * cs) // 2
        oy = box.centery - ((maxy - miny + 1) * cs) // 2
        spr = self.sprite(COLORS[g.next_kind], cs)
        for cx_, cy_ in cells:
            self.screen.blit(spr, (ox + (cx_ - minx) * cs, oy + (cy_ - miny) * cs))
        # stats
        self.text("SCORE", self.font_small, HUD_LABEL, (175, 12))
        self.text(str(g.score), self.font_med, GOLD, (175, 36))
        self.text("LEVEL", self.font_small, HUD_LABEL, (175, 78))
        self.text(str(g.level), self.font_med, WHITE, (175, 100))
        self.text("LINES", self.font_small, HUD_LABEL, (295, 78))
        self.text(str(g.lines), self.font_med, WHITE, (295, 100))
        if extra:
            label, value = extra
        else:
            label, value = "BEST", str(self.board(self.board_key("tetris", g.mode)).best())
        self.text(label, self.font_small, HUD_LABEL, (410, 78))
        self.text(value, self.font_med, WHITE, (410, 100))
        # incoming garbage bar (multiplayer)
        if g.pending_garbage:
            n = min(ROWS, len(g.pending_garbage))
            pygame.draw.rect(self.screen, RED,
                             (BOARD_X - 20, BOARD_Y + (ROWS - n) * CELL, 12, n * CELL))

    def draw_pause(self):
        self.draw_play()
        self.screen.blit(self.overlay, (0, 0))
        self.draw_menu(self.menus["pause"], "PAUSED", top=290)

    def draw_gameover(self):
        self.draw_play()
        self.screen.blit(self.overlay, (0, 0))
        self.draw_menu(self.menus["gameover"], "GAME OVER",
                       lines=["SCORE  %d" % self.game.score], top=330)

    SLIDE_TIME = 0.32                   # seconds a scoreboard swipe takes

    def draw_scores(self):
        cx = W // 2
        key = self.scores_game
        img = self.neon_title("SCOREBOARD", (255, 170, 40), color=(255, 240, 200))
        self.screen.blit(img, img.get_rect(center=(cx, 62)))
        modes = self.score_modes(key)
        keys = [k for _m, k in modes]
        idx = keys.index(key) if key in keys else 0
        slide = self.scores_slide
        p = 1.0
        if slide:
            p = min(1.0, (time.monotonic() - slide[2]) / self.SLIDE_TIME)
            if p >= 1.0:
                self.scores_slide = slide = None
        if slide:
            # swipe: the old card slides out to one side, the new one comes in from the other
            ease = 1 - (1 - p) ** 3
            old, step = slide[0], slide[1]
            if self.score_card is None:
                self.score_card = pygame.Surface((W, H), pygame.SRCALPHA).convert_alpha()
            screen = self.screen
            try:
                for k, x in ((old, -step * W * ease), (key, step * W * (1 - ease))):
                    self.score_card.fill((0, 0, 0, 0))
                    self.screen = self.score_card
                    self.draw_score_card(k, len(modes) > 1)
                    screen.blit(self.score_card, (int(x), 0))
            finally:
                self.screen = screen
        else:
            self.draw_score_card(key, len(modes) > 1)
        if len(modes) > 1:
            self.draw_mode_dots(modes, idx)
            self.text("LEFT / RIGHT : OTHER MODES     B1 / B2 : BACK", self.font_tiny,
                      (200, 190, 240), (cx, H - 22), "center")
        else:
            self.text("B1 / B2 : BACK", self.font_tiny, (200, 190, 240), (cx, H - 22), "center")

    def draw_mode_dots(self, modes, idx):
        """Arrows beside the game's name and a dot for every mode under the board."""
        cx = W // 2
        t = time.monotonic()
        nudge = int(3 * math.sin(t * 5))
        for side in (-1, 1):                    # < and > next to the title line
            x = cx + side * (W // 2 - 26 - nudge)
            pygame.draw.polygon(self.screen, GOLD, [(x + side * 9, 112), (x - side * 7, 101),
                                                    (x - side * 7, 123)])
        y = 800
        gap = 30
        for i, (mode, _k) in enumerate(modes):
            x = cx + int((i - (len(modes) - 1) / 2.0) * gap)
            if i == idx:
                pygame.draw.circle(self.screen, GOLD, (x, y), 9)
                pygame.draw.circle(self.screen, WHITE, (x, y), 9, 2)
            else:
                pygame.draw.circle(self.screen, (110, 100, 160), (x, y), 6)
        name = modes[idx][0] or "CLASSIC"
        self.text("%s   %d / %d" % (name, idx + 1, len(modes)), self.font_small, NEON_CYAN,
                  (cx, y + 30), "center")
        # the modes before and after, small, so you know where LEFT / RIGHT goes
        if len(modes) > 2 or idx > 0:
            self.text("< " + (modes[idx - 1][0] or "CLASSIC"), self.font_tiny, (150, 140, 200),
                      (34, y + 30), "midleft")
        if len(modes) > 2 or idx < len(modes) - 1:
            self.text((modes[(idx + 1) % len(modes)][0] or "CLASSIC") + " >", self.font_tiny,
                      (150, 140, 200), (W - 34, y + 30), "midright")

    def draw_score_card(self, key, show_mode=False):
        """One game mode's top 10 (the part of the scoreboard that swipes)."""
        cx = W // 2
        base = key.split("_")[0]
        shooter = base == "shooter"
        scores = self.board(key)
        mode = next((m for m, _d in GAME_MODES.get(base, [])
                     if self.board_key(base, m) == key), "CLASSIC")
        extra = self.sg_of_key(key)
        if extra:                                       # a more_games/ game, maybe a mode
            mode = next((m for m in extra["modes"] if self.sg_mode_key(extra, m) == key),
                        "CLASSIC")
        title = extra["title"] if extra else GAME_TITLES.get(base, "TETRIS")
        self.text(title + ("  -  " + mode if show_mode else ""),
                  self.font_small, NEON_CYAN,
                  (cx, 112), "center")
        self.text("NAME", self.font_small, HUD_LABEL, (100, 140))
        self.text("SCORE", self.font_small, HUD_LABEL, (380, 140), "topright")
        self.text("" if extra else "KILLS" if shooter else "POINTS" if base == "pulsar" else
                  "METRES" if base == "toss" else "LINES",
                  self.font_small, HUD_LABEL,
                  (500, 140), "topright")
        if not scores.entries:
            self.draw_glass(pygame.Rect(40, 360, W - 80, 90))
            self.text("NO SCORES YET", self.font_med, WHITE, (cx, 405), "center")
        for i, e in enumerate(scores.entries):
            y = 195 + i * 60
            row = pygame.Rect(24, y - 26, W - 48, 52)
            mine = self.highlight is not None and e["id"] == self.highlight
            self.draw_glass(row, 12, None if mine else (55, 45, 100))
            if mine:
                self.draw_neon_frame(row, 3, 12)
            if i < 3:                                   # medals for the top 3
                pygame.draw.circle(self.screen, MEDALS[i], (58, y), 17)
                pygame.draw.circle(self.screen, (255, 255, 255), (58, y), 17, 2)
                self.text(str(i + 1), self.font_small, (40, 20, 40), (58, y + 1), "center")
            else:
                self.text(str(i + 1), self.font_med, (160, 150, 200), (58, y), "center")
            col = MEDALS[i] if i < 3 else WHITE
            self.text(e["name"], self.font_med if len(e["name"]) <= 6 else self.font_small,
                      col, (100, y), "midleft")
            self.text(str(e["score"]), self.font_med, col, (380, y), "midright")
            if not extra:
                self.text(str(e["lines"]), self.font_med, (190, 180, 230), (500, y), "midright")

    def key_rect(self, r, c):
        """Where key (row, col) of the name keyboard is on the screen."""
        kw, kh, gap = 47, 62, 5
        left = (W - (10 * kw + 9 * gap)) // 2
        top = 400
        if r < len(KEY_ROWS):
            x = left + int((c + KEY_SHIFT[r]) * (kw + gap))
            return pygame.Rect(x, top + r * (kh + gap), kw, kh)
        # bottom row: a wide SPACE, then DEL and OK
        widths = (4 * kw + 3 * gap, 3 * kw + 2 * gap, 3 * kw + 2 * gap)
        x = left + sum(widths[:c]) + c * gap
        return pygame.Rect(x, top + r * (kh + gap) + 12, widths[c], kh)

    def draw_entry(self):
        cx = W // 2
        t = time.monotonic()
        img = self.neon_title("NEW HIGH SCORE!", (255, 170, 40), 62, (255, 240, 200))
        self.screen.blit(img, img.get_rect(center=(cx, 140 + int(4 * math.sin(t * 2)))))
        self.draw_sparkles(t, 260)
        self.text("SCORE  %d" % self.entry_ctx["score"], self.font_big, GOLD,
                  (cx, 222), "center")
        self.text(self.entry_ctx.get("prompt", "ENTER YOUR NAME"), self.font_small, NEON_CYAN,
                  (cx, 278), "center")
        self.screen.blit(menu_art.panel(W - 8, 462, (255, 170, 40)), (4, 300))
        # the name so far: one slot per letter, a blinking line where the next one goes
        name = self.name_text
        step = 44
        for i in range(NAME_LEN):
            x = cx + int((i - (NAME_LEN - 1) / 2.0) * step)
            slot = pygame.Rect(0, 0, 38, 54)
            slot.center = (x, 338)
            nxt = i == len(name)
            self.draw_glass(slot, 8, None if nxt else (75, 60, 130))
            if i < len(name) and name[i] != " ":
                self.text(name[i], self.font_med, WHITE, (x, 340), "center")
            elif nxt and int(t * 3) % 2 == 0:
                pygame.draw.line(self.screen, GOLD, (x - 10, 356), (x + 10, 356), 3)
        # the keyboard (QWERTY, like a real one)
        bob = int(2 * math.sin(t * 6))
        for r in range(len(KEY_ROWS) + 1):
            last = r == len(KEY_ROWS)
            keys = KEY_ACTIONS if last else KEY_ROWS[r]
            for c, key in enumerate(keys):
                rect = self.key_rect(r, c)
                sel = (r, c) == self.key_pos
                if sel:
                    rect = rect.inflate(4 + bob, 4 + bob)
                self.draw_glass(rect, 10, None if sel else (75, 60, 130))
                if sel:
                    self.draw_neon_frame(rect, 3, 10)
                col = GOLD if sel else (WHITE if not last else (NEON_CYAN if key != "OK" else (120, 255, 150)))
                label = {"SPACE": "SPACE", "DEL": "< DEL", "OK": "OK"}.get(key, key)
                self.text(label, self.font_med, col, rect.center, "center")
        self.text("STICK : PICK     B2 : TYPE     B1 : RUB OUT", self.font_tiny, (200, 190, 240),
                  (cx, H - 40), "center")


def main():
    app = App()
    try:
        app.run()
    except KeyboardInterrupt:
        app.shutdown()
    sys.exit(0)


if __name__ == "__main__":
    main()
