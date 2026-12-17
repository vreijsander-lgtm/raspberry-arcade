"""The arcade's building blocks: settings (config.json), scoreboards
(highscores*.json), the controls (keyboard, USB stick, GPIO buttons) and the
menu. main.py puts them together."""
import hashlib
import json
import os
import queue
import time
import uuid

import sys

import pygame

# config.json and highscores*.json live next to these files (main/). They are
# not in git: every Pi keeps its own (see .gitignore).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# The arcade's own games live in their own folders next to main/
# (picade/tetris, picade/spaceshooter, ...): make them importable.
_ROOT = os.path.dirname(BASE_DIR)
for _game in ("tetris", "spaceshooter", "pulsar", "startoss"):
    if os.path.join(_ROOT, _game) not in sys.path:
        sys.path.insert(0, os.path.join(_ROOT, _game))

from name_filter import is_allowed                       # noqa: E402
from tetris import MAX_SCORES, NAME_CHARS, NAME_LEN      # noqa: E402
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
DEFAULT_CONFIG = {
    "fullscreen": True,
    # 0 = the monitor is already turned vertical (or you rotated it in the
    # Raspberry Pi OS screen settings). 90 / 270 = the monitor is a normal
    # landscape one and the game should rotate its picture itself.
    "rotate": 0,
    "player_name": "",          # multiplayer name; empty = the Pi's hostname
    "gpio_enabled": True,
    # BCM numbers. Each button connects the GPIO pin to GND (internal pull-up).
    "gpio_pins": {
        "up": 5,
        "down": 6,
        "left": 13,
        "right": 19,
        "button1": 26,
        "button2": 21,
    },
    "gpio_debounce_ms": 30,
    # USB arcade stick / gamepad. The stick (left analog stick or d-pad) is
    # the 4 directions; these button numbers are BUTTON1 / BUTTON2. Run
    # stick_test.py to see which number each of your buttons has.
    "joy_buttons": {
        "button1": [1, 3],
        "button2": [0, 2],
    },
    "joy_deadzone": 0.5,
    # Shared scoreboard between all arcade Pis on the network (same group).
    "shared_scores": True,
    "score_group": "ict-academie-arcade",
    "score_peers": [],          # extra IPs, only if the network blocks broadcasts
}


def load_config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))  # deep copy
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            user = json.load(f)
        for key, value in user.items():
            if isinstance(value, dict) and isinstance(cfg.get(key), dict):
                cfg[key].update(value)
            else:
                cfg[key] = value
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:
        print("Could not read config.json, using defaults:", exc)
    # the arcade used to be called the Nova Arcade: move old Pis to the new group
    if cfg.get("score_group") == "nova-arcade":
        cfg["score_group"] = "ict-academie-arcade"
    return cfg



# ----------------------------------------------------------------------------
# Scoreboard
# ----------------------------------------------------------------------------
class Scores:
    def __init__(self, path):
        self.path = path
        self.entries = []
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            entries = [e for e in (clean_entry(e) for e in data) if e]
            self.entries = sorted(entries, key=sort_key)[:MAX_SCORES]
        except FileNotFoundError:
            self.entries = []
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print("Could not read highscores.json, starting empty:", exc)
            self.entries = []

    def save(self):
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.entries, f, indent=2)
            os.replace(tmp, self.path)
        except OSError as exc:
            print("Could not save highscores:", exc)

    def qualifies(self, score):
        if score <= 0:
            return False
        return len(self.entries) < MAX_SCORES or score > self.entries[-1]["score"]

    def add(self, name, score, lines, level):
        """Add a score; returns its id (to highlight it on the scoreboard)."""
        entry = {"name": name, "score": score, "lines": lines, "level": level,
                 "t": round(time.time(), 2), "id": uuid.uuid4().hex[:16]}
        self.entries.append(entry)
        self.entries.sort(key=sort_key)                # equal score: older first
        self.entries = self.entries[:MAX_SCORES]
        self.save()
        return entry["id"]

    def merge(self, entries):
        """Add scores from another Pi (shared scoreboard). True if it changed."""
        known = {e["id"] for e in self.entries}
        before = [e["id"] for e in self.entries]
        if not isinstance(entries, list):
            return False
        for raw in entries[:MAX_SCORES]:
            e = clean_entry(raw)
            if e and e["id"] not in known:
                known.add(e["id"])
                self.entries.append(e)
        self.entries.sort(key=sort_key)
        self.entries = self.entries[:MAX_SCORES]
        if [e["id"] for e in self.entries] != before:
            self.save()
            return True
        return False


    def best(self):
        return self.entries[0]["score"] if self.entries else 0


def sort_key(e):
    return (-e["score"], e["t"])


def clean_entry(e):
    """A safe score entry (from the file or the network), or None."""
    try:
        name = "".join(ch for ch in str(e["name"]).upper() if ch in NAME_CHARS)
        name = " ".join(name.split())[:NAME_LEN]
        entry = {"name": name, "score": int(e["score"]),
                 "lines": int(e.get("lines", 0)), "level": int(e.get("level", 1)),
                 "t": float(e.get("t", 0))}
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    if not name or not is_allowed(name) or not 0 < entry["score"] < 10 ** 9:
        return None
    # old entries have no id: make one from the entry itself
    entry["id"] = str(e.get("id") or hashlib.md5(
        ("%s|%d|%d|%d" % (name, entry["score"], entry["lines"], entry["level"]))
        .encode("utf-8")).hexdigest()[:16])[:40]
    return entry


