# The ICT-Academie Arcade 🕹️

A home-made arcade for the **Raspberry Pi**: four games of its own plus games made by students, all in one menu, made for a tall
(portrait) screen and a simple controller with **a stick and two buttons**. It has
high-score tables, game modes, and LAN multiplayer between several Pis.

Everything is written in Python with [pygame](https://www.pygame.org/), and runs on a
Raspberry Pi 4 or 5 with Raspberry Pi OS (64-bit). It also runs on a normal PC with
Python and pygame, which is handy for testing.

> 🎮 **Want to add your own game to the arcade?**
> Follow the guide in **[more_games/README.md](more_games/README.md)**: copy the example,
> make your game and send it in with a pull request. If it passes the automatic test,
> it's added by itself and shows up on every arcade's start screen, with your name on it.

---

## The games

| Game | What it is | Multiplayer |
|------|------------|-------------|
| **Tetris** | Stack the falling blocks and clear lines. | ✅ battle: your lines go to the others as garbage |
| **Space Shooter** | Waves of enemy ships and bosses, with upgrades to pick between waves. | ✅ survival: the ships you shoot down go to the others, or **co-op**: 2 players in one game, one shared score |
| **Pulsar** | A paddle game: the longer nobody scores, the faster the ball. | ✅ 1 vs 1 |
| **Star Toss** | Hold to spin, let go to throw, and helpers on the walls throw you higher. | single player |

### The start screen

```
CHOOSE YOUR GAME
  HOGER-LAGER      by Finn Blokker     <- games made by students, at the top
  NIGHT HOP        by Johan
  MORE GAMES       by Sander           <- a folder: Tetris, Space Shooter, Pulsar,
                                          Star Toss, Core Guard and the example game Blip Dash
RANDOM GAME                            <- any game, also the ones in the folder
```

Every card shows the game's name, **who made it**, a short line about it and its top score.
B1 in the MORE GAMES folder (or its BACK button) goes back to the start screen, and BACK
in a game's menu goes back to the screen you picked it from.

When you get a high score you type your name on a **QWERTY keyboard** (like a normal
keyboard: numbers on top, then QWERTYUIOP, ASDFGHJKL, ZXCVBNM), with SPACE, DEL and OK below.

### More games

Anyone can add their own game: put a folder with a `game.py` in
[`more_games/`](more_games/) and it gets its own card at the top of the start screen of
every arcade, with the maker's name on it and its own top 10. (Games with `AUTHOR`
`"ICT ACADEMIE"` or `"SANDER"`, like the example Blip Dash and Core Guard, go in the MORE GAMES folder.)
The list scrolls when there are more games than fit on the screen. The Pis pick it up the next time they start.
See [more_games/README.md](more_games/README.md) for how to make one.

Student games on the arcade now:

| Game | Made by | What it is |
|------|---------|------------|
| **Blip Dash** | ICT Academie (the example game to copy) | Hop with B2 through the gaps; slide the green gates out of the way with the stick. |
| **Core Guard** | Sander | Turn a shield around your core with the stick and block the shots from four gates. New enemies keep coming: bouncers to block twice, chargers that dash, phantoms that fade out, splitters that break into shards. 3 lives. Three modes (see below). |
| **Hoger-Lager** | Finn Blokker | Is the next card higher or lower? Stick up or down. |
| **Night Hop** | Johan | A fox hops up through a city at night: dodge cars, trams and trains, ride logs and boats, and stay ahead of the dark. |

### Game modes

Most games have extra **modes**, picked with `MODE < … >` in the game's menu. Every mode has
its own top 10. In multiplayer, the host picks the mode in the lobby.

| Game | Mode | What it does | Multiplayer |
|------|------|--------------|-------------|
| **Tetris** | CLASSIC | The normal game | ✅ |
| | CHAOS | Every block is a random new shape | ✅ |
| **Space Shooter** | CLASSIC | The normal game | ✅ |
| | BOSS RUSH | A boss fight every wave | ✅ |
| | ONE LIFE | No extra lives | ✅ |
| | CO-OP | 2 players on 2 Pis fly in **one** game: both shoot, one shared score, shared lives and upgrades | ✅ multiplayer only (exactly 2) |
| **Pulsar** | CLASSIC | The longer nobody scores, the faster the ball | ✅ |
| | POWER | Hit the ball through power-up orbs | ✅ |
| | MULTIBALL | An extra ball for every 5 points (up to 3) | ✅ |
| | SHRINK | Your paddle shrinks with every point | ✅ |
| | BRICKS | A brick breaker: a smash plows straight through | ❌ single player only |
| **Star Toss** | *(one mode)* | Hold to spin, let go to throw | ❌ single player only |
| **Core Guard** | NORMAL | New enemies come one by one as your score goes up | ❌ single player only |
| | TURBO | Faster and harder: quicker shots, closer together, new enemies sooner | ❌ single player only |
| | RANDOM | Every enemy can come from the very first shot, in a random order | ❌ single player only |

