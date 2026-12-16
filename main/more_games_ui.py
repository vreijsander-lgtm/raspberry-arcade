"""
MORE GAMES: games made by other people, found automatically.

Every folder in picade/more_games/ that has a game.py in it gets its own
card on the start screen, with the name of whoever made it (games by the
arcade's own makers go in the MORE GAMES folder, see OWN_AUTHORS in main.py) (see more_games/README.md for how to
make one). Nothing has to be changed in the arcade itself: push the folder to
GitHub, and the Pis pick it up the next time they start.

An added game can never crash the whole arcade: if it breaks (while loading,
playing or drawing) the arcade shows what went wrong and goes back to the
start screen.

This is a mixin like the other *_ui files: main.py's App inherits from it.
"""
import importlib.util
import os
import re
import sys
import traceback

import pygame

from common import W, H, WHITE, GOLD, RED

GAMES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "more_games")
BUTTONS = ("up", "down", "left", "right", "button1", "button2")


def _clean(text, n):
    """Upper case, printable, at most n characters (for titles and names)."""
    text = " ".join(str(text).split()).upper()
    return text[:n]


def find_more_games():
    """[{folder, key, title, author, about, path}] of every more_games/*/game.py.
    Only reads the files - nothing is run yet (that happens when it's picked)."""
    found = []
    if not os.path.isdir(GAMES_DIR):
        return found
    for folder in sorted(os.listdir(GAMES_DIR), key=str.lower):
        path = os.path.join(GAMES_DIR, folder, "game.py")
        if folder.startswith((".", "_")) or not os.path.isfile(path):
            continue
        info = {"TITLE": folder.replace("_", " "), "AUTHOR": "", "DESCRIPTION": "",
                "SCORE_NAME": "POINTS", "MODES": ""}
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    # TITLE = "..." lines at the top of game.py
                    m = re.match(r'\s*(TITLE|AUTHOR|DESCRIPTION|SCORE_NAME|MODES)\s*=\s*["\'](.*)["\']\s*$',
                                 line)
                    if m:
                        info[m.group(1)] = m.group(2)
        except (OSError, UnicodeDecodeError):
            continue
        slug = re.sub(r"[^a-z0-9]", "", folder.lower()) or "game"
        while "sg-" + slug in [g["key"] for g in found]:      # two folders, same name
            slug += "x"
        found.append({"folder": folder, "key": "sg-" + slug, "path": path,
                      "title": _clean(info["TITLE"], 18) or "NO NAME",
                      "author": _clean(info["AUTHOR"], 24),
                      "about": _clean(info["DESCRIPTION"], 44),
                      "score_name": _clean(info["SCORE_NAME"], 8) or "POINTS",
                      # optional MODES = "NORMAL: THE NORMAL GAME, TURBO: FASTER": the first
                      # is the normal game, every other mode gets its own top 10 (see
                      # sg_board_key). A game with modes gets a menu like Tetris (sg_menu).
                      "modes": [m for m in (_clean(x.split(":")[0], 12)
                                            for x in info["MODES"].split(",")) if m][:8],
                      "mode_about": {_clean(x.split(":")[0], 12): _clean(x.split(":", 1)[1], 44)
                                     for x in info["MODES"].split(",") if ":" in x}})
    return found