# ----------------------------------------------------------------------------
# Input: keyboard + GPIO buttons -> six abstract actions
# ----------------------------------------------------------------------------
KEYMAP = {
    pygame.K_UP: "up",
    pygame.K_DOWN: "down",
    pygame.K_LEFT: "left",
    pygame.K_RIGHT: "right",
    pygame.K_ESCAPE: "button1",
    pygame.K_TAB: "button1",
    pygame.K_SPACE: "button2",
    pygame.K_RETURN: "button2",
    pygame.K_z: "button2",
    pygame.K_x: "button2",
}


class Input:
    def __init__(self, cfg):
        self.q = queue.Queue()      # filled by GPIO threads
        self.held = set()
        self.quit = False
        self._buttons = []          # keep references alive
        if cfg.get("gpio_enabled"):
            self._setup_gpio(cfg)
        # USB sticks / gamepads
        self.joy_map = {}
        for action, numbers in cfg.get("joy_buttons", {}).items():
            for n in numbers:
                self.joy_map[int(n)] = action
        self.deadzone = cfg.get("joy_deadzone", 0.5)
        self._sticks = {}           # instance id -> Joystick (keep alive)
        self._joy_dir = {}          # (instance id, source) -> held direction
        pygame.joystick.init()
        for i in range(pygame.joystick.get_count()):
            self._add_stick(i)

    def _add_stick(self, index):
        try:
            js = pygame.joystick.Joystick(index)
            js.init()
            if js.get_instance_id() not in self._sticks:
                self._sticks[js.get_instance_id()] = js
                print("Stick connected:", js.get_name())
        except pygame.error as exc:
            print("Could not open stick %d: %s" % (index, exc))

    def _set_dir(self, key, action, presses):
        """Stick moved: release the old direction, press the new one."""
        old = self._joy_dir.get(key)
        if old == action:
            return
        if old:
            self.held.discard(old)
        if action:
            self.held.add(action)
            presses.append(action)
        self._joy_dir[key] = action

    def _joy_event(self, event, presses):
        if event.type == pygame.JOYDEVICEADDED:
            self._add_stick(event.device_index)
        elif event.type == pygame.JOYDEVICEREMOVED:
            self._sticks.pop(event.instance_id, None)
            for key in [k for k in self._joy_dir if k[0] == event.instance_id]:
                self._set_dir(key, None, presses)
        elif event.type == pygame.JOYAXISMOTION and event.axis in (0, 1):
            v = event.value
            if event.axis == 0:
                action = "left" if v < -self.deadzone else "right" if v > self.deadzone else None
            else:
                action = "up" if v < -self.deadzone else "down" if v > self.deadzone else None
            self._set_dir((event.instance_id, "axis%d" % event.axis), action, presses)
        elif event.type == pygame.JOYHATMOTION:
            x, y = event.value
            self._set_dir((event.instance_id, "hatx"),
                          "left" if x < 0 else "right" if x > 0 else None, presses)
            self._set_dir((event.instance_id, "haty"),
                          "up" if y > 0 else "down" if y < 0 else None, presses)
        elif event.type == pygame.JOYBUTTONDOWN:
            action = self.joy_map.get(event.button)
            if action:
                self.held.add(action)
                presses.append(action)
        elif event.type == pygame.JOYBUTTONUP:
            action = self.joy_map.get(event.button)
            if action:
                self.held.discard(action)

    def _setup_gpio(self, cfg):
        try:
            from gpiozero import Button
        except Exception as exc:
            print("GPIO not available (keyboard only):", exc)
            return
        bounce = max(0, cfg.get("gpio_debounce_ms", 30)) / 1000.0
        for name, pin in cfg["gpio_pins"].items():
            try:
                btn = Button(int(pin), pull_up=True, bounce_time=bounce)
                btn.when_pressed = lambda n=name: self.q.put(("press", n))
                btn.when_released = lambda n=name: self.q.put(("release", n))
                self._buttons.append(btn)
            except Exception as exc:
                print("Could not set up GPIO %s for %s: %s" % (pin, name, exc))
        if self._buttons:
            print("GPIO buttons ready:", len(self._buttons))

    def poll(self):
        """Return the list of newly pressed actions this frame."""
        presses = []
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit = True
            elif event.type == pygame.KEYDOWN:
                # Alt+F4 is the only way out of the game. Most desktops turn it
                # into a QUIT event (above); this catches it when they don't.
                if event.key == pygame.K_F4 and event.mod & pygame.KMOD_ALT:
                    self.quit = True
                action = KEYMAP.get(event.key)
                if action:
                    self.held.add(action)
                    presses.append(action)
            elif event.type == pygame.KEYUP:
                action = KEYMAP.get(event.key)
                if action:
                    self.held.discard(action)
            elif event.type in (pygame.JOYAXISMOTION, pygame.JOYHATMOTION,
                                pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP,
                                pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
                self._joy_event(event, presses)
        while True:
            try:
                kind, name = self.q.get_nowait()
            except queue.Empty:
                break
            if kind == "press":
                self.held.add(name)
                presses.append(name)
            else:
                self.held.discard(name)
        return presses


# ----------------------------------------------------------------------------
# Menu
# ----------------------------------------------------------------------------
class Menu:
    def __init__(self, items):
        self.items = items
        self.sel = 0

    def handle(self, presses):
        for a in presses:
            if a == "up":
                self.sel = (self.sel - 1) % len(self.items)
            elif a == "down":
                self.sel = (self.sel + 1) % len(self.items)
            elif a == "button2":
                return ("ok", self.sel)
            elif a == "button1":
                return ("back", self.sel)
            elif a in ("left", "right"):
                return (a, self.sel)
        return None