The menus of the arcade's own games show a darker, blurry picture of the game itself
behind the buttons (`main/previews/`). When a game changes how it looks, make new
pictures with `python main/make_previews.py`.

Core Guard is a game from the `more_games/` folder with its own menu: PLAY GAME,
`MODE < … >` (stick LEFT / RIGHT) and HOW TO PLAY (every enemy and what it does).
The arcade remembers the mode for PLAY AGAIN.

---

## Controls

All games use the same six buttons:

| Button | Keyboard | Usually does |
|--------|----------|--------------|
| **Up / Down / Left / Right** | arrow keys | move / choose in menus |
| **Button 1** | `Esc` or `Tab` | menu / back |
| **Button 2** | `Space`, `Enter`, `Z` or `X` | action / OK |

You can use the keyboard, a **USB arcade stick** (zero-delay encoder) or **buttons wired to
the Pi's GPIO pins**, all at the same time. `Alt+F4` quits.

---

## What you need

- A **Raspberry Pi 4 or 5** with **Raspberry Pi OS (64-bit, with desktop)**
- A screen. A monitor turned on its side works best; the game can also rotate itself.
- A controller: a keyboard, a USB arcade stick, or 6 buttons on the GPIO pins
- For multiplayer: two or more Pis on the **same network**

---

## Installation

### 1. Get the arcade onto the Pi

Open a **Terminal** on the Pi (`Ctrl+Alt+T`) and download it into a folder called `picade`
in your home folder:

```bash
git clone https://github.com/vreijsander-lgtm/raspberry-arcade.git ~/picade
```

> No `git`? Run `sudo apt install git` first, or download the ZIP from GitHub
> (**Code → Download ZIP**) and unpack it to `~/picade`.

### 2. Install what it needs (once, needs internet)

```bash
cd ~/picade/main
bash install.sh
```

This installs `python3-pygame`, `python3-gpiozero` and `python3-lgpio`. It may ask for your
password; nothing shows while you type it, which is normal.

### 3. Play

```bash
cd ~/picade/main
bash run.sh
```

The arcade starts **fullscreen**. Run it from the Pi's desktop, not over plain SSH, because
it needs a screen.

### 4. Start automatically when the Pi boots (optional)

```bash
cd ~/picade/main
bash enable_autostart.sh
```

Then turn on auto-login: `sudo raspi-config` → **System Options** → **Boot / Auto Login** →
**Desktop Autologin**. To undo it: `bash disable_autostart.sh`.

---

## Settings

The first time the arcade runs it uses sensible defaults. Settings live in
`main/config.json`, which every Pi keeps for itself; it is never uploaded or overwritten by
updates. The most useful ones:

