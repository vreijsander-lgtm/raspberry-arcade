"""The list of the arcade's own games, their modes and screens.

To add a built-in game: add it to GAMES (and GAME_STARTS / GAME_TITLES), give
it a <prefix>_ui.py mixin with handle_ / draw_ methods (see shooter_ui.py) and
add that mixin to App in main.py. Students add games in more_games/ instead.
"""
import sys

# The start screen shows the games made by students (more_games/) at the top,
# and then one MORE GAMES card: a folder with the arcade's own games below.
# Every entry is (name, state that opens the game); a more_games/ game has the
# state "sg:<key>" (see App.__init__ and more_games_ui.py).
#
# The arcade's own games (in the MORE GAMES folder). To add one later, add an
# entry here plus its own handle_/draw_ methods.
GAMES = [("TETRIS", "main"), ("SPACE SHOOTER", "sh_main"), ("PULSAR", "pu_main"),
         ("STAR TOSS", "st_main")]
FOLDER = ("MORE GAMES", "folder")
# more_games/ games with one of these AUTHORs are the arcade's own (like the
# example game Blip Dash): they go in the folder, not at the top
OWN_AUTHORS = ("ICT ACADEMIE", "SANDER")

# Game modes: (name, what it is). The first one is the normal game. Every
# mode has its own scoreboard (see board_key).
GAME_MODES = {
    "tetris": [("CLASSIC", "THE NORMAL GAME"),
               ("CHAOS", "EVERY BLOCK IS A RANDOM NEW SHAPE!")],
    "shooter": [("CLASSIC", "THE NORMAL GAME"),
                ("BOSS RUSH", "A BOSS FIGHT EVERY WAVE"),
                ("ONE LIFE", "NO EXTRA LIVES"),
                ("CO-OP", "2 PLAYERS ON 2 PIS - ONE SHARED SCORE")],
    "pulsar": [("CLASSIC", "THE LONGER NOBODY SCORES, THE FASTER THE BALL"),
               ("POWER", "POWER-UP ORBS: HIT THE BALL THROUGH THEM"),
               ("MULTIBALL", "AN EXTRA BALL FOR EVERY 5 POINTS (UP TO 3)"),
               ("SHRINK", "YOUR PADDLE SHRINKS WITH EVERY POINT"),
               ("BRICKS", "BREAK WALLS OF BRICKS - A SMASH PLOWS THROUGH")],
}
# modes that work in multiplayer (the host picks one in the lobby)
MP_MODES = {game: [m for m, _d in modes if not (game == "pulsar" and m == "BRICKS")]
            for game, modes in GAME_MODES.items()}
MP_NOTES = {("shooter", "CO-OP"): "2 PLAYERS, ONE GAME - ONE SHARED SCORE"}

MENU_GAME = {"main": "tetris", "sh_main": "shooter", "pu_main": "pulsar"}

# how each game starts a single player round (used by RANDOM on the start screen)
GAME_STARTS = {"main": "start_game", "sh_main": "start_shooter", "pu_main": "start_pulsar",
               "st_main": "start_toss"}
RANDOM_ITEM = "RANDOM"

# screens that paint their whole background themselves
OWN_BACKGROUND = ("games", "main", "sh_main",
                  "pu_main", "pu_play", "pu_pause", "pu_over",
                  "st_main", "st_play", "st_pause", "st_over",
                  "sg_play", "sg_pause", "sg_over")
# screens that show a game: sky behind it, but no neon grid
GAME_VIEWS = ("play", "pause", "gameover", "sh_play", "sh_pause", "sh_over",
              "mp_play", "mp_countdown", "host_watch")

# multiplayer: names and main menus of the games
GAME_TITLES = {"tetris": "TETRIS", "shooter": "SPACE SHOOTER", "pulsar": "PULSAR",
               "toss": "STAR TOSS"}
GAME_MENUS = {"tetris": "main", "shooter": "sh_main", "pulsar": "pu_main"}

# Started with --host (see host/README.md): this Pi is the arcade's HOST. It
# doesn't play: it picks a game, hosts it and shows everybody's screen live.
HOST_MODE = "--host" in sys.argv
# the games the host can host, in the order of its menu
HOST_GAMES = ["tetris", "shooter", "pulsar"]
