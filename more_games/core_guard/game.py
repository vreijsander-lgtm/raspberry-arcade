"""
CORE GUARD - a top-down shield game for MORE GAMES.

HOW TO PLAY
    You are the glowing core in the middle. A shield floats around you.
    Push the stick UP, DOWN, LEFT or RIGHT to turn the shield that way.
    Shots fly in from the four gates. Block them with the shield: every block = 1 point.
    A shot that gets past the shield costs a life. You have 3 lives.
    A gate lights up in the shot's colour just before a shot comes out of it.

    PINK DART      the normal shot
    PURPLE HEAVY   big and slow
    GREEN BOUNCER  bounces back out after the first block: block it twice
    YELLOW STREAK  fast
    ORANGE SWAPPER turns to the next gate's lane halfway (its arrow shows which way)
    RED CHARGER    waits at its gate, charging up, then dashes in very fast
    BLUE PHANTOM   fades out halfway and shows up again just before the shield
    WHITE SPLITTER when you block it, it breaks into 2 SHARDS that come back
                   from the two gates next to it

THE MENU (before every round)
    PLAY GAME, MODE < ... > and HOW TO PLAY. UP / DOWN chooses, B2 picks,
    LEFT / RIGHT changes the mode. HOW TO PLAY shows every enemy and what it does.

MODES (picked in the menu; each has its own top 10)
    NORMAL  the normal game: new enemies come one by one as your score goes up
    TURBO   faster and harder: shots are quicker, come closer together, and the
            new enemies come sooner
    RANDOM  every enemy can come from the very first shot, in a random order

HOW THIS FILE IS BUILT
    1. The 4 info lines the arcade shows in its list.
    2. Settings (numbers you can change to make the game easier or harder).
    3. The kinds of shot and a Shot class.
    4. The Game class: __init__ (start), update (move things), draw (paint).
    5. Drawing helpers for the neon glow.

    Every line marked  # >>> ARCADE NEEDS THIS  is something the arcade looks for.

WHY IT IS ALWAYS FAIR
    The game plans every shot ahead: it knows the exact moment each shot reaches the
    shield. Two shots that need the shield on DIFFERENT sides never arrive closer
    together than GAP seconds, so you always have time to turn.
"""
import math
import random

import pygame
import pygame.gfxdraw


# ======================================================================
# 1. INFO FOR THE ARCADE LIST
# >>> ARCADE NEEDS THIS: these 4 lines. Keep them simple: NAME = "TEXT"
# ======================================================================
TITLE = "CORE GUARD"
AUTHOR = "SANDER"
DESCRIPTION = "TURN YOUR SHIELD, BLOCK EVERY SHOT"
SCORE_NAME = "BLOCKS"
# optional: the modes (the first one is the normal game). The arcade keeps a top 10 for each.
MODES = "NORMAL, TURBO, RANDOM"


# ======================================================================
# 2. SETTINGS - change these numbers to change the game
# ======================================================================
W, H = 540, 960         # >>> ARCADE NEEDS THIS: the screen is 540 wide, 960 high

CX, CY = 270, 500       # the middle of the arena (where the core is)
GATE_R = 250            # shots come out of the gates at this distance
SHIELD_R = 64           # the shield's distance from the middle
CORE_R = 24             # the core's size
SWITCH_R = 165          # a swapper changes lane at this distance
BOUNCE_R = 195          # a bouncer flies back out to this distance
SLIDE_TIME = 0.3        # how long a swapper takes to slide to the next lane
WARN_TIME = 0.6         # a gate lights up this long before its shot comes out
LIVES = 3

START_SPEED = 150       # shot speed at the start (pixels per second)
MAX_SPEED = 265         # shots never get faster than this (before the kind's bonus)
SPEED_UP = 0.8          # extra speed per point

START_WAIT = 1.5        # seconds between two shots at the start
SHORTEST_WAIT = 0.42    # never less than this
WAIT_FACTOR = 0.988     # every point the wait gets this much shorter

START_GAP = 0.6         # time to turn between two shots from different sides
SMALLEST_GAP = 0.3      # never less than this
GAP_SHRINK = 0.004      # the gap gets this much shorter per point
SAME_LANE_GAP = 0.18    # two shots in the same lane stay this far apart

CHARGE_TIME = 0.9       # a charger waits this long at its gate before it dashes
FADE_OUT = 200          # a phantom fades out at this distance ...
FADE_IN = 125           # ... and comes back at this distance
PHANTOM_MIN = 0.25      # how much of a phantom you still see while it is faded
SHARD_DELAY = 0.5       # shards leave their gates this long after the splitter was blocked
SHARD_SPACING = 0.6     # the two shards arrive this far apart

# the modes: speed, wait and gap multiply the numbers above,
# ramp = how fast it gets harder (1.5 = every point counts as 1.5 points)
MODE_LIST = [mode.strip() for mode in MODES.split(",")]
MODE_SETTINGS = {
    "NORMAL": dict(speed=1.0, wait=1.0, gap=1.0, ramp=1.0, about="THE NORMAL GAME"),
    "TURBO":  dict(speed=1.3, wait=0.75, gap=0.9, ramp=1.5, about="FASTER AND HARDER"),
    "RANDOM": dict(speed=1.0, wait=1.0, gap=1.0, ramp=1.0, about="ANY ENEMY, FROM THE FIRST SHOT"),
}
RANDOM_WEIGHT = 3       # in RANDOM every enemy comes this often (all the same)


# colours (red, green, blue)
CYAN = (60, 240, 255)
PINK = (255, 60, 170)
PURPLE = (170, 90, 255)
GREEN = (80, 255, 140)
YELLOW = (255, 230, 70)
ORANGE = (255, 140, 40)
RED = (255, 50, 70)
BLUE = (90, 150, 255)
WHITE = (240, 240, 255)


MENU = ["PLAY GAME", "MODE", "HOW TO PLAY"]
MODE_COLOURS = {"NORMAL": CYAN, "TURBO": RED, "RANDOM": ORANGE}


