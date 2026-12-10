"""
DODGE - an example game. Copy this whole folder to start your own!

The arcade finds this file by itself: any folder in more_games/ with a
game.py in it shows up under MORE GAMES on the start screen.
"""
import random
import os
import time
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
        self.font = pygame.font.Font(None, 48)
        self.lives = [3, 2, 1]
        self.cards = {}
        heart = os.path.join(ART_DIR, "heart.png")
        heart_image = pygame.image.load(heart).convert_alpha()
        self.heart_image = pygame.transform.smoothscale(
            heart_image, (50, 66))

        self.cards = {}

        self.deck = [
            (suit, value)
            for suit in SUIT
            for value in range(2, 15)
        ]
        random.shuffle(self.deck)
        self.current_card = self.deck.pop()

    def get_card_image(self, card):
        if card not in self.cards:
            suit, value = card
            rank = RANKS[value - 2]

            path = os.path.join(
                ART_DIR,
                f"{rank}_of_{suit}.png"
            )

            image = pygame.image.load(path).convert_alpha()

            image = pygame.transform.smoothscale(
                image, (270, 378)
            )

            self.cards[card] = image

        return self.cards[card]

    def scoring_lower(self):
        next_value = self.deck[-1][1]
        current_value = self.current_card[1]

        if current_value > next_value:
            self.score += 1
        elif current_value == next_value:
            self.score += 1
        else:
            if len(self.lives) > 0:
                self.lives.pop()
            else:
                self.game_over = True

    def scoring_higher(self):
        next_value = self.deck[-1][1]
        current_value = self.current_card[-1]

        if current_value < next_value:
            self.score += 1
        elif current_value == next_value:
            self.score += 1
        else:
            if len(self.lives) > 0:
                self.lives.pop()
            else:
                self.game_over = True

    def random_card(self):
        if len(self.deck) > 0:
            self.current_card = self.deck.pop()
        else:
            self.game_over = True

    def update(self, dt, pressed, held):
        """Called 60 times a second.
        dt      = seconds since last time (about 0.016)
        pressed = buttons pressed JUST NOW, e.g. {"button2"} x op laptop
        held    = buttons held down right now, e.g. {"left"}
        Buttons: "up", "down", "left", "right", "button2"
        (button1 is taken by the arcade: it opens the pause menu)"""
        speed = 420
        if "up" in held:
            self.scoring_higher()
            self.random_card()
            time.sleep(0.5)
        if "down" in held:
            self.scoring_lower()
            self.random_card()
            time.sleep(0.5)

    def draw(self, screen):
        """Draw everything on screen (a pygame Surface of 540 x 960).
        No need to update the display yourself - the arcade does that."""
        screen.fill((6, 105, 4)) #background

        card_image = self.get_card_image(self.current_card)
        screen.blit(card_image, (135, 291))

        for i in self.lives:
            screen.blit(self.heart_image, (290 + i * 60, 20))

        img = self.font.render("SCORE %d" % self.score, True, (255, 0, 0))
        screen.blit(img, (20, 20))
