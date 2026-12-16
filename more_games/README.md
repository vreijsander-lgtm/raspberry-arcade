# More Games 🎮

Made a game? Put it here and it shows up on every arcade automatically, **at the top of
the start screen**, with your name on its card. (The arcade's own games, like Tetris,
are in the MORE GAMES folder below the student games.) You don't
need to change anything in the arcade itself.

```
+--------------------------------------------------+
| [icon]  SPACE CAT                   <- TITLE      |
|         BY YOUR NAME                <- AUTHOR     |
|         ONE SHORT LINE ABOUT ...    <- DESCRIPTION|
|                                 TOP 120  (score)  |
+--------------------------------------------------+
```

## What every game needs

> **The short list.** The arcade only looks for these things in your `game.py`:
>
> | ✅ | What | Why |
> |---|---|---|
> | ✅ | `TITLE`, `AUTHOR`, `DESCRIPTION`, `SCORE_NAME` lines at the top | shown on your game's card on the start screen |
> | ✅ | a class called **`Game`** | the arcade makes a new `Game()` every round |
> | ✅ | **`self.score`** | the arcade saves the top 10 |
> | ✅ | **`self.game_over`** | set it to `True` when the round ends |
> | ✅ | **`update(self, dt, pressed, held)`** | runs 60 times a second: move things here |
> | ✅ | **`draw(self, screen)`** | paint your game on the 540 × 960 screen |
>
> In the example game every one of these is marked with `# >>> ARCADE NEEDS THIS`.
> Everything else is up to you.

## How to add your game

Make and test your game on your own PC **first**. You only need a fork (your own copy on
GitHub) at the end, when the game works and you want to send it in.

### Step 1: get the arcade on your PC