def dim(colour, amount=0.3):
    """A darker version of a colour, for glows and lines."""
    return tuple(int(c * amount) for c in colour)


# ======================================================================
# 3. THE SHOTS
# speed = times the normal speed, size = radius, unlock = score it starts at,
# weight = how often it comes, hits = blocks needed
# ======================================================================
KINDS = {
    "dart":    dict(name="DART",    colour=PINK,   speed=1.0,  size=10, unlock=0,  weight=10, hits=1,
                    tip="BLOCK IT WITH YOUR SHIELD"),
    "heavy":   dict(name="HEAVY",   colour=PURPLE, speed=0.62, size=18, unlock=6,  weight=3,  hits=1,
                    tip="BIG AND SLOW"),
    "bouncer": dict(name="BOUNCER", colour=GREEN,  speed=0.9,  size=13, unlock=14, weight=3,  hits=2,
                    tip="BLOCK IT TWICE"),
    "streak":  dict(name="STREAK",  colour=YELLOW, speed=1.65, size=8,  unlock=25, weight=3,  hits=1,
                    tip="VERY FAST"),
    "swapper": dict(name="SWAPPER", colour=ORANGE, speed=0.9,  size=12, unlock=40, weight=3,  hits=1,
                    tip="CHANGES LANE: WATCH ITS ARROW"),
    "charger": dict(name="CHARGER", colour=RED,    speed=2.0,  size=12, unlock=55, weight=3,  hits=1,
                    tip="CHARGES AT ITS GATE, THEN DASHES"),
    "phantom": dict(name="PHANTOM", colour=BLUE,   speed=1.0,  size=11, unlock=70, weight=3,  hits=1,
                    tip="FADES OUT: REMEMBER ITS LANE"),
    "splitter": dict(name="SPLITTER", colour=WHITE, speed=0.8, size=15, unlock=85, weight=2,  hits=1,
                     tip="SPLITS INTO 2 SHARDS FROM THE SIDES"),
    # shards only come out of a splitter, so they are not in ORDER
    "shard":   dict(name="SHARD",   colour=WHITE,  speed=1.3,  size=7,  unlock=0,  weight=0,  hits=1,
                    tip=""),
}

ORDER = ["dart", "heavy", "bouncer", "streak", "swapper", "charger", "phantom", "splitter"]

# lanes: 0 = up, 1 = right, 2 = down, 3 = left
STICK = {"up": 0, "right": 1, "down": 2, "left": 3}


def lane_angle(lane):
    return -math.pi / 2 + lane * math.pi / 2


def spot(angle, dist):
    """The point at this angle and distance from the middle."""
    return (CX + math.cos(angle) * dist, CY + math.sin(angle) * dist)


class Shot:
    def __init__(self, kind, lane, speed, turn=0):
        self.kind = kind
        self.info = KINDS[kind]
        self.lane = lane                # the lane it hits the shield in
        self.turn = turn                # swapper: -1 or +1 (which way it turns)
        self.start_lane = (lane - turn) % 4
        self.speed = speed
        self.size = self.info["size"]
        self.hits_left = self.info["hits"]
        self.contact = SHIELD_R + 6 + self.size   # distance where it touches the shield
        self.due = 0                    # the moment it touches the shield
        self.out_since = None           # bouncer: the moment it bounced back
        self.parent = None              # shard: the splitter it comes from

    def travel_time(self):
        """Seconds from leaving the gate until it touches the shield."""
        time = (GATE_R - self.contact) / self.speed
        if self.kind == "swapper":
            time += SLIDE_TIME
        if self.kind == "charger":
            time += CHARGE_TIME
        return time

    def charge(self, now):
        """Charger: 0 when it comes out of its gate, 1 when it dashes."""
        dash = (GATE_R - self.contact) / self.speed
        return min(1, max(0, 1 - (self.due - now - dash) / CHARGE_TIME))

    def visible(self, dist):
        """Phantom: 1 = you see all of it, PHANTOM_MIN = almost gone."""
        if dist > FADE_OUT:
            part = (dist - FADE_OUT) / 20
        elif dist < FADE_IN:
            part = (FADE_IN - dist) / 20
        else:
            part = 0
        return PHANTOM_MIN + (1 - PHANTOM_MIN) * min(1, part)

    def bounce_time(self):
        """Seconds a bouncer needs to fly out and come back."""
        return 2 * (BOUNCE_R - self.contact) / self.speed

    def where(self, now):
        """Angle and distance from the middle at this moment."""
        left = self.due - now           # seconds until it touches the shield
        if self.out_since is not None:  # bouncer: out and back in again
            dist = self.contact + self.speed * min(now - self.out_since, left)
            return lane_angle(self.lane), dist
        if self.kind == "swapper":
            after = (SWITCH_R - self.contact) / self.speed
            if left > after + SLIDE_TIME:
                return lane_angle(self.start_lane), SWITCH_R + self.speed * (left - after - SLIDE_TIME)
            if left > after:
                part = 1 - (left - after) / SLIDE_TIME
                part = part * part * (3 - 2 * part)      # smooth start and stop
                return lane_angle(self.start_lane) + self.turn * math.pi / 2 * part, SWITCH_R
        if self.kind == "charger":      # waits just inside its gate
            return lane_angle(self.lane), min(GATE_R - 4, self.contact + self.speed * left)
        return lane_angle(self.lane), self.contact + self.speed * left

    def hit_time(self):
        """How long after 'due' an unblocked shot reaches the core."""
        return (self.contact - CORE_R - self.size) / self.speed


