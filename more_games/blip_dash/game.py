"""
BLIP DASH - the example game for MORE GAMES. Copy this folder to make your own!

HOW TO PLAY
    Blip is a little flying robot. Gravity pulls it down all the time.
    Press BUTTON 2 to make Blip hop up.
    Fly through the gaps in the walls. Every wall you pass = 1 point.
    Hit a wall or the floor and the round is over.
    GREEN walls are special: push the stick UP or DOWN to slide their gap.

HOW THIS FILE IS BUILT
    1. The 4 info lines the arcade shows in its list.
    2. Settings (numbers you can change to make the game easier or harder).
    3. A Wall class (one wall with a gap in it).
    4. The Game class: __init__ (start), update (move things), draw (paint).

    Every line marked  # >>> ARCADE NEEDS THIS  is something the arcade looks for.
    Keep those lines. Everything else belongs to this game and you can change it.
    The full rules are in more_games/README.md.
"""
import math
import random

import pygame


# ======================================================================
# 1. INFO FOR THE ARCADE LIST
# >>> ARCADE NEEDS THIS: these 4 lines. Keep them simple: NAME = "TEXT"
# ======================================================================
TITLE = "BLIP DASH"
AUTHOR = "ICT ACADEMIE"
DESCRIPTION = "HOP WITH B2, SLIDE GREEN GATES WITH THE STICK"
SCORE_NAME = "GATES"


# ======================================================================
# 2. SETTINGS - change these numbers to change the game
# ======================================================================
W, H = 540, 960         # >>> ARCADE NEEDS THIS: the screen is 540 wide, 960 high

FLOOR_Y = 870           # where the floor starts
BLIP_X = 150            # Blip stays at this x; the walls come to Blip
BLIP_SIZE = 17          # Blip's radius (for drawing and for hitting walls)

GRAVITY = 1850          # how hard Blip falls (pixels per second, per second)
HOP_SPEED = 600         # how hard a hop pushes Blip up
MAX_FALL_SPEED = 900    # Blip never falls faster than this

WALL_WIDTH = 76
WALL_SPACING = 310      # distance between two walls
START_SPEED = 210       # how fast the walls move at the start
MAX_SPEED = 330         # the walls never go faster than this
START_GAP = 255         # how big the gap is at the start
SMALLEST_GAP = 185      # the gap never gets smaller than this
GREEN_CHANCE = 0.35     # chance that a new wall is a green (movable) one
SLIDE_SPEED = 300       # how fast the stick slides the gap of a green wall

# colours (red, green, blue)
BACKGROUND = (8, 6, 26)
CYAN = (60, 240, 255)
PINK = (255, 60, 170)
YELLOW = (255, 225, 80)
PURPLE = (150, 80, 255)
GREEN = (80, 255, 140)
WHITE = (240, 240, 255)


# ======================================================================
# 3. A WALL: two columns with a gap between them
# ======================================================================
class Wall:
    def __init__(self, x, gap_y, gap_size, green):
        self.x = x                  # left side of the wall
        self.gap_y = gap_y          # middle of the gap
        self.gap_size = gap_size    # how tall the gap is
        self.green = green          # True = the player can slide the gap
        self.passed = False         # True once Blip flew through it

    def gap_top(self):
        return self.gap_y - self.gap_size / 2

    def gap_bottom(self):
        return self.gap_y + self.gap_size / 2

    def slide(self, amount):
        """Move the gap up (minus) or down (plus), but keep it on screen."""
        lowest = 110 + self.gap_size / 2
        highest = FLOOR_Y - 70 - self.gap_size / 2
        self.gap_y = max(lowest, min(highest, self.gap_y + amount))

    def rects(self):
        """The two solid columns as rectangles (top one and bottom one)."""
        top = pygame.Rect(self.x, -50, WALL_WIDTH, self.gap_top() + 50)
        bottom = pygame.Rect(self.x, self.gap_bottom(), WALL_WIDTH,
                             FLOOR_Y - self.gap_bottom())
        return [top, bottom]


