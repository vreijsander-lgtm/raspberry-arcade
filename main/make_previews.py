#!/usr/bin/env python3
"""
Makes the preview pictures behind the game menus (main/previews/*.png).

It starts the arcade without a window, plays every game for a few seconds with
random buttons and saves what the screen looks like. The menus show these
pictures darker and a bit blurry behind their buttons (see title_ui.py).

Run it again when a game changes how it looks:

    python main/make_previews.py

It never touches the real scoreboards, the Wi-Fi or the network.
"""
import os
import random
import sys
import tempfile

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)

import main as arcade                                   # noqa: E402

OUT = os.path.join(HERE, "previews")

# menu -> (how to start the game, seconds to play before the picture, buttons to use)
GAMES = {
    "main": ("start_game", 24, ("left", "right", "up", "down", "button2")),
    "sh_main": ("start_shooter", 9, ("left", "right", "button2", "button2")),
    "pu_main": ("start_pulsar", 6, ("left", "right")),
    "st_main": ("start_toss", 7, ("button2",)),
}


class NoWifi:
    """Stand-in for the Wi-Fi watcher: this script must never switch networks."""
    def __init__(self, *args, **kwargs):
        pass

    def start(self):
        pass

    def stop(self):
        pass


def quiet_arcade():
    """The arcade, but with its scoreboards in a temp folder and no network."""
    tmp = tempfile.mkdtemp()
    arcade.BASE_DIR = tmp
    for name in ("SCORES_PATH", "SCORES_SHOOTER_PATH", "SCORES_PULSAR_PATH", "SCORES_TOSS_PATH"):
        setattr(arcade, name, os.path.join(tmp, os.path.basename(getattr(arcade, name))))
    load = arcade.load_config

    def config():
        cfg = load()
        cfg["shared_scores"] = False
        return cfg
    arcade.load_config = config
    arcade.WifiWatcher = NoWifi
    return arcade.App()


def main():
    os.makedirs(OUT, exist_ok=True)
    app = quiet_arcade()
    rnd = random.Random(4)
    for menu, (start, seconds, buttons) in GAMES.items():
        app.set_state(menu)
        getattr(app, start)()
        play_state = app.state
        held = set()
        for frame in range(int(seconds * 60)):
            presses = []
            if frame % 9 == 0:
                button = rnd.choice(buttons)
                presses = [button]
                held = {button}
            app.input.held = held
            app.handle(presses)
            app.update(1000 / 60)
            if app.state != play_state:         # game over or a menu: play on
                app.set_state(menu)
                getattr(app, start)()
        app.draw()
        path = os.path.join(OUT, menu + ".png")
        arcade.pygame.image.save(app.screen, path)
        print("saved", path)


if __name__ == "__main__":
    main()