# ======================================================================
# 4. THE GAME
# >>> ARCADE NEEDS THIS: a class called Game with __init__, update and draw.
# ======================================================================
class Game:
    def __init__(self):
        self.score = 0           # >>> ARCADE NEEDS THIS: the arcade saves the top 10
        self.game_over = False   # >>> ARCADE NEEDS THIS: set True when the round ends

        self.state = "ready"     # "ready" (the menu), "playing" or "crashed"
        self.choice = 0          # which menu line is picked
        self.page = "menu"       # "menu" or "help" (HOW TO PLAY)
        self.time = 0            # for animations
        self.now = 0             # play time: shots are planned on this clock
        self.lives = LIVES
        self.shield = 0          # lane the shield points at
        self.shots = []          # shots on screen
        self.pending = []        # planned shots: [leave_time, shot]
        self.arrivals = []       # planned (time, lane) moments a shot touches the shield
        self.next_slot = 1.2     # earliest arrival for the next planned shot
        self.mode = MODE_LIST[0]  # >>> the arcade reads this to pick the right top 10
        self.settings = MODE_SETTINGS[self.mode]
        # optional: the arcade fills these in with the best score (and who got it) of
        # every mode, so the menu can show the score to beat. Empty = no scores yet.
        self.best_scores = {}    # mode -> best score, e.g. {"NORMAL": 184}
        self.best_names = {}     # mode -> who got it, e.g. {"NORMAL": "SANDER"}
        self.unlocked = ["dart"]  # the kinds that can come now
        self.seen = []           # the kinds that have come so far (for the list at the bottom)
        self.must_show = None    # a kind that just unlocked: plan it next
        self.banner = None       # (title, colour, tip, time left)
        self.flash = 0           # red flash after losing a life
        self.crash_time = 0
        self.sparks = []         # [x, y, speed_x, speed_y, life, colour]
        self.pops = []           # rings where a shot was blocked: [x, y, age, colour]
        self.shake = 0           # screen shake after a hit
        self.score_pop = 0       # the score glows brighter for a moment after a block
        self.shield_look = lane_angle(0)   # where the shield is drawn (turns smoothly)
        self.canvas = pygame.Surface((W, H))
        self.stars = [(random.uniform(0, W), random.uniform(0, H), random.uniform(0, math.tau))
                      for _ in range(80)]

        self.big_font = pygame.font.Font(None, 120)
        self.title_font = pygame.font.Font(None, 64)
        self.font = pygame.font.Font(None, 36)
        self.small_font = pygame.font.Font(None, 26)

    # ------------------------------------------------------------------
    # >>> ARCADE NEEDS THIS: update() runs 60 times a second.
    # ------------------------------------------------------------------
    def update(self, dt, pressed, held):
        self.time += dt
        if self.state == "ready":
            self.menu_input(pressed)
        else:
            self.steer(pressed, held)
        if self.state == "playing":
            self.now += dt
            self.plan_shots()
            self.launch_shots()
            self.move_shots()
            self.check_unlocks()
        elif self.state == "crashed":
            self.crash_time -= dt
            if self.crash_time <= 0:
                self.game_over = True    # >>> ARCADE NEEDS THIS: the round is over
        if self.banner:
            self.banner = self.banner[:3] + (self.banner[3] - dt,)
            if self.banner[3] <= 0:
                self.banner = None
        self.flash = max(0, self.flash - dt)
        self.animate(dt)

    def menu_input(self, pressed):
        """The menu: UP / DOWN chooses, B2 picks, LEFT / RIGHT changes the mode."""
        if self.mode not in MODE_LIST:
            self.mode = MODE_LIST[0]
        if self.page == "help":
            if pressed & {"button2", "left", "right"}:
                self.page = "menu"
            return
        if "up" in pressed:
            self.choice = (self.choice - 1) % len(MENU)
        if "down" in pressed:
            self.choice = (self.choice + 1) % len(MENU)
        item = MENU[self.choice]
        step = ("right" in pressed) - ("left" in pressed)
        if item == "MODE" and "button2" in pressed:
            step = 1
        if item == "MODE" and step:
            self.mode = MODE_LIST[(MODE_LIST.index(self.mode) + step) % len(MODE_LIST)]
        elif item == "PLAY GAME" and "button2" in pressed:
            self.start()
        elif item == "HOW TO PLAY" and "button2" in pressed:
            self.page = "help"

    def start(self):
        self.settings = MODE_SETTINGS[self.mode]
        if self.mode == "RANDOM":
            self.unlocked = list(ORDER)          # everything can come right away
        self.state = "playing"
        self.show_banner("GO!", MODE_COLOURS.get(self.mode, WHITE), "")

    def animate(self, dt):
        """Things that only change the look, not the game."""
        self.shake = max(0, self.shake - dt)
        self.score_pop = max(0, self.score_pop - dt * 4)
        if self.state == "ready":
            self.shield_look += dt * 1.6        # in the menu the shield circles around
        else:
            turn = (lane_angle(self.shield) - self.shield_look + math.pi) % math.tau - math.pi
            self.shield_look += turn * min(1, dt * 35)
        for pop in self.pops:
            pop[2] += dt
        self.pops = [pop for pop in self.pops if pop[2] < 0.25]
        self.move_sparks(dt)

    def steer(self, pressed, held):
        """The stick turns the shield. It stays where it is when you let go."""
        for name, lane in STICK.items():
            if name in pressed:
                self.shield = lane
                return
        names = [name for name, lane in STICK.items() if lane == self.shield]
        if names[0] not in held:
            for name, lane in STICK.items():
                if name in held:
                    self.shield = lane
                    return

    # --- difficulty: all of it is here -------------------------------
    def level(self):
        """How hard it is now: the score, but faster in TURBO."""
        return self.score * self.settings["ramp"]

    def base_speed(self):
        speed = self.settings["speed"]
        return min(MAX_SPEED * speed, (START_SPEED + self.level() * SPEED_UP) * speed)

    def wait(self):
        wait = self.settings["wait"]
        return max(SHORTEST_WAIT * wait, START_WAIT * wait * WAIT_FACTOR ** self.level())

    def gap(self):
        gap = self.settings["gap"]
        return max(SMALLEST_GAP * gap, (START_GAP - self.level() * GAP_SHRINK) * gap)

    def unlock_score(self, kind):
        """The score a kind of shot starts coming at (sooner in TURBO)."""
        return math.ceil(KINDS[kind]["unlock"] / self.settings["ramp"])

    def check_unlocks(self):
        for kind in ORDER:
            if kind not in self.unlocked and self.score >= self.unlock_score(kind):
                self.unlocked.append(kind)
                self.must_show = kind
                self.show_banner("NEW: " + KINDS[kind]["name"], KINDS[kind]["colour"],
                                 KINDS[kind]["tip"])

    def show_banner(self, title, colour, tip):
        self.banner = (title, colour, tip, 3.0)

    # --- planning: every shot gets a fixed arrival time ---------------
    def plan_shots(self):
        while self.next_slot < self.now + 3.0:
            self.plan_one()

    def pick_kind(self):
        if self.must_show:
            kind, self.must_show = self.must_show, None
            return kind
        weights = [KINDS[kind]["weight"] for kind in self.unlocked]
        if self.mode == "RANDOM":
            weights = [RANDOM_WEIGHT] * len(self.unlocked)
        return random.choices(self.unlocked, weights)[0]

    def plan_one(self):
        kind = self.pick_kind()
        lane = random.randrange(4)
        turn = random.choice((-1, 1)) if kind == "swapper" else 0
        shot = Shot(kind, lane, self.base_speed() * KINDS[kind]["speed"], turn)
        travel = shot.travel_time()
        touches = [(0, lane)]               # (seconds after due, lane) it touches the shield
        if kind == "bouncer":
            touches.append((shot.bounce_time(), lane))
        shards = []
        if kind == "splitter":
            # its 2 shards are planned now too, from the gates left and right of it
            sides = [(lane + 1) % 4, (lane - 1) % 4]
            random.shuffle(sides)
            for i, side in enumerate(sides):
                shard = Shot("shard", side, self.base_speed() * KINDS["shard"]["speed"])
                shard.parent = shot
                later = SHARD_DELAY + shard.travel_time() + i * SHARD_SPACING
                shards.append((later, shard))
                touches.append((later, side))

        due = max(self.next_slot, self.now + WARN_TIME + travel)
        while self.clashes(due, touches):
            due += 0.05
        shot.due = due
        for extra, touch_lane in touches:
            self.arrivals.append((due + extra, touch_lane))
        self.pending.append([due - travel, shot])
        for later, shard in shards:
            shard.due = due + later
            self.pending.append([shard.due - shard.travel_time(), shard])
        self.next_slot = due + self.wait() * random.uniform(0.85, 1.15)
        self.arrivals = [a for a in self.arrivals if a[0] > self.now - 1]

    def clashes(self, due, touches):
        gap = self.gap()
        for when, other_lane in self.arrivals:
            for extra, lane in touches:
                apart = abs(due + extra - when)
                if apart < SAME_LANE_GAP or (other_lane != lane and apart < gap):
                    return True
        return False

    def launch_shots(self):
        for plan in self.pending[:]:
            if plan[0] <= self.now:
                self.pending.remove(plan)
                self.shots.append(plan[1])
                kind = plan[1].kind
                if kind != "shard" and kind not in self.seen:
                    self.seen.append(kind)
                    if self.mode == "RANDOM":        # a new kind: say what it does
                        info = KINDS[kind]
                        self.show_banner("NEW: " + info["name"], info["colour"], info["tip"])

    # --- moving, blocking and getting hit -----------------------------
    def move_shots(self):
        for shot in self.shots[:]:
            if self.now < shot.due:
                continue
            if shot.lane == self.shield:
                self.block(shot)
            elif self.now >= shot.due + shot.hit_time():
                self.shots.remove(shot)
                # a splitter that got through doesn't break: its shards never come
                self.pending = [plan for plan in self.pending if plan[1].parent is not shot]
                self.lose_life(shot)
                if self.state != "playing":
                    return

    def block(self, shot):
        self.score += 1
        shot.hits_left -= 1
        x, y = spot(lane_angle(shot.lane), SHIELD_R + 6)
        self.make_sparks(x, y, 10, shot.info["colour"])
        self.make_sparks(x, y, 4, CYAN)
        self.pops.append([x, y, 0, shot.info["colour"]])
        self.score_pop = 1
        if shot.kind == "splitter":
            # pieces fly off to the two gates the shards will come from
            for plan in self.pending:
                if plan[1].parent is shot:
                    gx, gy = spot(lane_angle(plan[1].lane), GATE_R)
                    for _ in range(8):
                        speed = random.uniform(2.5, 4)
                        self.sparks.append([x, y, (gx - x) * speed, (gy - y) * speed,
                                            random.uniform(0.2, 0.3), WHITE])
        if shot.hits_left > 0:
            # bounce back out, as if it was blocked right on time (keeps the plan exact)
            shot.out_since = shot.due
            shot.due += shot.bounce_time()
        else:
            self.shots.remove(shot)

    def lose_life(self, shot):
        self.lives -= 1
        self.flash = 0.35
        self.shake = 0.35
        self.make_sparks(CX, CY, 20, shot.info["colour"], power=300)
        if self.lives <= 0:
            self.state = "crashed"
            self.crash_time = 1.5
            self.shake = 0.8
            for colour in (CYAN, PINK, YELLOW, WHITE):
                self.make_sparks(CX, CY, 14, colour, power=480)

    def make_sparks(self, x, y, count, colour, power=180):
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(power / 3, power)
            self.sparks.append([x, y, math.cos(angle) * speed, math.sin(angle) * speed,
                                random.uniform(0.3, 0.8), colour])

    def move_sparks(self, dt):
        for spark in self.sparks:
            spark[0] += spark[2] * dt
            spark[1] += spark[3] * dt
            spark[2] *= 0.96
            spark[3] *= 0.96
            spark[4] -= dt
        self.sparks = [spark for spark in self.sparks if spark[4] > 0]

    # ------------------------------------------------------------------
    # >>> ARCADE NEEDS THIS: draw() paints one picture on the screen.
    # ------------------------------------------------------------------
    def draw(self, screen):
        # while the screen shakes we paint on our own canvas and move it a bit
        canvas = self.canvas if self.shake > 0 else screen
        canvas.blit(background(), (0, 0))
        self.draw_stars(canvas)
        self.draw_arena(canvas)
        for shot in self.shots:
            self.draw_shot(canvas, shot)
        for x, y, age, colour in self.pops:
            pygame.draw.circle(canvas, colour, (int(x), int(y)), int(8 + age * 170), 3)
        if self.state != "crashed":
            self.draw_shield(canvas)
            self.draw_core(canvas)
        for x, y, _, _, life, colour in self.sparks:
            glow(canvas, dim(colour, 0.7), (x, y), 6 + life * 14)
            pygame.draw.circle(canvas, WHITE, (int(x), int(y)), 1 + int(life * 2))
        if canvas is not screen:
            screen.fill((0, 0, 0))
            power = self.shake * 26
            screen.blit(canvas, (random.uniform(-power, power), random.uniform(-power, power)))

        if self.flash > 0:
            light = self.flash / 0.35
            screen.fill((int(55 * light), 0, int(14 * light)), special_flags=pygame.BLEND_RGB_ADD)

        if self.state == "ready":
            self.draw_menu(screen)
            return
        self.draw_score(screen)
        if self.banner:
            title, colour, tip, left = self.banner
            if int(left * 4) % 2 == 0 or left < 2:
                self.write(screen, self.font, title, colour, 192)
            if tip:
                self.write(screen, self.small_font, tip, WHITE, 222, halo=False)
        self.draw_bottom(screen)

    def draw_menu(self, screen):
        """The menu before a round, on top of the arena."""
        shade = pygame.Surface((W, H))
        shade.fill((10, 6, 24))
        screen.blit(shade, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        bob = math.sin(self.time * 1.6) * 4
        self.write(screen, self.big_font, "CORE", CYAN, 105 + bob, glow_colour=CYAN)
        self.write(screen, self.big_font, "GUARD", PINK, 192 + bob, glow_colour=PINK)
        if self.page == "help":
            self.draw_how_to_play(screen)
            return
        for i, item in enumerate(MENU):
            label = item
            colour = WHITE
            if item == "MODE":
                label = "MODE   <  %s  >" % self.mode
                colour = MODE_COLOURS.get(self.mode, WHITE)
            self.draw_button(screen, label, colour, 628 + i * 74, i == self.choice)
        self.draw_best(screen)
        about = MODE_SETTINGS.get(self.mode, MODE_SETTINGS["NORMAL"])["about"]
        self.write(screen, self.small_font, "MODE: " + about, YELLOW, 866, halo=False)
        self.write(screen, self.small_font, "UP / DOWN : CHOOSE     B2 : OK", dim(WHITE, 0.7), 904, halo=False)
        self.write(screen, self.small_font, "LEFT / RIGHT : MODE", dim(WHITE, 0.7), 930, halo=False)

    def draw_best(self, screen):
        """The score to beat in the picked mode (the arcade tells us, see best_scores)."""
        best = self.best_scores.get(self.mode, 0)
        if best:
            self.write(screen, self.font, "BEST  %d" % best, YELLOW, 268)
            name = self.best_names.get(self.mode, "")
            if name:
                self.write(screen, self.small_font, name, MODE_COLOURS.get(self.mode, WHITE),
                           298, halo=False)
        else:
            self.write(screen, self.small_font, "NO BEST SCORE YET",
                       dim(YELLOW, 0.8), 268, halo=False)

    def draw_button(self, screen, label, colour, y, chosen):
        """One neon menu button."""
        rect = pygame.Rect(0, 0, 360, 56)
        rect.center = (W // 2, y)
        if chosen:
            pulse = 0.6 + 0.4 * math.sin(self.time * 5)
            glow(screen, dim(CYAN, 0.35 * pulse), (rect.left + 30, y), 60)
            glow(screen, dim(CYAN, 0.35 * pulse), (rect.right - 30, y), 60)
        pygame.draw.rect(screen, (16, 10, 40), rect, border_radius=16)
        pygame.draw.rect(screen, CYAN if chosen else (70, 50, 130), rect, 3 if chosen else 2,
                         border_radius=16)
        if chosen:
            x = rect.left - 26 + math.sin(self.time * 6) * 4
            pygame.draw.polygon(screen, YELLOW, [(x, y - 11), (x + 14, y), (x, y + 11)])
        self.write(screen, self.font, label, colour if chosen else dim(colour, 0.75), y,
                   halo=chosen)

    def draw_how_to_play(self, screen):
        """HOW TO PLAY: the rules and every enemy with its real look."""
        panel = pygame.Rect(18, 250, W - 36, 620)
        pygame.draw.rect(screen, (12, 8, 32), panel, border_radius=18)
        pygame.draw.rect(screen, (90, 60, 170), panel, 2, border_radius=18)
        self.write(screen, self.font, "HOW TO PLAY", YELLOW, 282)
        self.write(screen, self.small_font, "STICK: TURN YOUR SHIELD   BLOCK = 1 POINT", WHITE, 318,
                   halo=False)
        self.write(screen, self.small_font, "A SHOT THAT GETS THROUGH COSTS A LIFE (3)", WHITE, 344,
                   halo=False)
        for i, kind in enumerate(ORDER):
            info = KINDS[kind]
            y = 392 + i * 58
            draw_shape(screen, kind, 72, y, math.pi, min(info["size"], 12), info["hits"], 0, self.time)
            self.write_left(screen, self.font, info["name"], info["colour"], 112, y - 11)
            self.write_left(screen, self.small_font, info["tip"], dim(WHITE, 0.85), 112, y + 13)
        self.write(screen, self.small_font, "B2 : BACK", dim(WHITE, 0.7), 930, halo=False)

    def write_left(self, screen, font, text, colour, x, y):
        image = font.render(text, True, colour)
        screen.blit(image, image.get_rect(midleft=(x, y)))

    def write(self, screen, font, text, colour, y, halo=True, x=W // 2, glow_colour=None):
        """Neon text in the middle of the screen at height y (with a soft glow)."""
        image, shine = neon_text(font, text, colour, glow_colour)
        if halo:
            screen.blit(shine, shine.get_rect(center=(x, y)), special_flags=pygame.BLEND_RGB_ADD)
        screen.blit(image, image.get_rect(center=(x, y)))

    def draw_score(self, screen):
        image, shine = neon_text(self.big_font, str(self.score), WHITE, PINK)
        # just after a block the glow flares up for a moment
        for _ in range(1 + int(self.score_pop * 2.5)):
            screen.blit(shine, shine.get_rect(center=(W // 2, 95)), special_flags=pygame.BLEND_RGB_ADD)
        screen.blit(image, image.get_rect(center=(W // 2, 95)))
        label = SCORE_NAME if self.mode == MODE_LIST[0] else SCORE_NAME + "  -  " + self.mode
        self.write(screen, self.small_font, label, dim(WHITE, 0.55), 152, halo=False)

    def draw_stars(self, screen):
        for x, y, phase in self.stars:
            light = int(70 + 60 * math.sin(self.time * 2 + phase))
            screen.set_at((int(x), int(y)), (light, light, min(255, light + 60)))

    def draw_arena(self, screen):
        # the shield's orbit and the outer ring with three turning pieces
        pygame.draw.circle(screen, (26, 40, 80), (CX, CY), SHIELD_R, 1)
        pygame.draw.circle(screen, (46, 26, 92), (CX, CY), GATE_R, 2)
        for i in range(3):
            a = self.time * 0.35 + i * math.tau / 3
            pygame.draw.lines(screen, (120, 70, 220), False, arc_points(a, a + 0.55, GATE_R, 8), 3)
        # which gates are about to fire, and in what colour
        warning = {}
        for leave, shot in self.pending:
            if leave - WARN_TIME <= self.now:
                warning[shot.start_lane] = shot.info["colour"]
        for lane in range(4):
            self.draw_lane(screen, lane, warning.get(lane))

    def draw_lane(self, screen, lane, colour):
        angle = lane_angle(lane)
        ix, iy = -math.cos(angle), -math.sin(angle)     # pointing inward
        px, py = -iy, ix                                 # sideways
        rail = dim(colour, 0.55) if colour else (38, 24, 78)
        near, far = spot(angle, SHIELD_R + 24), spot(angle, GATE_R - 28)
        for side in (-8, 8):
            pygame.draw.aaline(screen, rail, (near[0] + px * side, near[1] + py * side),
                               (far[0] + px * side, far[1] + py * side))
        gx, gy = spot(angle, GATE_R)
        if colour:
            # chevrons run down the lane: "something is coming here!"
            for k in range(4):
                d = GATE_R - 34 - (self.time * 300 + k * 44) % 176
                cx, cy = spot(angle, d)
                pygame.draw.lines(screen, colour, False, [
                    (cx - ix * 4 + px * 9, cy - iy * 4 + py * 9), (cx + ix * 5, cy + iy * 5),
                    (cx - ix * 4 - px * 9, cy - iy * 4 - py * 9)], 3)
            pulse = abs(math.sin(self.time * 12))
            glow(screen, dim(colour, 0.75), (gx, gy), 60)
            smooth_circle(screen, dim(colour, 0.3), (gx, gy), 19)
            smooth_circle(screen, colour, (gx, gy), 19, 3)
            smooth_circle(screen, WHITE, (gx, gy), 4 + pulse * 6)
        else:
            smooth_circle(screen, (12, 7, 30), (gx, gy), 19)
            smooth_circle(screen, (70, 40, 130), (gx, gy), 19, 2)
        spin = self.time * (4 if colour else 0.8)
        for i in range(3):
            a = spin + i * math.tau / 3
            points = [(gx + math.cos(a + j * 0.2) * 24, gy + math.sin(a + j * 0.2) * 24) for j in range(5)]
            pygame.draw.lines(screen, colour or (110, 70, 200), False, points, 2)

    def draw_core(self, screen):
        colour = RED if self.flash > 0 else CYAN
        pulse = math.sin(self.time * 4)
        glow(screen, dim(colour, 0.5), (CX, CY), 84 + pulse * 6)
        ball = shiny_ball(CORE_R, colour)
        screen.blit(ball, ball.get_rect(center=(CX, CY)))
        for i in range(3):
            a = -self.time * 2.2 + i * math.tau / 3
            points = arc_points(a, a + 1.4, CORE_R - 3, 8)
            pygame.draw.lines(screen, colour, False, points, 3)
            pygame.draw.aalines(screen, colour, False, points)
        glow(screen, (160, 200, 230), (CX, CY), 24)
        smooth_circle(screen, WHITE, (CX, CY), 7 + pulse * 1.5)

    def draw_shield(self, screen):
        angle = self.shield_look
        reach = 0.8
        steps = 8
        for i in range(steps + 1):
            glow(screen, (8, 52, 66), spot(angle - reach + 2 * reach * i / steps, SHIELD_R), 30)
        outer = arc_points(angle - reach, angle + reach, SHIELD_R + 5, steps * 2)
        inner = arc_points(angle + reach, angle - reach, SHIELD_R - 5, steps * 2)
        smooth_polygon(screen, dim(CYAN, 0.75), outer + inner)
        inner_band = (arc_points(angle - reach, angle + reach, SHIELD_R + 3, steps * 2)
                      + arc_points(angle + reach, angle - reach, SHIELD_R - 3, steps * 2))
        smooth_polygon(screen, CYAN, inner_band)
        middle = arc_points(angle - reach, angle + reach, SHIELD_R, steps * 2)
        pygame.draw.lines(screen, WHITE, False, middle, 2)
        pygame.draw.aalines(screen, WHITE, False, middle)
        for end in (angle - reach, angle + reach):
            glow(screen, dim(CYAN, 0.8), spot(end, SHIELD_R), 20)
            smooth_circle(screen, WHITE, spot(end, SHIELD_R), 6)

    def draw_shot(self, screen, shot):
        angle, dist = shot.where(self.now)
        if dist > GATE_R + 2:
            return
        colour = shot.info["colour"]
        power = 1                       # phantom: how visible, charger: how charged
        if shot.kind == "phantom":
            power = round(shot.visible(dist), 1)
        elif shot.kind == "charger":
            power = round(shot.charge(self.now), 1)
        x, y = spot(angle, dist)
        if shot.kind == "charger" and power < 1:
            # charging up: it shakes and its glow grows
            x += random.uniform(-2, 2) * power
            y += random.uniform(-2, 2) * power
            glow(screen, dim(colour, 0.3 + 0.6 * power), (x, y), shot.size * (2 + 2 * power))
        elif power >= 1:
            # a fading trail: where the shot was a moment ago
            for k in range(1, 6):
                old_angle, old_dist = shot.where(self.now - k * 0.022)
                if old_dist <= GATE_R:
                    glow(screen, dim(colour, 0.5 - k * 0.08), spot(old_angle, old_dist), shot.size + 10 - k)
            glow(screen, dim(colour, 0.8), (x, y), shot.size * 3)
        arrow = 0
        if shot.kind == "swapper" and shot.due - self.now > (SWITCH_R - shot.contact) / shot.speed:
            arrow = shot.turn
        draw_shape(screen, shot.kind, x, y, angle, shot.size, shot.hits_left, arrow, self.time, power)

    def draw_bottom(self, screen):
        if self.state == "ready":
            return
        # lives
        for i in range(LIVES):
            x = int(CX + (i - (LIVES - 1) / 2) * 40)
            if i < self.lives:
                glow(screen, dim(CYAN, 0.6), (x, 800), 26)
                pygame.draw.circle(screen, CYAN, (x, 800), 9)
                pygame.draw.circle(screen, WHITE, (x, 800), 4)
            else:
                pygame.draw.circle(screen, (60, 40, 90), (x, 800), 9, 2)
        # the shots you have seen so far, each with its real look (2 rows of 4)
        for i, kind in enumerate(self.seen):
            row, column = divmod(i, 4)
            in_row = min(4, len(self.seen) - row * 4)
            x = W / 2 + (column - (in_row - 1) / 2) * 128
            y = 850 + row * 52
            info = KINDS[kind]
            draw_shape(screen, kind, x - 6, y, math.pi, min(info["size"], 11), info["hits"], 0, self.time)
            self.write(screen, self.small_font, info["name"], info["colour"], y + 24, halo=False, x=int(x))
        for kind in ORDER:
            if kind not in self.unlocked:
                self.write(screen, self.small_font, "NEXT AT %d" % self.unlock_score(kind),
                           dim(WHITE, 0.45), 948 if len(self.seen) > 4 else 910, halo=False)
                break


# ======================================================================
# 5. DRAWING HELPERS: soft neon light
# A glow is a picture of a soft light: bright in the middle, black at the edge.
# ADDING it to the screen (BLEND_RGB_ADD) makes things look like they shine.
# Pictures are made once and kept in CACHE, so drawing stays fast.
# ======================================================================
CACHE = {}


def glow(screen, colour, pos, radius):
    radius = max(4, int(radius) // 4 * 4)       # only a few sizes, so we can keep them
    key = ("glow", colour, radius)
    if key not in CACHE:
        image = pygame.Surface((radius * 2, radius * 2))
        for r in range(radius, 0, -2):
            light = (1 - r / radius) ** 2
            pygame.draw.circle(image, tuple(int(c * light) for c in colour), (radius, radius), r)
        CACHE[key] = image
    screen.blit(CACHE[key], (int(pos[0]) - radius, int(pos[1]) - radius),
                special_flags=pygame.BLEND_RGB_ADD)


def neon_text(font, text, colour, halo_colour=None):
    """The text, plus a blurry copy of it to add as a glow."""
    key = ("text", id(font), text, colour, halo_colour)
    if key not in CACHE:
        if len(CACHE) > 400:
            for old in [k for k in CACHE if k[0] == "text"]:
                del CACHE[old]
        image = font.render(text, True, colour)
        shine = font.render(text, True, dim(halo_colour or colour, 0.8), (0, 0, 0))
        size = shine.get_size()
        pad = pygame.Surface((size[0] + 24, size[1] + 24))
        pad.blit(shine, (12, 12))
        small = pygame.transform.smoothscale(pad, (pad.get_width() // 8, pad.get_height() // 8))
        CACHE[key] = (image, pygame.transform.smoothscale(small, pad.get_size()))
    return CACHE[key]


def background():
    """The still part of the background, painted once."""
    if "background" not in CACHE:
        image = pygame.Surface((W, H))
        for y in range(0, H, 4):
            t = y / H
            image.fill((int(12 - 6 * t), int(5 - 2 * t), int(30 - 14 * t)), (0, y, W, 4))
        glow(image, (40, 12, 70), (CX, CY), 380)
        glow(image, (8, 26, 46), (CX, CY), 170)
        for r in range(100, 600, 56):
            pygame.draw.circle(image, (24, 15, 52), (CX, CY), r, 1)
        for i in range(16):
            a = i * math.tau / 16 + math.pi / 16          # between the lanes
            pygame.draw.aaline(image, (22, 13, 46), spot(a, 100), spot(a, 640))
        CACHE["background"] = image
    return CACHE["background"]


def arc_points(start, end, dist, steps):
    """Points along a piece of a circle around the middle."""
    return [spot(start + (end - start) * i / steps, dist) for i in range(steps + 1)]


def draw_shape(screen, kind, x, y, angle, size, hits, arrow, time, power=1):
    """One shot's own look. angle = the lane it is in (it points to the middle).
    power: how visible a phantom is, or how far a charger has charged."""
    colour = KINDS[kind]["colour"]
    ix, iy = -math.cos(angle), -math.sin(angle)     # pointing inward
    px, py = -iy, ix                                 # sideways

    def at(forward, sideways):
        return (x + ix * forward + px * sideways, y + iy * forward + py * sideways)

    if kind == "dart":
        points = [at(size * 1.6, 0), at(-size, size), at(-size * 0.3, 0), at(-size, -size)]
        smooth_polygon(screen, colour, points)
        pygame.draw.polygon(screen, WHITE, [at(size * 1.1, 0), at(-size * 0.2, size * 0.4),
                                            at(-size * 0.2, -size * 0.4)])
    elif kind == "heavy":
        smooth_circle(screen, (44, 16, 80), (x, y), size)
        smooth_circle(screen, colour, (x, y), size, 4)
        for i in range(4):                       # turning spikes
            a = time * 2 + i * math.pi / 2
            tip = (x + math.cos(a) * (size + 6), y + math.sin(a) * (size + 6))
            pygame.draw.line(screen, colour, (x + math.cos(a) * size, y + math.sin(a) * size), tip, 3)
        smooth_circle(screen, WHITE, (x, y), size // 3)
    elif kind == "bouncer":
        smooth_circle(screen, (10, 54, 32), (x, y), size)
        smooth_circle(screen, colour, (x, y), size, 3)
        pygame.draw.lines(screen, colour, False, [
            (x + math.cos(time * 5 + j * 0.25) * (size + 5), y + math.sin(time * 5 + j * 0.25) * (size + 5))
            for j in range(7)], 2)
        for i in range(hits):                    # one dot per block still needed
            pygame.draw.circle(screen, WHITE, [int(v) for v in at(0, (i - (hits - 1) / 2) * 9)], 3)
    elif kind == "streak":
        pygame.draw.line(screen, dim(colour, 0.7), at(0, 0), at(-size * 4, 0), 5)
        points = [at(size * 2.2, 0), at(0, size * 0.8), at(-size * 1.6, 0), at(0, -size * 0.8)]
        smooth_polygon(screen, colour, points)
        pygame.draw.polygon(screen, WHITE, [at(size * 1.4, 0), at(0, size * 0.35), at(-size * 0.6, 0),
                                            at(0, -size * 0.35)])
    elif kind == "charger":
        points = [at(size * 1.5, 0), at(-size * 0.2, size * 1.2), at(-size, size * 0.5),
                  at(-size, -size * 0.5), at(-size * 0.2, -size * 1.2)]
        smooth_polygon(screen, (80, 10, 20), points)
        smooth_polygon(screen, colour, points, 3)
        pygame.draw.circle(screen, WHITE, [int(v) for v in at(size * 0.2, 0)], 3 + int(power * 2))
        if power < 1:
            # the charge ring closes in; when it touches the shot, it dashes
            smooth_circle(screen, colour, (x, y), int(size + 4 + 16 * (1 - power)), 2)
    elif kind == "phantom":
        body = dim(colour, power)
        smooth_circle(screen, dim(colour, 0.25 * power), (x, y), size)
        smooth_circle(screen, body, (x, y), size, 2)
        for side in (-1, 1):                     # little tails behind it, and two eyes
            pygame.draw.line(screen, body, at(-size * 0.6, side * size * 0.6),
                             at(-size * 1.8, side * size * (0.6 + 0.3 * math.sin(time * 12))), 2)
            pygame.draw.circle(screen, dim(WHITE, power), [int(v) for v in at(size * 0.25, side * 4)], 2)
    elif kind == "splitter":
        for side in (-1, 1):                     # two halves with a crack between them
            half = [at(size, side * 2), at(0, side * (size + 2)), at(-size, side * 2)]
            smooth_polygon(screen, (60, 60, 80), half)
            smooth_polygon(screen, colour, half, 2)
        pygame.draw.line(screen, RED, at(size * 0.8, 0), at(-size * 0.8, 0), 2)
    elif kind == "shard":
        points = [at(size * 1.6, 0), at(-size, size), at(-size, -size)]
        smooth_polygon(screen, colour, points)
        smooth_polygon(screen, CYAN, points, 1)
    elif kind == "swapper":
        points = [at(size, 0), at(0, size), at(-size, 0), at(0, -size)]
        smooth_polygon(screen, (70, 34, 6), points)
        smooth_polygon(screen, colour, points, 3)
        smooth_circle(screen, WHITE, (x, y), 3)
        if arrow:
            # an arrow on the side it will turn to
            bob = 5 + abs(math.sin(time * 10)) * 5
            base = -arrow * (size + bob)
            tip = at(0, base - arrow * 12)
            smooth_polygon(screen, WHITE, [tip, at(8, base), at(-8, base)])


# ======================================================================
# 6. SMOOTH SHAPES
# pygame.draw makes stair-step edges; gfxdraw can draw a soft (anti-aliased)
# edge around them, so shapes look smooth.
# ======================================================================
def smooth_polygon(screen, colour, points, width=0):
    pygame.draw.polygon(screen, colour, points, width)
    pygame.gfxdraw.aapolygon(screen, [(int(round(x)), int(round(y))) for x, y in points], colour)


def smooth_circle(screen, colour, pos, radius, width=0):
    x, y, r = int(round(pos[0])), int(round(pos[1])), max(1, int(round(radius)))
    pygame.draw.circle(screen, colour, (x, y), r, width)
    pygame.gfxdraw.aacircle(screen, x, y, r, colour)
    if width > 1:
        pygame.gfxdraw.aacircle(screen, x, y, r - width + 1, colour)


def shiny_ball(radius, colour):
    """A ball lit from the top left (painted 3 times bigger, then shrunk = smooth)."""
    key = ("ball", radius, colour)
    if key not in CACHE:
        big = pygame.Surface((radius * 6, radius * 6), pygame.SRCALPHA)
        c = radius * 3
        for r in range(radius * 3, 0, -1):
            f = r / (radius * 3)
            shade = tuple(int(8 + v * 0.35 * (1 - f) ** 1.5) for v in colour)
            pygame.draw.circle(big, shade, (c - int((1 - f) * radius), c - int((1 - f) * radius)), r)
        pygame.draw.circle(big, dim(colour, 0.8), (c, c), radius * 3, 4)
        CACHE[key] = pygame.transform.smoothscale(big, (radius * 2, radius * 2))
    return CACHE[key]
