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

UPGRADES
    Now and then a WHITE GIFT flies in. Block it and you get an upgrade
    (missing a gift doesn't cost a life):
    WIDE SHIELD    for a few seconds the shield covers 3 sides
    SLOW TIME      for a few seconds everything moves slower
    SHOCKWAVE      a charge: press BUTTON 2 to blast away every shot on screen
    EXTRA LIFE     one more life (5 at most)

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


# ======================================================================
# 1. INFO FOR THE ARCADE LIST
# >>> ARCADE NEEDS THIS: these 4 lines. Keep them simple: NAME = "TEXT"
# ======================================================================
TITLE = "CORE GUARD"
AUTHOR = "ICT ACADEMIE"
DESCRIPTION = "TURN YOUR SHIELD, BLOCK EVERY SHOT"
SCORE_NAME = "BLOCKS"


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

FIRST_GIFT = 10         # the first gift comes at this score
GIFT_EVERY = (20, 30)   # then one every 20 to 30 points
WIDE_TIME = 8           # seconds the wide shield lasts
SLOW_TIME = 6           # seconds slow time lasts
SLOW_FACTOR = 0.6       # how fast things move during slow time
MAX_LIVES = 5
MAX_WAVES = 2           # shockwave charges you can keep

# colours (red, green, blue)
CYAN = (60, 240, 255)
PINK = (255, 60, 170)
PURPLE = (170, 90, 255)
GREEN = (80, 255, 140)
YELLOW = (255, 230, 70)
ORANGE = (255, 140, 40)
RED = (255, 50, 70)
WHITE = (240, 240, 255)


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
}
# the gift is not in ORDER: it isn't unlocked like the others, it comes now and then
KINDS["gift"] = dict(name="GIFT", colour=WHITE, speed=0.8, size=13, unlock=FIRST_GIFT, weight=0,
                     hits=1, tip="BLOCK IT FOR AN UPGRADE")

UPGRADES = {
    "wide":  dict(name="WIDE SHIELD", colour=CYAN,   tip="YOUR SHIELD COVERS 3 SIDES"),
    "slow":  dict(name="SLOW TIME",   colour=PURPLE, tip="EVERYTHING MOVES SLOWER"),
    "wave":  dict(name="SHOCKWAVE",   colour=YELLOW, tip="PRESS BUTTON 2 TO CLEAR THE SCREEN"),
    "life":  dict(name="EXTRA LIFE",  colour=GREEN,  tip="ONE MORE LIFE"),
}

