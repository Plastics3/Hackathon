import pygame
import sqlite3
import hashlib
import os
import math
import threading
import socket
import ast
from Player import *

# ------------------------------------------------------------------ #
# CONFIG & PATHS
# ------------------------------------------------------------------ #
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "game.db")
MUSIC_PATH = r"C:\Users\yuval\codes\Hackathon\Server - client\intro.mp3"

# ------------------------------------------------------------------ #
# COLORS
# ------------------------------------------------------------------ #
C_BLACK      = (5, 5, 10)
C_DARK_BLUE  = (18, 20, 55)
C_RED_BAR    = (140, 15, 25)
C_GOLD       = (255, 210, 40)
C_WHITE      = (255, 255, 255)
C_TEAL       = (60, 200, 195)
C_FIELD_BG   = (12, 14, 35)
C_FIELD_BOR  = (60, 70, 130)
C_FIELD_ACT  = (60, 200, 195)
C_OVERLAY    = (0, 0, 0, 220)

# ------------------------------------------------------------------ #
# DATABASE
# ------------------------------------------------------------------ #
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash BLOB NOT NULL,
            salt BLOB NOT NULL,
            points INTEGER DEFAULT 0,
            elo INTEGER DEFAULT 1000
        )
    """)
    conn.commit()
    return conn



# ------------------------------------------------------------------ #
# APP CLASS
# ------------------------------------------------------------------ #
class EatToDefeatApp:
    def __init__(self):
        pygame.init()
        pygame.mixer.init()

        self.W, self.H = 860, 620
        self.screen = pygame.display.set_mode((self.W, self.H))
        pygame.display.set_caption("Eat To Defeat")
        self.clock = pygame.time.Clock()
        self.current_player = Player("Guest", 1000)  # Will hold the logged-in player's data

        # ---------------- MUSIC ---------------- #
        self.volume = 0.6
        try:
            if os.path.exists(MUSIC_PATH):
                pygame.mixer.music.load(MUSIC_PATH)
                pygame.mixer.music.set_volume(self.volume)
                pygame.mixer.music.play(-1)
        except Exception as e:
            print(f"Music error: {e}")

        # ---------------- LOUD FONTS ---------------- #
        def try_font(names, size, bold=False):
            avail = [f.lower() for f in pygame.font.get_fonts()]
            for n in names:
                if n.lower() in avail:
                    return pygame.font.SysFont(n, size, bold=bold)
            return pygame.font.SysFont("Impact", size, bold=bold)

        LOUD_LIST = ["Cooper Black", "Showcard Gothic", "Snap ITC", "Bauhaus 93"]
        self.font_title = try_font(LOUD_LIST, 72)
        self.font_big_title = try_font(LOUD_LIST, 95)
        self.font_hud = try_font(LOUD_LIST, 28)
        self.font_ui = try_font(["Verdana"], 24, bold=True)
        self.font_small = try_font(["Verdana"], 18, bold=True)
        self.font_input = try_font(["Consolas"], 22)

        self.conn = init_db()
        self.state = "START"
        self.username = ""
        self.password = ""
        self.active_field = "user"
        self.logged_in_user = ""
        self.user_elo = 1000
        self.message = ""
        self.anim_timer = 0
        self.cursor_visible = True
        self.cursor_timer = 0
        self.show_settings = False

    def draw_text_outlined(self, text, font, color, outline_col, x, y, center=True):
        outline_size = 3
        base = font.render(str(text), True, outline_col)
        rect = base.get_rect()
        if center: rect.center = (x, y)
        else: rect.topleft = (x, y)
        for dx in range(-outline_size, outline_size + 1):
            for dy in range(-outline_size, outline_size + 1):
                if dx != 0 or dy != 0:
                    self.screen.blit(base, (rect.x + dx, rect.y + dy))
        top = font.render(str(text), True, color)
        self.screen.blit(top, rect)
        return rect

    def draw_gear_icon(self, x, y, size, color):
        for i in range(8):
            angle = math.radians(i * 45 + (self.anim_timer * 40))
            tx = x + math.cos(angle) * (size // 2)
            ty = y + math.sin(angle) * (size // 2)
            pygame.draw.line(self.screen, color, (x, y), (tx, ty), 6)
        pygame.draw.circle(self.screen, color, (x, y), size // 3)
        pygame.draw.circle(self.screen, C_BLACK, (x, y), size // 6)

    def draw_button(self, text, x, y, w, h, color):
        rect = pygame.Rect(x, y, w, h)
        pygame.draw.rect(self.screen, color, rect, border_radius=12)
        pygame.draw.rect(self.screen, C_GOLD, rect, 3, border_radius=12)
        self.draw_text_outlined(text, self.font_ui, C_WHITE, C_BLACK, rect.centerx, rect.centery)
        return rect

    def handle_auth(self):
        cursor = self.conn.cursor()
        if self.state == "SIGNUP":
            if not self.username or not self.password:
                self.message = "Fields cannot be empty!"
                return
            salt = os.urandom(16)
            pw_hash = hashlib.pbkdf2_hmac("sha256", self.password.encode(), salt, 100000)
            try:
                cursor.execute("INSERT INTO users (username, password_hash, salt) VALUES (?, ?, ?)",
                             (self.username.strip(), pw_hash, salt))
                self.conn.commit()
                self.message = "Registered! Now Log In."
                self.state = "START"
                self.username = ""; self.password = ""
            except sqlite3.IntegrityError: self.message = "User exists!"
        elif self.state == "LOGIN":
            cursor.execute("SELECT password_hash, salt, elo FROM users WHERE username=?", (self.username.strip(),))
            row = cursor.fetchone()
            if row and hashlib.pbkdf2_hmac("sha256", self.password.encode(), row[1], 100000) == row[0]:
                self.logged_in_user = self.username.strip()
                self.user_elo = row[2]
                self.state = "DASHBOARD"; self.message = ""
                self.username = ""; self.password = ""
                global current_player
                self.current_player = Player(self.logged_in_user, self.user_elo)
                print(f"Logged in as {self.logged_in_user} with ELO {self.user_elo}")
            else: self.message = "Login failed."

    def return_player_info(self):
        return self.current_player.name, self.current_player.elo

    def run(self):
        while True:
            # Checker Background
            for r in range(self.H // 40 + 1):
                for c in range(self.W // 40 + 1):
                    col = C_DARK_BLUE if (r + c) % 2 == 0 else C_BLACK
                    pygame.draw.rect(self.screen, col, (c*40, r*40, 40, 40))

            self.anim_timer += 0.05
            self.cursor_timer = (self.cursor_timer + 1) % 60
            self.cursor_visible = self.cursor_timer < 30
            mx, my = pygame.mouse.get_pos()

            if self.state == "START":
                pygame.draw.rect(self.screen, C_RED_BAR, (0, 0, self.W, 60))
                self.draw_text_outlined("EAT TO DEFEAT", self.font_hud, C_GOLD, C_BLACK, 20, 30, center=False)
                self.draw_text_outlined("EAT TO DEFEAT", self.font_big_title, C_GOLD, (50, 0, 0), self.W // 2, 280)
                btn_l = self.draw_button("LOG IN", 300, 400, 260, 60, C_RED_BAR)
                btn_s = self.draw_button("SIGN UP", 300, 480, 260, 60, (25, 35, 90))

            elif self.state in ("LOGIN", "SIGNUP"):
                header = "LOG IN" if self.state == "LOGIN" else "SIGN UP"
                self.draw_text_outlined(header, self.font_title, C_GOLD, C_BLACK, self.W//2, 100)
                
                # Username Field
                u_rect = pygame.Rect(250, 210, 360, 50)
                u_bor = C_FIELD_ACT if self.active_field == "user" else C_FIELD_BOR
                pygame.draw.rect(self.screen, C_FIELD_BG, u_rect, border_radius=8)
                pygame.draw.rect(self.screen, u_bor, u_rect, 2, border_radius=8)
                u_txt = self.username + ("|" if self.active_field == "user" and self.cursor_visible else "")
                self.draw_text_outlined(u_txt, self.font_input, C_WHITE, C_BLACK, 265, 235, center=False)

                # Password Field
                p_rect = pygame.Rect(250, 310, 360, 50)
                p_bor = C_FIELD_ACT if self.active_field == "pass" else C_FIELD_BOR
                pygame.draw.rect(self.screen, C_FIELD_BG, p_rect, border_radius=8)
                pygame.draw.rect(self.screen, p_bor, p_rect, 2, border_radius=8)
                p_txt = ("*" * len(self.password)) + ("|" if self.active_field == "pass" and self.cursor_visible else "")
                self.draw_text_outlined(p_txt, self.font_input, C_WHITE, C_BLACK, 265, 335, center=False)
                
                btn_sub = self.draw_button("SUBMIT", 300, 400, 260, 60, C_RED_BAR)
                btn_back = self.draw_button("BACK", 300, 480, 260, 45, (25, 35, 90))

            elif self.state == "DASHBOARD":
                pygame.draw.rect(self.screen, C_RED_BAR, (0, 0, self.W, 60))
                self.draw_text_outlined(f"WELCOME {self.logged_in_user.upper()}", self.font_title, C_WHITE, C_BLACK, self.W//2, 240)
                self.draw_text_outlined(f"ELO: {self.user_elo}", self.font_ui, C_TEAL, C_BLACK, self.W//2, 320)
                
                # Top Corner Settings Gear
                settings_rect = pygame.Rect(self.W - 65, 10, 40, 40)
                gear_col = C_GOLD if settings_rect.collidepoint(mx, my) else C_WHITE
                self.draw_gear_icon(self.W - 40, 30, 35, gear_col)
                
                # Action Buttons
                btn_play = self.draw_button("START GAME", 300, 400, 260, 60, C_TEAL)
                btn_out = self.draw_button("SIGN OUT", 300, 480, 260, 60, C_RED_BAR)

            
            if self.message:
                self.draw_text_outlined(self.message, self.font_small, C_WHITE, C_BLACK, self.W//2, 570)

            if self.show_settings:
                overlay = pygame.Surface((self.W, self.H), pygame.SRCALPHA); overlay.fill(C_OVERLAY)
                self.screen.blit(overlay, (0, 0))
                pygame.draw.rect(self.screen, C_DARK_BLUE, (230, 150, 400, 300), border_radius=20)
                pygame.draw.rect(self.screen, C_GOLD, (230, 150, 400, 300), 4, border_radius=20)
                self.draw_text_outlined("SETTINGS", self.font_hud, C_GOLD, C_BLACK, 430, 190)
                self.draw_text_outlined(f"VOLUME: {int(self.volume * 100)}%", self.font_ui, C_WHITE, C_BLACK, 430, 230)
                v_down = self.draw_button("-", 300, 270, 60, 50, C_RED_BAR)
                v_up = self.draw_button("+", 500, 270, 60, 50, C_TEAL)
                btn_c = self.draw_button("CLOSE", 330, 360, 200, 50, (100, 100, 100))

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.conn.close(); pygame.quit(); return
                if event.type == pygame.MOUSEBUTTONDOWN:
                    if self.show_settings:
                        if btn_c.collidepoint(mx, my): self.show_settings = False
                        if v_up.collidepoint(mx, my): self.volume = min(1.0, self.volume + 0.1); pygame.mixer.music.set_volume(self.volume)
                        if v_down.collidepoint(mx, my): self.volume = max(0.0, self.volume - 0.1); pygame.mixer.music.set_volume(self.volume)
                    elif self.state == "START":
                        if btn_l.collidepoint(mx, my): self.state = "LOGIN"
                        elif btn_s.collidepoint(mx, my): self.state = "SIGNUP"
                    elif self.state == "DASHBOARD":
                        if settings_rect.collidepoint(mx, my): self.show_settings = True
                        elif btn_out.collidepoint(mx, my): self.state = "START"; self.logged_in_user = ""
                        elif btn_play.collidepoint(mx, my): 
                            self.conn.close()
                            pygame.quit()
                            return
                    elif self.state in ("LOGIN", "SIGNUP"):
                        if u_rect.collidepoint(mx, my): self.active_field = "user"
                        elif p_rect.collidepoint(mx, my): self.active_field = "pass"
                        elif btn_sub.collidepoint(mx, my): self.handle_auth()
                        elif btn_back.collidepoint(mx, my): self.state = "START"; self.message = ""

                if event.type == pygame.KEYDOWN and self.state in ("LOGIN", "SIGNUP"):
                    if event.key == pygame.K_BACKSPACE:
                        if self.active_field == "user": self.username = self.username[:-1]
                        else: self.password = self.password[:-1]
                    elif event.key == pygame.K_TAB:
                        self.active_field = "pass" if self.active_field == "user" else "user"
                    elif event.key == pygame.K_RETURN: self.handle_auth()
                    elif event.unicode.isprintable():
                        if self.active_field == "user": self.username += event.unicode
                        else: self.password += event.unicode

            pygame.display.flip()
            self.clock.tick(60)