You need **Python 3** ([python.org](https://www.python.org/downloads/), tick *Add Python to
PATH* on Windows) and **pygame**:

```
pip install pygame
```

Then download the arcade. No GitHub account is needed for this:

- **With git:**
  ```
  git clone https://github.com/vreijsander-lgtm/raspberry-arcade.git
  cd raspberry-arcade
  ```
- **Without git:** on the arcade's GitHub page click **Code → Download ZIP** and unpack it.
  Open a terminal in the unpacked folder.

All commands below are run from that folder (the one with `main/` and `more_games/` in it).

### Step 2: make your game

1. **Copy** the `blip_dash` folder (the example game) and give it your own name, e.g.
   `more_games/space_cat/`. Use letters, numbers and `_` only.
2. **Edit `game.py`** in your folder and make your game (see the rules below).
   Keep the lines marked `# >>> ARCADE NEEDS THIS`; change everything else.

### Step 3: test it before you send it in

1. **Run the automatic test**, the same one GitHub runs on your pull request:
   ```
   python more_games/check_games.py space_cat
   ```
   It checks the safety rules, then loads your game and plays it for a few seconds with
   random buttons. Fix everything it reports until it says your game is **OK**.
2. **Play it in the real arcade:**
   ```
   python main/main.py
   ```
   Your game is at the top of the start screen. Keyboard: arrows to move, **Space** = B2,
   **Esc** = B1 (pause menu). `Alt+F4` quits. Check that the score counts, that the round
   ends (game over), and that your name and description fit on the card.
3. If it crashes you get an **OOPS!** screen; the full error is in `main/game.log`.

Only go on when both work. Then the GitHub test will pass too.

### Step 4: make a fork

A fork is your own copy of the arcade on GitHub. You can change it without being added to
the project.

1. Make a free account on [github.com](https://github.com/) and log in.
2. Go to the arcade: <https://github.com/vreijsander-lgtm/raspberry-arcade>.
3. Click **Fork** (top right), then **Create fork**. After a few seconds you are on
   `github.com/YOUR-NAME/raspberry-arcade`: that is your fork.

### Step 5: put your game in your fork

Pick one way:

- **On the GitHub website (easiest):** in your fork, open the `more_games` folder and click
  **Add file → Upload files**. Drag your **whole game folder** (e.g. `space_cat`) from your
  PC into the page, so the files land in `more_games/space_cat/`. Click **Commit changes**.
- **With git:** if you downloaded the arcade with `git clone`, point it at your fork and
  push:
  ```
  git remote add myfork https://github.com/YOUR-NAME/raspberry-arcade.git
  git checkout -b space_cat
  git add more_games/space_cat
  git commit -m "Add Space Cat"
  git push myfork space_cat
  ```

Only add your own game folder. Don't change other files: a pull request that changes
anything outside your folder is not merged automatically.

### Step 6: open a pull request

1. On your fork's GitHub page, click **Contribute → Open pull request** (or the yellow
   **Compare & pull request** button that shows up after a push).
2. Give it a title like *Add Space Cat* and click **Create pull request**.

GitHub then tests your game by itself. **If it follows the rules below, it is merged
automatically** and every arcade gets your game the next time it starts. If something is
wrong, a comment on your pull request says what to fix. Fix it in your fork (upload the
fixed file again, or commit and push) and the test runs again.

One game per pull request, and you can only change your own game folder. To update your
game later, change it in your fork and send a new pull request that only changes your own
folder. (First click **Sync fork** on your fork's page so it has the newest arcade.)

## The rules for `game.py`

Your `game.py` needs these 4 lines at the top. The arcade shows them on your card on the
start screen (keep `DESCRIPTION` short: a long one is cut off with `..`):

```python
TITLE = "SPACE CAT"
AUTHOR = "YOUR NAME"
DESCRIPTION = "ONE SHORT LINE ABOUT YOUR GAME"
SCORE_NAME = "POINTS"
```

**Modes (optional).** Want more than one way to play, like Tetris has? Add a `MODES` line
(the first one is the normal game) and keep the mode the player picked in `self.mode`.
The arcade then keeps a separate top 10 for every mode and starts the next round in the
same mode. Let the player pick it on your own start screen. See `core_guard` for an example.

```python
MODES = "NORMAL, TURBO, RANDOM"
...
        self.mode = "NORMAL"     # in Game.__init__: change it when the player picks a mode
```

**Best score (optional).** Want to show the score to beat on your start screen? Your game
may not read the arcade's score files, but the arcade can tell you. Put these two empty
dicts in `Game.__init__`; right after it makes your Game, the arcade fills them with the
top score and name of every mode (a game without `MODES` gets the key `""`). They stay
empty when nobody has scored yet, and when you test your game on its own.

```python
        self.best_scores = {}    # e.g. {"NORMAL": 184, "TURBO": 52}
        self.best_names = {}     # e.g. {"NORMAL": "SANDER", "TURBO": "KIM"}
...
        best = self.best_scores.get(self.mode, 0)   # in draw: 0 = no score yet
```

It also needs a class called `Game` with three parts:

```python
class Game:
    def __init__(self):
        self.score = 0           # your score: the arcade saves the top 10
        self.game_over = False   # set it to True when the round ends

    def update(self, dt, pressed, held):
        # runs 60 times a second. dt = seconds since the last time
        # pressed = buttons pressed just now, held = buttons held down
        ...

    def draw(self, screen):
        # draw your game on screen (540 wide, 960 high)
        ...
```

**Buttons:** `"up"`, `"down"`, `"left"`, `"right"`, `"button2"`.
The arcade keeps `button1` for itself: it opens the pause menu.

**The screen** is tall: **540 × 960** pixels.

**Do:**
- Keep everything in your own folder. Load pictures and sounds like this:
  ```python
  import os
  HERE = os.path.dirname(os.path.abspath(__file__))
  img = pygame.image.load(os.path.join(HERE, "cat.png"))
  ```
- Keep files small (pictures under 1 MB).
- Split your code over more `.py` files in your folder if you like (`import helpers`).

**Don't:**
- Call `pygame.init()`, `pygame.display.set_mode()`, `pygame.display.flip()` or
  `pygame.event.get()`. The arcade does all of that for you.
- Write your own `while True:` game loop. The arcade calls `update` and `draw` for you.
- Touch files outside your folder.

## The safety rules (checked automatically)

Games are added without anyone reading the code first, so they have to stay inside their
own folder. The test refuses a game that breaks one of these rules:

- **Imports:** only `pygame`, `math`, `random`, `time`, `os.path`, `json`, `collections`,
  `dataclasses`, `itertools`, `functools`, `enum`, `typing`, `copy`, `colorsys`, `string`,
  `re`, `statistics`, `fractions`, `decimal`, `heapq`, `bisect`, `array`, and your own
  `.py` files.
- **`os`** only as `os.path` (to find your own files).
- **Files:** `open()` may only read, not write.
- **Not allowed:** `eval`, `exec`, `getattr`, `setattr`, `globals`, `input`, `__import__`,
  and names with double underscores (`__init__`, `__name__` and `__file__` are fine).
- **File types:** `.py`, `.png`, `.jpg`, `.gif`, `.bmp`, `.wav`, `.ogg`, `.mp3`, `.ttf`,
  `.otf`, `.txt`, `.md`, `.json`. Max **5 MB** per file, **20 MB** per game.
- **Folder name:** letters, numbers and `_`, not starting with `_`.

`check_games.py` checks all of this on your own PC too, so run it before you send your
game in. The full list is in [game_rules.py](game_rules.py).

If your game crashes, the arcade doesn't stop. It shows an **OOPS!** screen with the
error and goes back to the start screen. The full error is in `main/game.log`.