| Setting | What it does |
|---------|--------------|
| `"rotate"` | `0` if the monitor is already vertical; `90` or `270` to let the game turn its picture |
| `"fullscreen"` | `true` / `false` |
| `"player_name"` | the name other players see in multiplayer (empty = the Pi's network name) |
| `"gpio_enabled"`, `"gpio_pins"` | buttons wired to the GPIO pins (BCM numbers, each button to GND) |
| `"joy_buttons"` | which USB-stick buttons are Button 1 / Button 2 (`python3 stick_test.py` in `~/picade/main` shows the numbers) |
| `"shared_scores"`, `"score_group"` | share the high-score tables between all arcade Pis on your network |
| `"auto_update"` | `false` = don't download the newest version from GitHub at start (default: on) |

The full guide (wiring the buttons, screens, multiplayer, every game) is in
**[main/TUTORIAL.md](main/TUTORIAL.md)**.

---

## Multiplayer

Every Pi needs the arcade installed and has to be on the same network. Open a game →
**MULTIPLAYER**, then:

- **PLAY WITHOUT HOST**: this Pi hosts the game and plays too. This is the easiest with two Pis.
- **JOIN A GAME**: the other Pis join it, or the arcade host.

The host picks the **mode** with LEFT / RIGHT in the lobby and starts with Button 2.

**Space Shooter CO-OP**: pick mode **CO-OP** (in the menu or in the lobby) and play with
exactly two Pis. Both ships are in the same game and both can shoot; the team shares the
score, 5 lives, coins and upgrades (either player can shoot the upgrade box). Player 1 types
the team name, and the score goes in the CO-OP top 10. Every cabinet has one stick, so co-op
is two Pis (one Pi runs the game, like Pulsar multiplayer).

### The arcade host Pi

An extra Pi can be the **host**: it doesn't play, it shows everybody's game live on its
screen. It also makes the arcade's **own Wi-Fi**. Setting it up is one script: see
**[host/README.md](host/README.md)**.

- **The arcades join the host's Wi-Fi by themselves**, no picking the network or typing
  passwords. A running arcade also switches over when the host is switched on later: it
  looks every 45 seconds, and right away when you open **JOIN A GAME**.
- **No network cable needed:** the host's Wi-Fi has no internet without a cable. So at
  start-up the host *and* the arcades join your normal Wi-Fi for a moment to get updates,
  then go back to the arcade Wi-Fi.

> **Every Pi must run the same version** of the arcade, so update them all together (see
> below).

---

## Updating your Pis

**Automatically, every time the arcade starts.** If a Pi was installed with `git clone`
(as above), `run.sh` first checks GitHub for a newer version and downloads it, then starts
the games. Without internet it waits at most 15 seconds and starts the version it has.
Scores and settings are never touched. What happened is written to `main/update.log`. To
switch it off on one Pi, put `"auto_update": false` in its `main/config.json`.

> A Pi that still has an **older** `run.sh` (from before this feature) needs one update by
> hand first (`git pull` below, or the PC tool). From then on it updates itself.

**Option A: from your PC, in one click.** Put your arcade Pis in [`update/pis.txt`](update/pis.txt)
and double-click [`update/update_pis.bat`](update/update_pis.bat). Only the Pis in that list are
updated, and each one keeps its own settings and high scores. Setup (switch on SSH, one-time
key) is explained in section 10 of the [tutorial](main/TUTORIAL.md).

**Option B: on the Pi itself** (if you installed it with `git clone`):

```bash
cd ~/picade
git pull
```

Restart the arcade (or the Pi) afterwards.

---

## Folder layout

```
picade/
├── main/          the arcade: start menu, menus, scoreboards, multiplayer, settings
│   ├── run.sh, install.sh, enable_autostart.sh   ← the scripts you run on the Pi
│   ├── main.py          the arcade itself (run.sh starts it): screens, Tetris, scoreboard
│   ├── arcade_core.py   settings (config.json), scoreboards, controls, menus
│   ├── arcade_games.py  the list of the arcade's own games and their modes
│   ├── title_ui.py      the start screen and the arcade look
│   ├── mp_ui.py         the multiplayer screens (the network part: multiplayer.py)
│   ├── more_games_ui.py runs the games from more_games/
│   ├── fx.py            glows and sparks for the arcade's own games (made once, fast on a Pi)
│   ├── side_art.py      the pictures beside the game on a wide monitor (one per game)
│   └── TUTORIAL.md                               ← the full guide
├── tetris/        Tetris
├── spaceshooter/  Space Shooter
├── pulsar/        Pulsar
├── startoss/      Star Toss
├── host/          the arcade host Pi: live view of everyone + the arcade's own Wi-Fi
├── more_games/    games added by other people (see more_games/README.md to add yours)
├── 3d prints/     3D prints: the cabinet and a case for the host Pi (see 3d prints/README.md)
└── update/        the tool that updates your Pis from your PC (runs on the PC)
```

Each game is two files: the rules (no pygame, easy to test) and the drawing and menus
(`*_ui.py`), which plug into the arcade in `main/main.py` (their pause and game over
menus share one piece of code there: `pause_menu` / `over_menu`). The Space Shooter rules have
tests: `python -m unittest spaceshooter/test_shooter.py` (no pygame needed).

---

## Troubleshooting

| Problem | Try this |
|---------|----------|
| `No module named pygame` | run `bash install.sh` again (in `~/picade/main`) |
| Black screen or wrong way round | change `"rotate"` in `main/config.json` |
| Buttons do nothing | check the wiring and `"gpio_pins"`; for a USB stick run `python3 stick_test.py` in `~/picade/main` |
| Multiplayer: no games found | all Pis on the same network (not guest Wi-Fi), same arcade version, the host in its lobby |
| Something crashed at start-up | read `main/game.log`; it keeps the output of the last run |

More in the **Troubleshooting** section of the [tutorial](main/TUTORIAL.md).