class MoreGamesUI:
    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    def init_more_games(self, scores_cls, base_dir):
        """Called once by App.__init__: find the games, give each a scoreboard."""
        self.sg_games = find_more_games()
        self.sg_sel = 0
        self.sg_cur = None              # the entry of the game being played
        self.sg_obj = None              # the game's Game object
        self.sg_error = None            # (title, last lines of the error)
        self.sg_last_mode = {}          # key -> the mode last played (for PLAY AGAIN)
        for g in self.sg_games:
            for key in [g["key"]] + [self.sg_mode_key(g, m) for m in g["modes"][1:]]:
                self.mode_boards[key] = scores_cls(
                    os.path.join(base_dir, "highscores_%s.json" % key))
        print("More games found:", len(self.sg_games))

    @staticmethod
    def sg_mode_key(entry, mode):
        """Scoreboard of a mode: "sg-coreguard" for the first one, "sg-coreguard_turbo" ..."""
        if not entry["modes"] or mode not in entry["modes"][1:]:
            return entry["key"]
        return "%s_%s" % (entry["key"], re.sub(r"[^a-z0-9]", "", mode.lower()))

    def sg_mode(self):
        """The mode the game being played says it is in (its self.mode), or None."""
        try:
            mode = getattr(self.sg_obj, "mode", None)
        except Exception:
            return None
        return mode.strip().upper() if isinstance(mode, str) else None

    def sg_board_key(self):
        return self.sg_mode_key(self.sg_cur, self.sg_mode())

    def sg_remember_mode(self):
        if self.sg_obj is not None and self.sg_cur is not None and self.sg_mode():
            self.sg_last_mode[self.sg_cur["key"]] = self.sg_mode()

    def sg_fail(self, where):
        """Something in an added game broke: show it, never crash."""
        tb = traceback.format_exc()
        print("Game '%s' broke while %s:\n%s" % (
            self.sg_cur["folder"] if self.sg_cur else "?", where, tb))
        lines = [ln for ln in tb.strip().splitlines() if ln.strip(" ~^")][-4:]
        self.sg_error = ("BROKE WHILE " + where.upper(), lines)
        self.sg_obj = None
        self.set_state("sg_error")

    def sg_load(self, entry):
        """Run the game's game.py (fresh every time) and make its Game."""
        folder = os.path.dirname(entry["path"])
        name = "more_game_" + re.sub(r"\W", "_", entry["folder"])
        sys.path.insert(0, folder)              # so it can import its own helper files
        try:
            spec = importlib.util.spec_from_file_location(name, entry["path"])
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module.Game()
        finally:
            if folder in sys.path:
                sys.path.remove(folder)

    # ------------------------------------------------------------------
    # The menu of a game with modes (like Tetris): SINGLE PLAYER, MODE, ...
    # ------------------------------------------------------------------
    def open_sg_menu(self, entry):
        self.sg_cur = entry
        self.sg_obj = None
        self.set_state("sg_menu")

    def sg_menu_mode(self):
        """The mode picked in the menu (the one played last time, or the first)."""
        modes = self.sg_cur["modes"]
        mode = self.sg_last_mode.get(self.sg_cur["key"])
        return mode if mode in modes else modes[0]

    def sg_main_menu(self):
        """Where MAIN MENU goes: the game's own menu if it has one."""
        if self.sg_cur and self.sg_cur["modes"]:
            self.open_sg_menu(self.sg_cur)
        else:
            self.set_state(self.sg_home, reset=False)

    def handle_sg_menu(self, presses):
        r = self.menus["sg_menu"].handle(presses)
        if not r:
            return
        kind, idx = r
        item = self.menus["sg_menu"].items[idx]
        if item == "MODE" and kind in ("left", "right", "ok"):
            modes = self.sg_cur["modes"]
            step = -1 if kind == "left" else 1
            new = modes[(modes.index(self.sg_menu_mode()) + step) % len(modes)]
            self.sg_last_mode[self.sg_cur["key"]] = new
        elif kind == "back" or (kind == "ok" and item == "BACK"):
            self.set_state(self.sg_home, reset=False)
        elif kind == "ok" and item == "SINGLE PLAYER":
            self.start_more_game(self.sg_cur)
        elif kind == "ok" and item == "SCOREBOARD":
            self.show_scores("sg_menu", game=self.sg_mode_key(self.sg_cur, self.sg_menu_mode()))

    def draw_sg_menu(self):
        self.draw_game_menu("sg_menu", self.menus["sg_menu"], top=375)

    def sg_menu_label(self, item):
        if item == "MODE":
            return "MODE  <  %s  >" % self.sg_menu_mode()
        return item

    def sg_mode_desc(self):
        return self.sg_cur["mode_about"].get(self.sg_menu_mode(), "") if self.sg_cur else ""

    def start_more_game(self, entry=None):
        if entry is None:
            entry = self.sg_games[self.sg_sel]
        if entry is None:
            return
        if entry is self.sg_cur:
            self.sg_remember_mode()             # RESTART / PLAY AGAIN: keep the mode
        self.sg_cur = entry
        try:
            self.sg_obj = self.sg_load(entry)
            last = self.sg_last_mode.get(entry["key"])
            if last and hasattr(self.sg_obj, "mode"):
                self.sg_obj.mode = last           # start in the mode played last time
        except Exception:
            self.sg_fail("loading")
            return
        self.set_state("sg_play")

    def sg_entry(self, key):
        """The more_games/ game with this key (from its start screen card)."""
        for i, g in enumerate(self.sg_games):
            if g["key"] == key:
                self.sg_sel = i
                return g
        return None

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------
    def handle_sg_play(self, presses):
        if "button1" in presses:                # BUTTON1 = menu (like the other games)
            self.set_state("sg_pause")
            return
        self.sg_presses = presses

    def handle_sg_pause(self, presses):
        r = self.menus["sg_pause"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back" or (kind == "ok" and idx == 0):
            self.set_state("sg_play")
        elif kind == "ok" and idx == 1:
            self.start_more_game(self.sg_cur)
        elif kind == "ok" and idx == 2:
            self.show_scores("sg_pause", game=self.sg_board_key())
        elif kind == "ok" and idx == 3:
            self.sg_main_menu()

    def handle_sg_over(self, presses):
        r = self.menus["sg_over"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "ok" and idx == 0:
            self.start_more_game(self.sg_cur)
        elif kind == "ok" and idx == 1:
            self.show_scores("sg_over", game=self.sg_board_key())
        elif kind == "back" or (kind == "ok" and idx == 2):
            self.sg_main_menu()

    def handle_sg_error(self, presses):
        if "button1" in presses or "button2" in presses:
            self.set_state(self.sg_home, reset=False)

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update_sg_play(self, dt):
        g = self.sg_obj
        pressed = set(a for a in getattr(self, "sg_presses", ()) if a != "button1")
        self.sg_presses = []
        held = set(self.input.held) - {"button1"}
        try:
            g.update(dt / 1000.0, pressed, held)
            over = bool(getattr(g, "game_over", False))
            score = int(getattr(g, "score", 0))
        except Exception:
            self.sg_fail("playing")
            return
        if over:
            self.sg_remember_mode()
            key = self.sg_board_key()
            scores = self.board(key)
            if score > 0 and scores.qualifies(score):
                self.entry_ctx = {"scores": scores, "score": score, "lines": score,
                                  "level": 1, "ret": "sg_over", "game": key}
                self.cursor = 0
                self.set_state("entry")
            else:
                self.set_state("sg_over")

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def sg_draw_game(self):
        """Let the game draw itself (black screen if that breaks)."""
        self.screen.fill((0, 0, 0))
        if self.sg_obj is None:
            return
        try:
            self.sg_obj.draw(self.screen)
        except Exception:
            self.sg_fail("drawing")
            self.screen.fill((0, 0, 0))

    def draw_sg_play(self):
        self.sg_draw_game()
        self.text("B1: MENU", self.font_tiny, (150, 150, 180), (W - 8, H - 8), "bottomright")

    def draw_sg_pause(self):
        self.sg_draw_game()
        self.screen.blit(self.overlay, (0, 0))
        self.draw_menu(self.menus["sg_pause"], "PAUSED",
                       lines=[self.sg_cur["title"]], top=300)

    def draw_sg_over(self):
        self.sg_draw_game()
        self.screen.blit(self.overlay, (0, 0))
        try:
            score = int(getattr(self.sg_obj, "score", 0))
        except Exception:
            score = 0
        self.draw_menu(self.menus["sg_over"], "GAME OVER",
                       lines=["%s  %d" % (self.sg_cur["score_name"], score),
                              self.sg_cur["title"]], top=340)

    def draw_sg_error(self):
        cx = W // 2
        img = self.neon_title("OOPS!", (255, 60, 90))
        self.screen.blit(img, img.get_rect(center=(cx, 105)))
        title = self.sg_cur["title"] if self.sg_cur else "THIS GAME"
        what, lines = self.sg_error or ("", [])
        self.text(title, self.font_med, GOLD, (cx, 190), "center")
        self.text(what, self.font_small, RED, (cx, 230), "center")
        self.draw_glass(pygame.Rect(20, 270, W - 40, 330))
        y = 285
        for line in lines:
            line = line.strip()
            while line and y < 580:             # wrap long lines
                part, line = line[:52], line[52:]
                self.text(part, self.font_tiny, WHITE, (34, y))
                y += 22
            y += 8
        self.text("THE MAKER CAN SEE THE FULL ERROR", self.font_small, (190, 180, 230),
                  (cx, 640), "center")
        self.text("IN main/game.log", self.font_small, (190, 180, 230), (cx, 670), "center")
        self.text("B1 / B2 : BACK", self.font_tiny, (200, 190, 240), (cx, H - 22), "center")

    def draw_more_icon(self, box, t):
        """Card icon on the start screen: a little joystick with sparkles."""
        scr = self.screen
        cx, cy = box.centerx, box.centery
        pygame.draw.rect(scr, (60, 70, 140), (cx - 34, cy + 10, 68, 26), border_radius=8)
        lean = int(6 * (1 if int(t * 2) % 2 else -1)) if t else 0
        pygame.draw.line(scr, (200, 200, 220), (cx, cy + 14), (cx + lean, cy - 18), 6)
        pygame.draw.circle(scr, (255, 70, 120), (cx + lean, cy - 22), 12)
        pygame.draw.circle(scr, GOLD, (cx + 20, cy + 22), 6)
        for i, (sx, sy) in enumerate(((cx - 32, cy - 30), (cx + 30, cy - 34), (cx - 20, cy - 6))):
            if not t or int(t * 3 + i) % 2:
                pygame.draw.line(scr, GOLD, (sx - 5, sy), (sx + 5, sy), 2)
                pygame.draw.line(scr, GOLD, (sx, sy - 5), (sx, sy + 5), 2)