def circle_hits_rect(cx, cy, radius, rect):
    """True if a circle (Blip) touches a rectangle (a wall)."""
    nearest_x = max(rect.left, min(cx, rect.right))
    nearest_y = max(rect.top, min(cy, rect.bottom))
    return (cx - nearest_x) ** 2 + (cy - nearest_y) ** 2 < radius ** 2


# ======================================================================
# 4. THE GAME
# >>> ARCADE NEEDS THIS: a class called Game with __init__, update and draw.
#     The arcade makes a new Game() for every round.
# ======================================================================
class Game:
    def __init__(self):
        """A new round starts."""
        self.score = 0           # >>> ARCADE NEEDS THIS: the arcade saves the top 10
        self.game_over = False   # >>> ARCADE NEEDS THIS: set True when the round ends

        # "ready" = waiting for the first hop, "flying" = playing, "crashed" = boom
        self.state = "ready"
        self.blip_y = 400        # Blip's height
        self.blip_speed = 0      # minus = going up, plus = falling
        self.time = 0            # seconds since the round started (for animations)
        self.crash_time = 0      # counts down after a crash
        self.distance = 0        # how far we have flown (for the moving background)
        self.walls = []
        self.next_wall_x = W + 120
        self.sparks = []         # little dots that fly away: [x, y, speed_x, speed_y, life, colour]

        self.stars = []
        for _ in range(70):
            self.stars.append((random.uniform(0, W), random.uniform(0, FLOOR_Y),
                               random.choice((0.15, 0.3, 0.55))))
        self.big_font = pygame.font.Font(None, 120)
        self.title_font = pygame.font.Font(None, 54)
        self.font = pygame.font.Font(None, 36)

    # ------------------------------------------------------------------
    # >>> ARCADE NEEDS THIS: update() runs 60 times a second.
    #     dt      = seconds since last time (about 0.016)
    #     pressed = buttons pressed JUST NOW, e.g. {"button2"}
    #     held    = buttons held down right now, e.g. {"up"}
    #     Buttons: "up" "down" "left" "right" "button2"
    #     (button1 belongs to the arcade: it opens the pause menu)
    # ------------------------------------------------------------------
    def update(self, dt, pressed, held):
        self.time += dt
        hop = "button2" in pressed

        if self.state == "ready":
            # Blip floats up and down until the player hops
            self.blip_y = 400 + math.sin(self.time * 4) * 12
            self.distance += 90 * dt
            if hop:
                self.state = "flying"
                self.blip_speed = -HOP_SPEED

        elif self.state == "flying":
            self.move_blip(dt, hop)
            self.move_walls(dt, held)
            if self.blip_hit_something():
                self.crash()

        elif self.state == "crashed":
            # show the explosion for a moment, then tell the arcade we're done
            self.crash_time -= dt
            if self.crash_time <= 0:
                self.game_over = True    # >>> ARCADE NEEDS THIS: the round is over

        self.move_sparks(dt)

    def speed(self):
        """The walls go a bit faster for every point."""
        return min(MAX_SPEED, START_SPEED + self.score * 4)

    def move_blip(self, dt, hop):
        if hop:
            self.blip_speed = -HOP_SPEED
            self.make_sparks(BLIP_X - 10, self.blip_y + 12, 5, CYAN)
        self.blip_speed = min(MAX_FALL_SPEED, self.blip_speed + GRAVITY * dt)
        self.blip_y += self.blip_speed * dt
        if self.blip_y < BLIP_SIZE:          # bumping the ceiling is allowed
            self.blip_y = BLIP_SIZE
            self.blip_speed = 0

    def move_walls(self, dt, held):
        step = self.speed() * dt
        self.distance += step
        self.next_wall_x -= step

        # the stick slides every green wall: up = minus, down = plus
        slide = 0
        if "up" in held:
            slide -= SLIDE_SPEED * dt
        if "down" in held:
            slide += SLIDE_SPEED * dt

        for wall in self.walls:
            wall.x -= step
            if wall.green:
                wall.slide(slide)
            # Blip is past this wall: one point!
            if not wall.passed and wall.x + WALL_WIDTH < BLIP_X - BLIP_SIZE:
                wall.passed = True
                self.score += 1
                self.make_sparks(wall.x + WALL_WIDTH / 2, wall.gap_y, 12, YELLOW)

        # forget walls that left the screen, add new ones on the right
        self.walls = [wall for wall in self.walls if wall.x > -WALL_WIDTH - 10]
        while self.next_wall_x < W + 120:
            self.add_wall()

    def add_wall(self):
        gap_size = max(SMALLEST_GAP, START_GAP - self.score * 2.5)
        green = self.score >= 2 and random.random() < GREEN_CHANCE
        wall = Wall(self.next_wall_x, 0, gap_size, green)
        if green:
            # a green wall starts with its gap at the very top or bottom:
            # the player has to slide it into place with the stick
            wall.slide(random.choice((-9999, 9999)))
        else:
            # a normal gap, not too far from the last one so Blip can reach it
            lowest = 110 + gap_size / 2
            highest = FLOOR_Y - 70 - gap_size / 2
            if self.walls:
                last = self.walls[-1].gap_y
                lowest = max(lowest, last - 260)
                highest = min(highest, last + 260)
            wall.gap_y = random.uniform(lowest, highest)
        self.walls.append(wall)
        self.next_wall_x += WALL_SPACING

    def blip_hit_something(self):
        if self.blip_y + BLIP_SIZE >= FLOOR_Y:
            return True
        for wall in self.walls:
            for rect in wall.rects():
                # (BLIP_SIZE - 2): a tiny bit of mercy for near misses
                if circle_hits_rect(BLIP_X, self.blip_y, BLIP_SIZE - 2, rect):
                    return True
        return False

    def crash(self):
        self.state = "crashed"
        self.crash_time = 1.3
        for colour in (CYAN, PINK, YELLOW, WHITE):
            self.make_sparks(BLIP_X, self.blip_y, 10, colour, power=420)

    def make_sparks(self, x, y, count, colour, power=160):
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(power / 3, power)
            self.sparks.append([x, y, math.cos(angle) * speed, math.sin(angle) * speed,
                                random.uniform(0.4, 1.0), colour])

    def move_sparks(self, dt):
        for spark in self.sparks:
            spark[0] += spark[2] * dt        # x
            spark[1] += spark[3] * dt        # y
            spark[3] += 500 * dt             # sparks fall down too
            spark[4] -= dt                   # life runs out
        self.sparks = [spark for spark in self.sparks if spark[4] > 0]

    # ------------------------------------------------------------------
    # >>> ARCADE NEEDS THIS: draw() paints one picture on the screen.
    #     Don't call pygame.display.flip(): the arcade does that.
    # ------------------------------------------------------------------
    def draw(self, screen):
        screen.fill(BACKGROUND)
        self.draw_background(screen)
        for wall in self.walls:
            self.draw_wall(screen, wall)
        self.draw_floor(screen)
        if self.state != "crashed":
            self.draw_blip(screen)
        for x, y, _, _, life, colour in self.sparks:
            pygame.draw.circle(screen, colour, (int(x), int(y)), max(1, int(life * 6)))

        self.write(screen, self.big_font, str(self.score), WHITE, 90, glow=PINK)
        if self.state == "ready":
            self.draw_help(screen)

    def draw_help(self, screen):
        """The start screen: explains the whole game in a few lines."""
        self.write(screen, self.title_font, "BLIP DASH", CYAN, 250, glow=PURPLE)
        if int(self.time * 2) % 2 == 0:      # blinks
            self.write(screen, self.font, "PRESS BUTTON 2 TO HOP", YELLOW, 590)
        self.write(screen, self.font, "GREEN WALLS: STICK UP / DOWN", GREEN, 650)
        self.write(screen, self.font, "MOVES THEIR GAP", GREEN, 685)

    def write(self, screen, font, text, colour, y, glow=None):
        """Write text in the middle of the screen at height y."""
        if glow:
            shadow = font.render(text, True, glow)
            for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
                screen.blit(shadow, shadow.get_rect(center=(W // 2 + dx, y + dy)))
        image = font.render(text, True, colour)
        screen.blit(image, image.get_rect(center=(W // 2, y)))

    def draw_background(self, screen):
        # stars: far ones move slowly, near ones faster
        for x, y, depth in self.stars:
            star_x = (x - self.distance * depth) % W
            light = int(90 + depth * 300)
            pygame.draw.circle(screen, (light // 2, light // 2, min(255, light)),
                               (int(star_x), int(y)), 1 if depth < 0.5 else 2)
        # a dark city far away
        for i in range(12):
            x = (i * 61 - self.distance * 0.1) % (W + 80) - 40
            height = 60 + (i * 37) % 110
            pygame.draw.rect(screen, (26, 14, 58), (x, FLOOR_Y - height, 52, height))

    def draw_floor(self, screen):
        pygame.draw.rect(screen, (20, 6, 40), (0, FLOOR_Y, W, H - FLOOR_Y))
        pygame.draw.line(screen, PINK, (0, FLOOR_Y), (W, FLOOR_Y), 4)
        shift = self.distance % 60
        for i in range(-6, 16):              # grid lines that move with you
            x = i * 60 - shift
            pygame.draw.line(screen, (120, 30, 110), (x, FLOOR_Y),
                             (W / 2 + (x - W / 2) * 2.4, H), 1)

    def draw_wall(self, screen, wall):
        if wall.passed:
            colour = PURPLE
        elif wall.green:
            colour = GREEN
        else:
            colour = PINK
        for rect in wall.rects():
            pygame.draw.rect(screen, (30, 10, 50), rect)
            pygame.draw.rect(screen, colour, rect, 3)
        # white caps at the edges of the gap
        for edge in (wall.gap_top(), wall.gap_bottom()):
            cap = (wall.x - 6, edge - 7, WALL_WIDTH + 12, 14)
            pygame.draw.rect(screen, WHITE, cap, border_radius=7)
            pygame.draw.rect(screen, colour, cap, 3, border_radius=7)
        # green walls get arrows that say "move me with the stick"
        if wall.green and not wall.passed:
            mid = wall.x + WALL_WIDTH / 2
            bob = math.sin(self.time * 6) * 3
            up = wall.gap_top() - 30 - bob
            down = wall.gap_bottom() + 30 + bob
            pygame.draw.polygon(screen, GREEN, [(mid - 12, up + 6), (mid + 12, up + 6), (mid, up - 10)])
            pygame.draw.polygon(screen, GREEN, [(mid - 12, down - 6), (mid + 12, down - 6), (mid, down + 10)])

    def draw_blip(self, screen):
        x, y = BLIP_X, int(self.blip_y)
        # wings flap while going up
        flap = math.sin(self.time * 30) * 6 if self.blip_speed <= 0 else 2
        for side in (-1, 1):                 # -1 = left wing, 1 = right wing
            wing = [(x + side * 12, y - 2), (x + side * 30, y - 10 - flap), (x + side * 26, y + 6)]
            pygame.draw.polygon(screen, PURPLE, wing)
            pygame.draw.polygon(screen, CYAN, wing, 2)
        # body
        pygame.draw.circle(screen, (20, 60, 90), (x, y), BLIP_SIZE)
        pygame.draw.circle(screen, CYAN, (x, y), BLIP_SIZE, 3)
        # eye
        pygame.draw.circle(screen, WHITE, (x + 5, y - 1), 8)
        pygame.draw.circle(screen, (10, 10, 30), (x + 8, y - 1), 4)
        # antenna with a blinking light
        tip = (x - 4, y - BLIP_SIZE - 12)
        pygame.draw.line(screen, CYAN, (x - 2, y - BLIP_SIZE + 2), tip, 2)
        light = YELLOW if int(self.time * 4) % 2 == 0 else PINK
        pygame.draw.circle(screen, light, tip, 4)