ORDER = ["dart", "heavy", "bouncer", "streak", "swapper"]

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

    def travel_time(self):
        """Seconds from leaving the gate until it touches the shield."""
        time = (GATE_R - self.contact) / self.speed
        if self.kind == "swapper":
            time += SLIDE_TIME
        return time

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

        self.state = "ready"     # "ready", "playing" or "crashed"
        self.time = 0            # for animations
        self.now = 0             # play time: shots are planned on this clock
        self.lives = LIVES
        self.shield = 0          # lane the shield points at
        self.shots = []          # shots on screen
        self.pending = []        # planned shots: [leave_time, shot]
        self.arrivals = []       # planned (time, lane) moments a shot touches the shield
        self.next_slot = 1.2     # earliest arrival for the next planned shot
        self.unlocked = ["dart"]
        self.must_show = None    # a kind that just unlocked: plan it next
        self.banner = None       # (title, colour, tip, time left)
        self.next_gift = FIRST_GIFT
        self.gift_ready = False  # True = the next planned shot is a gift
        self.wide_time = 0       # seconds of wide shield left
        self.slow_time = 0       # seconds of slow time left
        self.waves = 0           # shockwave charges
        self.rings = []          # shockwave rings on screen: [radius, colour]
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
        self.steer(pressed, held)
        if self.state == "ready":
            if pressed:
                self.state = "playing"
        elif self.state == "playing":
            # slow time: the shots' clock runs slower, so the plan stays fair
            self.now += dt * (SLOW_FACTOR if self.slow_time > 0 else 1)
            self.wide_time = max(0, self.wide_time - dt)
            self.slow_time = max(0, self.slow_time - dt)
            if "button2" in pressed and self.waves > 0:
                self.shockwave()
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
        for ring in self.rings:
            ring[0] += 900 * dt
        self.rings = [ring for ring in self.rings if ring[0] < GATE_R + 60]
        self.flash = max(0, self.flash - dt)
        self.animate(dt)

    def animate(self, dt):
        """Things that only change the look, not the game."""
        self.shake = max(0, self.shake - dt)
        self.score_pop = max(0, self.score_pop - dt * 4)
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
    def base_speed(self):
        return min(MAX_SPEED, START_SPEED + self.score * SPEED_UP)

    def wait(self):
        return max(SHORTEST_WAIT, START_WAIT * WAIT_FACTOR ** self.score)

    def gap(self):
        return max(SMALLEST_GAP, START_GAP - self.score * GAP_SHRINK)

    def check_unlocks(self):
        for kind in ORDER:
            if kind not in self.unlocked and self.score >= KINDS[kind]["unlock"]:
                self.unlocked.append(kind)
                self.must_show = kind
                self.show_banner("NEW: " + KINDS[kind]["name"], KINDS[kind]["colour"],
                                 KINDS[kind]["tip"])
        if self.score >= self.next_gift:
            self.gift_ready = True
            self.next_gift += random.randint(*GIFT_EVERY)

    def show_banner(self, title, colour, tip):
        self.banner = (title, colour, tip, 3.0)

    # --- planning: every shot gets a fixed arrival time ---------------
    def plan_shots(self):
        while self.next_slot < self.now + 3.0:
            self.plan_one()

    def pick_kind(self):
        if self.gift_ready:
            self.gift_ready = False
            return "gift"
        if self.must_show:
            kind, self.must_show = self.must_show, None
            return kind
        weights = [KINDS[kind]["weight"] for kind in self.unlocked]
        return random.choices(self.unlocked, weights)[0]

    def plan_one(self):
        kind = self.pick_kind()
        lane = random.randrange(4)
        turn = random.choice((-1, 1)) if kind == "swapper" else 0
        shot = Shot(kind, lane, self.base_speed() * KINDS[kind]["speed"], turn)
        travel = shot.travel_time()
        touches = [0]                       # moments (after due) it touches the shield
        if kind == "bouncer":
            touches.append(shot.bounce_time())

        due = max(self.next_slot, self.now + WARN_TIME + travel)
        while self.clashes(due, touches, lane):
            due += 0.05
        shot.due = due
        for extra in touches:
            self.arrivals.append((due + extra, lane))
        self.pending.append([due - travel, shot])
        self.next_slot = due + self.wait() * random.uniform(0.85, 1.15)
        self.arrivals = [a for a in self.arrivals if a[0] > self.now - 1]

    def clashes(self, due, touches, lane):
        gap = self.gap()
        for when, other_lane in self.arrivals:
            for extra in touches:
                apart = abs(due + extra - when)
                if apart < SAME_LANE_GAP or (other_lane != lane and apart < gap):
                    return True
        return False

    def launch_shots(self):
        for plan in self.pending[:]:
            if plan[0] <= self.now:
                self.pending.remove(plan)
                self.shots.append(plan[1])

    # --- moving, blocking and getting hit -----------------------------
    def move_shots(self):
        for shot in self.shots[:]:
            if self.now < shot.due:
                continue
            if self.covers(shot.lane):
                self.block(shot)
            elif self.now >= shot.due + shot.hit_time():
                self.shots.remove(shot)
                if shot.kind == "gift":      # a missed gift just pops
                    self.make_sparks(CX, CY, 10, WHITE)
                    continue
                self.lose_life(shot)
                if self.state != "playing":
                    return

    def covers(self, lane):
        """Does the shield block this lane? (wide shield: all but the back)"""
        if self.wide_time > 0:
            return lane != (self.shield + 2) % 4
        return lane == self.shield

    def block(self, shot):
        self.score += 1
        if shot.kind == "gift":
            self.give_upgrade()
        shot.hits_left -= 1
        x, y = spot(lane_angle(shot.lane), SHIELD_R + 6)
        self.make_sparks(x, y, 10, shot.info["colour"])
        self.make_sparks(x, y, 4, CYAN)
        self.pops.append([x, y, 0, shot.info["colour"]])
        self.score_pop = 1
        if shot.hits_left > 0:
            # bounce back out, as if it was blocked right on time (keeps the plan exact)
            shot.out_since = shot.due
            shot.due += shot.bounce_time()
        else:
            self.shots.remove(shot)

    def give_upgrade(self):
        choices = ["wide", "slow"]
        if self.waves < MAX_WAVES:
            choices.append("wave")
        if self.lives < MAX_LIVES:
            choices += ["life"] * (2 if self.lives == 1 else 1)
        upgrade = random.choice(choices)
        if upgrade == "wide":
            self.wide_time = WIDE_TIME
        elif upgrade == "slow":
            self.slow_time = SLOW_TIME
        elif upgrade == "wave":
            self.waves += 1
        else:
            self.lives += 1
        info = UPGRADES[upgrade]
        self.show_banner(info["name"], info["colour"], info["tip"])
        self.make_sparks(CX, CY, 24, info["colour"], power=320)

    def shockwave(self):
        """Button 2: every shot on screen is blasted away, 1 point each."""
        self.waves -= 1
        self.rings.append([SHIELD_R, YELLOW])
        self.rings.append([SHIELD_R - 40, WHITE])
        for shot in self.shots:
            x, y = spot(*shot.where(self.now))
            self.make_sparks(x, y, 10, shot.info["colour"], power=240)
            if shot.kind == "gift":
                self.give_upgrade()
            self.score += 1
        self.shots = []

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
        for radius, colour in self.rings:
            if radius > 0:
                glow(canvas, dim(colour, 0.5), (CX, CY - radius), 40)
                pygame.draw.circle(canvas, colour, (CX, CY), int(radius), 5)
                pygame.draw.circle(canvas, WHITE, (CX, CY), int(radius), 1)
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
        elif self.slow_time > 0:
            screen.fill((12, 0, 24), special_flags=pygame.BLEND_RGB_ADD)
            pygame.draw.rect(screen, PURPLE, (0, 0, W, H), 3)

        self.draw_score(screen)
        if self.banner:
            title, colour, tip, left = self.banner
            if int(left * 4) % 2 == 0 or left < 2:
                self.write(screen, self.font, title, colour, 192)
            self.write(screen, self.small_font, tip, WHITE, 222, halo=False)
        self.draw_bottom(screen)
        if self.state == "ready":
            self.draw_help(screen)

    def draw_help(self, screen):
        self.write(screen, self.title_font, "CORE GUARD", CYAN, 205)
        if int(self.time * 2) % 2 == 0:
            self.write(screen, self.font, "PRESS ANY BUTTON", YELLOW, 790)
        self.write(screen, self.small_font, "STICK TURNS YOUR SHIELD", WHITE, 830, halo=False)
        self.write(screen, self.small_font, "BLOCK THE SHOTS FROM THE 4 GATES", WHITE, 858, halo=False)

    def write(self, screen, font, text, colour, y, halo=True, x=W // 2):
        """Neon text in the middle of the screen at height y (with a soft glow)."""
        image, shine = neon_text(font, text, colour)
        if halo:
            screen.blit(shine, shine.get_rect(center=(x, y)), special_flags=pygame.BLEND_RGB_ADD)
        screen.blit(image, image.get_rect(center=(x, y)))

    def draw_score(self, screen):
        image, shine = neon_text(self.big_font, str(self.score), WHITE, PINK)
        # just after a block the glow flares up for a moment
        for _ in range(1 + int(self.score_pop * 2.5)):
            screen.blit(shine, shine.get_rect(center=(W // 2, 95)), special_flags=pygame.BLEND_RGB_ADD)
        screen.blit(image, image.get_rect(center=(W // 2, 95)))
        self.write(screen, self.small_font, SCORE_NAME, dim(WHITE, 0.55), 152, halo=False)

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
            pygame.draw.circle(screen, dim(colour, 0.3), (int(gx), int(gy)), 19)
            pygame.draw.circle(screen, colour, (int(gx), int(gy)), 19, 3)
            pygame.draw.circle(screen, WHITE, (int(gx), int(gy)), int(4 + pulse * 6))
        else:
            pygame.draw.circle(screen, (12, 7, 30), (int(gx), int(gy)), 19)
            pygame.draw.circle(screen, (70, 40, 130), (int(gx), int(gy)), 19, 2)
        spin = self.time * (4 if colour else 0.8)
        for i in range(3):
            a = spin + i * math.tau / 3
            points = [(gx + math.cos(a + j * 0.2) * 24, gy + math.sin(a + j * 0.2) * 24) for j in range(5)]
            pygame.draw.lines(screen, colour or (110, 70, 200), False, points, 2)

    def draw_core(self, screen):
        colour = RED if self.flash > 0 else CYAN
        pulse = math.sin(self.time * 4)
        glow(screen, dim(colour, 0.5), (CX, CY), 84 + pulse * 6)
        pygame.draw.circle(screen, (8, 22, 42), (CX, CY), CORE_R)
        for i in range(3):
            a = -self.time * 2.2 + i * math.tau / 3
            pygame.draw.lines(screen, colour, False, arc_points(a, a + 1.4, CORE_R - 3, 8), 3)
        glow(screen, (160, 200, 230), (CX, CY), 24)
        pygame.draw.circle(screen, WHITE, (CX, CY), int(7 + pulse * 1.5))

    def draw_shield(self, screen):
        angle = self.shield_look
        reach = 0.8
        if self.wide_time > 0:
            reach = 0.8 + math.pi / 2       # covers the two side lanes too
            if self.wide_time < 2 and int(self.wide_time * 8) % 2 == 0:
                reach = 0.8                 # blinks when it is about to run out
        steps = 8 if reach < 1 else 22
        for i in range(steps + 1):
            glow(screen, (8, 52, 66), spot(angle - reach + 2 * reach * i / steps, SHIELD_R), 30)
        outer = arc_points(angle - reach, angle + reach, SHIELD_R + 5, steps * 2)
        inner = arc_points(angle + reach, angle - reach, SHIELD_R - 5, steps * 2)
        pygame.draw.polygon(screen, CYAN, outer + inner)
        pygame.draw.lines(screen, WHITE, False, arc_points(angle - reach, angle + reach, SHIELD_R, steps * 2), 3)
        for end in (angle - reach, angle + reach):
            x, y = spot(end, SHIELD_R)
            pygame.draw.circle(screen, WHITE, (int(x), int(y)), 6)

    def draw_shot(self, screen, shot):
        angle, dist = shot.where(self.now)
        if dist > GATE_R + 2:
            return
        colour = shot.info["colour"]
        # a fading trail: where the shot was a moment ago
        for k in range(1, 6):
            old_angle, old_dist = shot.where(self.now - k * 0.022)
            if old_dist <= GATE_R:
                glow(screen, dim(colour, 0.5 - k * 0.08), spot(old_angle, old_dist), shot.size + 10 - k)
        x, y = spot(angle, dist)
        glow(screen, dim(colour, 0.8), (x, y), shot.size * 3)
        arrow = 0
        if shot.kind == "swapper" and shot.due - self.now > (SWITCH_R - shot.contact) / shot.speed:
            arrow = shot.turn
        draw_shape(screen, shot.kind, x, y, angle, shot.size, shot.hits_left, arrow, self.time)

    def draw_bottom(self, screen):
        if self.state == "ready":
            return
        # lives
        slots = max(LIVES, self.lives)
        for i in range(slots):
            x = int(CX + (i - (slots - 1) / 2) * 40)
            if i < self.lives:
                glow(screen, dim(CYAN, 0.6), (x, 800), 26)
                pygame.draw.circle(screen, CYAN, (x, 800), 9)
                pygame.draw.circle(screen, WHITE, (x, 800), 4)
            else:
                pygame.draw.circle(screen, (60, 40, 90), (x, 800), 9, 2)
        # upgrades you have right now
        parts = []
        if self.wide_time > 0:
            parts.append(("WIDE %d" % math.ceil(self.wide_time), CYAN))
        if self.slow_time > 0:
            parts.append(("SLOW %d" % math.ceil(self.slow_time), PURPLE))
        if self.waves:
            parts.append(("B2 WAVE x%d" % self.waves, YELLOW))
        for i, (text, colour) in enumerate(parts):
            x = W / 2 + (i - (len(parts) - 1) / 2) * 150
            self.write(screen, self.small_font, text, colour, 834, x=int(x))
        # the shots you have seen so far, each with its real look
        count = len(self.unlocked)
        for i, kind in enumerate(self.unlocked):
            x = W / 2 + (i - (count - 1) / 2) * 104
            info = KINDS[kind]
            draw_shape(screen, kind, x - 6, 866, math.pi, min(info["size"], 11), info["hits"], 0, self.time)
            self.write(screen, self.small_font, info["name"], info["colour"], 896, halo=False, x=int(x))
        for kind in ORDER:
            if kind not in self.unlocked:
                self.write(screen, self.small_font, "NEXT AT %d" % KINDS[kind]["unlock"],
                           dim(WHITE, 0.45), 932, halo=False)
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


def draw_shape(screen, kind, x, y, angle, size, hits, arrow, time):
    """One shot's own look. angle = the lane it is in (it points to the middle)."""
    colour = KINDS[kind]["colour"]
    ix, iy = -math.cos(angle), -math.sin(angle)     # pointing inward
    px, py = -iy, ix                                 # sideways

    def at(forward, sideways):
        return (x + ix * forward + px * sideways, y + iy * forward + py * sideways)

    if kind == "dart":
        points = [at(size * 1.6, 0), at(-size, size), at(-size * 0.3, 0), at(-size, -size)]
        pygame.draw.polygon(screen, colour, points)
        pygame.draw.polygon(screen, WHITE, [at(size * 1.1, 0), at(-size * 0.2, size * 0.4),
                                            at(-size * 0.2, -size * 0.4)])
    elif kind == "heavy":
        pygame.draw.circle(screen, (44, 16, 80), (int(x), int(y)), size)
        pygame.draw.circle(screen, colour, (int(x), int(y)), size, 4)
        for i in range(4):                       # turning spikes
            a = time * 2 + i * math.pi / 2
            tip = (x + math.cos(a) * (size + 6), y + math.sin(a) * (size + 6))
            pygame.draw.line(screen, colour, (x + math.cos(a) * size, y + math.sin(a) * size), tip, 3)
        pygame.draw.circle(screen, WHITE, (int(x), int(y)), size // 3)
    elif kind == "bouncer":
        pygame.draw.circle(screen, (10, 54, 32), (int(x), int(y)), size)
        pygame.draw.circle(screen, colour, (int(x), int(y)), size, 3)
        pygame.draw.lines(screen, colour, False, [
            (x + math.cos(time * 5 + j * 0.25) * (size + 5), y + math.sin(time * 5 + j * 0.25) * (size + 5))
            for j in range(7)], 2)
        for i in range(hits):                    # one dot per block still needed
            pygame.draw.circle(screen, WHITE, [int(v) for v in at(0, (i - (hits - 1) / 2) * 9)], 3)
    elif kind == "streak":
        pygame.draw.line(screen, dim(colour, 0.7), at(0, 0), at(-size * 4, 0), 5)
        points = [at(size * 2.2, 0), at(0, size * 0.8), at(-size * 1.6, 0), at(0, -size * 0.8)]
        pygame.draw.polygon(screen, colour, points)
        pygame.draw.polygon(screen, WHITE, [at(size * 1.4, 0), at(0, size * 0.35), at(-size * 0.6, 0),
                                            at(0, -size * 0.35)])
    elif kind == "gift":
        star = []
        for i in range(10):
            r = size + 3 if i % 2 == 0 else size * 0.45
            a = time * 3 + i * math.pi / 5
            star.append((x + math.cos(a) * r, y + math.sin(a) * r))
        pygame.draw.circle(screen, CYAN, (int(x), int(y)), size + 9, 2)
        pygame.draw.polygon(screen, WHITE, star)
        pygame.draw.polygon(screen, CYAN, star, 2)
    elif kind == "swapper":
        points = [at(size, 0), at(0, size), at(-size, 0), at(0, -size)]
        pygame.draw.polygon(screen, (70, 34, 6), points)
        pygame.draw.polygon(screen, colour, points, 3)
        pygame.draw.circle(screen, WHITE, (int(x), int(y)), 3)
        if arrow:
            # an arrow on the side it will turn to
            bob = 5 + abs(math.sin(time * 10)) * 5
            base = -arrow * (size + bob)
            tip = at(0, base - arrow * 12)
            pygame.draw.polygon(screen, WHITE, [tip, at(8, base), at(-8, base)])
