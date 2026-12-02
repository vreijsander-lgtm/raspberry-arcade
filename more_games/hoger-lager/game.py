"""
DODGE - an example game. Copy this whole folder to start your own!

The arcade finds this file by itself: any folder in more_games/ with a
game.py in it shows up under MORE GAMES on the start screen.
"""
import random
import os
import time
from asyncio import timeout
from os import wait

import pygame

# --- shown in the arcade's list (keep these lines simple: NAME = "text") ---
TITLE = "Hoger-Lager"
AUTHOR = "Finn Blokker"
DESCRIPTION = "Guess if the next card is higher or lower"
SCORE_NAME = "Correct guesses"

W, H = 540, 960          # the screen is tall: 540 wide, 960 high

ART_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
SUIT = ["klaver", "ruiten", "harten", "schoppen"]
RANKS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12","13"]


class Game:
    def __init__(self):
        """A new round starts. Set everything up here."""
        self.screen = None
        self.score = 0           # the arcade reads this for the high scores
        self.game_over = False   # set to True when the round is over
        self.x = W / 2           # the player
        self.blocks = []         # falling blocks: [x, y, size, speed]
        self.timer = 0.0
        self.font = pygame.font.Font(None, 48)

        self.cards = {}

        for suit in SUIT:
            for waarde, rank in enumerate(RANKS, start=2):
                naam = f"{rank}_of_{suit}.png"
                path = os.path.join(ART_DIR, naam)

                image = pygame.image.load(path).convert_alpha()

                image = pygame.transform.smoothscale(
                    image, (144, 192)
                )

                self.cards[(suit, waarde)] = image

        self.deck = [
            (suit, value)
            for suit in SUIT
            for value in range(2, 15)
        ]
        random.shuffle(self.deck)
        self.current_card = self.deck.pop()


    def random_card(self):
        random.shuffle(self.deck)
        self.current_card = self.deck.pop()
        print(self.current_card[1])

    def update(self, dt, pressed, held):
        """Called 60 times a second.
        dt      = seconds since last time (about 0.016)
        pressed = buttons pressed JUST NOW, e.g. {"button2"} x op laptop
        held    = buttons held down right now, e.g. {"left"}
        Buttons: "up", "down", "left", "right", "button2"
        (button1 is taken by the arcade: it opens the pause menu)"""
        speed = 420
        if "up" in held:
            self.random_card()
            time.sleep(0.5)
        if "down" in held:
            self.random_card()
            time.sleep(0.5)
        self.x = max(25, min(W - 25, self.x))

        # a new block now and then - faster as your score goes up
        self.timer -= dt
        if self.timer <= 0:
            self.timer = max(0.15, 0.7 - self.score / 200)
            size = random.randint(30, 70)
            self.blocks.append([random.randint(0, W - size), -size, size,
                                random.randint(250, 400) + self.score * 3])


    def draw(self, screen):
        """Draw everything on screen (a pygame Surface of 540 x 960).
        No need to update the display yourself - the arcade does that."""
        screen.fill((0, 255, 0)) #background

        card_image = self.cards[self.current_card]
        screen.blit(card_image, (198, 200))

        pygame.draw.rect(screen, (80, 220, 255), (self.x - 25, H - 120, 50, 50), border_radius=10)

        img = self.font.render("SCORE %d" % self.score, True, (255, 220, 80))
