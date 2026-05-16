import pygame
import sqlite3
import hashlib
import os
import math
import threading
import socket
import ast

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

class Player:
    def __init__(self, name, elo):
        self.name = name
        self.elo = elo
    def __str__(self):
        return f"Player: {self.name}, Elo: {self.elo}"
    
current_player = Player("Niv", 3000)
opponent_player = Player("Yuval", 3000)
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
                current_player = Player(self.logged_in_user, self.user_elo)
            else: self.message = "Login failed."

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

EatToDefeatApp().run()

import pygame
import socket
import threading
import ast
import os
import sys

# ================================================================== #
#  CONFIGURATION
#
#  To play across two PCs on the same network:
#    1. Find the server machine's local IP:
#       - Windows: run `ipconfig` in cmd, look for "IPv4 Address"
#       - Mac/Linux: run `ip a` or `ifconfig`
#    2. Set SERVER_IP below to that IP on BOTH client machines.
#    3. Make sure the firewall allows port 5555 on the server machine.
#
#  To play on the internet (not LAN):
#    Use the server machine's public IP or set up port forwarding.
#
#  Quick start (same PC, two terminals):
#    python client.py Player1 1200
#    python client.py Player2 1400
#
#  LAN example:
#    python client.py Player1 1200 192.168.1.10
# ================================================================== #
SERVER_IP = "127.0.0.1"   # <-- Change to server machine's IP for LAN/online
PORT      = 5555

MY_NAME   = "Player1"     # <-- Your display name
MY_ELO    = 1200          # <-- Your ELO rating
MY_NAME = current_player.name
MY_ELO = current_player.elo
sent_MyPlayerInfo = False
# ------------------------------------------------------------------ #
# COLORS
# ------------------------------------------------------------------ #
C_BLACK     = (5, 5, 10)
C_DARK_BLUE = (18, 20, 55)
C_RED_BAR   = (140, 15, 25)
C_GOLD      = (255, 210, 40)
C_WHITE     = (255, 255, 255)
C_TEAL      = (60, 200, 195)
C_DARK      = (25, 30, 45)
C_LIGHT     = (45, 50, 70)
C_RED_ZONE  = (130, 30, 40)
C_RED_DARK  = (80, 15, 25)
C_GREEN     = (50, 200, 80)


# ------------------------------------------------------------------ #
# CLIENT
# ------------------------------------------------------------------ #
class EatToDefeatClient:
    def __init__(self):
        pygame.init()
        pygame.mixer.init()

        self.W, self.H = 1280, 720
        self.screen = pygame.display.set_mode((self.W, self.H))
        pygame.display.set_caption(f"Eat To Defeat  —  {MY_NAME}")
        self.clock = pygame.time.Clock()

        # Fonts
        self.font_huge  = pygame.font.SysFont("Impact", 68)
        self.font_big   = pygame.font.SysFont("Impact", 42)
        self.font_med   = pygame.font.SysFont("Verdana", 22, bold=True)
        self.font_small = pygame.font.SysFont("Verdana", 16, bold=True)
        self.font_btn   = pygame.font.SysFont("Impact", 32)
        self.font_dbg   = pygame.font.SysFont("Consolas", 13)

        # Board: 4 cols x 7 rows, column-major, bottom=row 0
        # index = col*7 + row    (row 0 = bottom)
        # bottom row indices: 0, 7, 14, 21
        self.ROWS   = 7
        self.COLS   = 4
        self.CELL_W = 110
        self.CELL_H = 82
        self.BOARD_W = self.CELL_W * self.COLS
        self.BOARD_H = self.CELL_H * self.ROWS
        self.BOARD_X = (self.W - self.BOARD_W) // 2
        self.BOARD_Y = (self.H - self.BOARD_H) // 2 + 35

        # Game state
        self.grid       = [0] * 28
        self.my_player  = None
        self.my_name    = MY_NAME
        self.my_elo     = MY_ELO
        self.opp_name   = "???"
        self.opp_elo    = "???"
        self.status_msg = "Connecting to server..."
        self.game_over  = False
        self.go_msg     = ""

        # Drag
        self.dragging_piece  = None
        self.drag_pos        = (0, 0)
        self.sidebar_rects   = {}
        self.play_again_rect = None

        # Load assets
        self._load_pieces()
        self._start_music()

        # Connect
        self.sock = None
        self._connect()

    # ---------------------------------------------------------------- #
    # MUSIC  — auto-finds any .mp3/.ogg/.wav next to this script
    # ---------------------------------------------------------------- #
    def _start_music(self):
        base = os.path.dirname(os.path.abspath(__file__))
        for fname in os.listdir(base):
            if fname.lower().endswith((".mp3", ".ogg", ".wav")):
                try:
                    pygame.mixer.music.load(os.path.join(base, fname))
                    pygame.mixer.music.set_volume(0.5)
                    pygame.mixer.music.play(-1)
                    print(f"[MUSIC] {fname}")
                    return
                except Exception as e:
                    print(f"[MUSIC] {fname} failed: {e}")
        print("[MUSIC] No audio file found.")

    # ---------------------------------------------------------------- #
    # PIECE IMAGES
    # ---------------------------------------------------------------- #
    def _make_fallback(self, w, h, idx, color):
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.circle(surf, color, (w//2, h//2), min(w, h)//2 - 2)
        pygame.draw.circle(surf, C_WHITE, (w//2, h//2), min(w, h)//2 - 2, 3)
        lbl = self.font_big.render(str(idx), True, C_WHITE)
        surf.blit(lbl, lbl.get_rect(center=(w//2, h//2)))
        return surf

    def _load_pieces(self):
        colors = {1:(80,140,255), 2:(80,220,130), 3:(255,200,60),
                  4:(255,80,80),  5:(255,120,200), 6:(200,100,255)}
        base = os.path.dirname(os.path.abspath(__file__))

        # Board pieces: 95% of cell
        bw, bh = int(self.CELL_W * 1.95), int(self.CELL_H * 1.95)
        self.piece_imgs = {}
        for i in range(1, 7):
            path = os.path.join(base, f"{i}.png")
            if os.path.exists(path):
                img = pygame.image.load(path).convert_alpha()
                img = pygame.transform.smoothscale(img, (bw, bh))
            else:
                img = self._make_fallback(bw, bh, i, colors[i])
            self.piece_imgs[i] = img

        # Sidebar pieces (shown in the hand panel): 110% of cell
        sw, sh = int(self.CELL_W * 2.1), int(self.CELL_H * 2.1)
        self.sidebar_imgs = {}
        for i in range(1, 4):
            path = os.path.join(base, f"{i}.png")
            if os.path.exists(path):
                img = pygame.image.load(path).convert_alpha()
                img = pygame.transform.smoothscale(img, (sw, sh))
            else:
                img = self._make_fallback(sw, sh, i, colors[i])
            self.sidebar_imgs[i] = img

    # ---------------------------------------------------------------- #
    # NETWORKING
    # ---------------------------------------------------------------- #
    def _connect(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(6)
            self.sock.connect((SERVER_IP, PORT))
            self.sock.settimeout(None)
            self.status_msg = "Connected — waiting for opponent..."
            threading.Thread(target=self._recv_loop, daemon=True).start()
        except Exception as e:
            self.status_msg = f"Cannot connect to {SERVER_IP}:{PORT}  ({e})"
            self.sock = None

    def _recv_loop(self):
        buf = ""
        while True:
            try:
                chunk = self.sock.recv(4096).decode(errors="ignore")
                if not chunk:
                    self.status_msg = "Server closed the connection."
                    break
                buf += chunk
                # Try to process each newline-separated segment;
                # also always process whatever we have (server sends no newlines)
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    if line.strip():
                        self._handle(line.strip())
                # Process the remainder as a full message each recv cycle
                if buf.strip():
                    self._handle(buf.strip())
                    buf = ""
            except Exception as e:
                self.status_msg = f"Recv error: {e}"
                break

    def _handle(self, msg):
        low = msg.lower()

        # --- Player assignment ---
        if "you are player 1" in low:
            self.my_player  = "p1"
            self.status_msg = "You are Player 1 (Blue) — drop pieces on the bottom row!"
            self._send(f"player{self.my_name},{self.my_elo}")
            return
        if "you are player 2" in low:
            self.my_player  = "p2"
            self.status_msg = "You are Player 2 (Red) — drop pieces on the top row!"
            self._send(f"player{self.my_name},{self.my_elo}")
            return

        # --- Lobby ---
        if "waiting for a partner" in low:
            self.status_msg = "Waiting for an opponent..."
            return
        if "paired" in low:
            self.status_msg = "Opponent found! Game on!"
            self._send(f"player{self.my_name},{self.my_elo}")
            return

        # --- Game over (check FIRST, before board parsing) ---
        # Server sends e.g. "Game Over! p1 won!" or "Game Over! tie"
        if "game over" in low or "p1 won" in low or "p2 won" in low or "tie" in low:
            if not self.game_over:
                self.game_over = True
                self.go_msg    = msg.replace("Game Over! ", "").replace("Game over! ", "").strip()
                if (("p1 won" in low and self.my_player == "p1") or ("p2 won" in low and self.my_player == "p2")):
                    self.elo += 15
                else: self.elo -= 15
                #self.Change_Elo()

            return

        # --- Opponent player info echoed from server: "playerName,ELO" ---
        if msg.startswith("player"):
            try:
                raw   = msg[len("player"):]
                parts = raw.split(",")
                if len(parts) == 2:
                    name = parts[0].strip()
                    elo  = int(parts[1].strip())
                    if name != self.my_name:
                        self.opp_name = name
                        self.opp_elo  = elo
                if not sent_MyPlayerInfo:
                    self._send(f"player{self.my_name},{self.my_elo}")
                    sent_MyPlayerInfo = True
            except:
                pass
            return

        # --- Board state "[0,1,2,...]" ---
        if msg.startswith("[") and "]" in msg:
            try:
                board = ast.literal_eval(msg[:msg.rindex("]") + 1])
                if isinstance(board, list):
                    self.grid = (board + [0]*28)[:28]
            except:
                pass

    def _send(self, msg):
        try:
            if self.sock:
                self.sock.sendall(msg.encode())
        except Exception as e:
            print(f"[SEND] {e}")
    
    """def Change_Elo(self):
        conn = init_db()
        conn.execute("UPDATE users SET elo = ? WHERE username=?", (self.my_elo, self.my_name.strip()))
        conn.commit()
        conn.close()"""

    # ---------------------------------------------------------------- #
    # HELPERS
    # ---------------------------------------------------------------- #
    def cell_rect(self, col, vis_row):
        return pygame.Rect(
            self.BOARD_X + col * self.CELL_W,
            self.BOARD_Y + vis_row * self.CELL_H,
            self.CELL_W, self.CELL_H)

    def vis_to_idx(self, col, vis_row):
        # vis_row 0 = top of screen = logical row 6 = top of column
        # vis_row 6 = bottom of screen = logical row 0 = bottom of column
        logical_row = (self.ROWS - 1) - vis_row
        return col * 7 + logical_row

    def txt(self, text, font, color, outline, x, y, center=True):
        s = 2
        base = font.render(str(text), True, outline)
        r = base.get_rect()
        if center: r.center = (x, y)
        else:       r.topleft = (x, y)
        for dx in range(-s, s+1):
            for dy in range(-s, s+1):
                if dx or dy:
                    self.screen.blit(base, (r.x+dx, r.y+dy))
        self.screen.blit(font.render(str(text), True, color), r)
        return r

    def btn(self, label, cx, cy, w, h, color):
        r = pygame.Rect(cx - w//2, cy - h//2, w, h)
        pygame.draw.rect(self.screen, color, r, border_radius=12)
        pygame.draw.rect(self.screen, C_GOLD, r, 3, border_radius=12)
        self.txt(label, self.font_btn, C_WHITE, C_BLACK, cx, cy)
        return r

    # ---------------------------------------------------------------- #
    # DRAW CALLS
    # ---------------------------------------------------------------- #
    def draw_bg(self):
        for r in range(self.H//40+1):
            for c in range(self.W//40+1):
                pygame.draw.rect(self.screen,
                    C_DARK_BLUE if (r+c)%2==0 else C_BLACK,
                    (c*40, r*40, 40, 40))

    def draw_header(self):
        pygame.draw.rect(self.screen, C_RED_BAR, (0, 0, self.W, 54))
        self.txt("EAT TO DEFEAT", self.font_big, C_GOLD, C_BLACK, self.W//2, 27)

    def draw_hud(self):
        self.txt(self.opp_name, self.font_big, (255,120,120), C_BLACK, 120, 110)
        self.txt(f"ELO: {self.opp_elo}", self.font_med, C_TEAL, C_BLACK, 120, 148)

        self.txt(self.my_name, self.font_big, C_WHITE, C_BLACK, 120, self.H-100)
        self.txt(f"ELO: {self.my_elo}", self.font_med, C_TEAL, C_BLACK, 120, self.H-58)

        if self.my_player:
            bc = (40,80,200) if self.my_player=="p1" else (180,40,40)
            bt = "BLUE  P1" if self.my_player=="p1" else "RED  P2"
            r  = pygame.Rect(self.W-175, self.H-58, 160, 40)
            pygame.draw.rect(self.screen, bc, r, border_radius=8)
            pygame.draw.rect(self.screen, C_GOLD, r, 2, border_radius=8)
            self.txt(bt, self.font_small, C_WHITE, C_BLACK, r.centerx, r.centery)

        self.txt(self.status_msg, self.font_small, C_GOLD, C_BLACK, self.W//2, self.H-18)

    def draw_grid(self):
        for vis_row in range(self.ROWS):
            for col in range(self.COLS):
                if vis_row == self.ROWS - 1:
                    bg = C_RED_ZONE if (col+vis_row)%2==0 else C_RED_DARK
                elif vis_row == 0:
                    bg = (60,20,80) if (col+vis_row)%2==0 else (40,12,60)
                else:
                    bg = C_LIGHT if (col+vis_row)%2==0 else C_DARK

                rect = self.cell_rect(col, vis_row)
                pygame.draw.rect(self.screen, bg, rect)
                pygame.draw.rect(self.screen, C_BLACK, rect, 2)

                idx = self.vis_to_idx(col, vis_row)
                if idx < 28 and self.grid[idx] in self.piece_imgs:
                    img = self.piece_imgs[self.grid[idx]]
                    self.screen.blit(img, img.get_rect(center=rect.center))

                lbl = self.font_dbg.render(str(idx), True, (140,140,140))
                self.screen.blit(lbl, (rect.x+4, rect.y+4))

        # Gold border on the player's drop row
        drop_vis  = self.ROWS-1 if self.my_player != "p2" else 0
        bdr_color = C_GOLD if self.my_player != "p2" else (200,80,255)
        for col in range(self.COLS):
            pygame.draw.rect(self.screen, bdr_color, self.cell_rect(col, drop_vis), 4)

    def draw_sidebar(self):
        sx = self.BOARD_X + self.BOARD_W + 95
        panel = pygame.Rect(sx-68, self.BOARD_Y, 136, self.BOARD_H)
        pygame.draw.rect(self.screen, C_DARK_BLUE, panel, border_radius=14)
        pygame.draw.rect(self.screen, C_GOLD, panel, 3, border_radius=14)
        self.txt("PIECES", self.font_small, C_GOLD, C_BLACK, sx, self.BOARD_Y+22)

        labels = {1:"PON", 2:"BISH", 3:"ROOK"}
        for i, pid in enumerate([1,2,3]):
            img = self.sidebar_imgs[pid]
            cx, cy = sx, self.BOARD_Y + 80 + i * 175
            rect = img.get_rect(center=(cx, cy))
            self.sidebar_rects[pid] = rect
            if self.dragging_piece != pid:
                self.screen.blit(img, rect)
            self.txt(labels[pid], self.font_dbg, C_WHITE, C_BLACK,
                     cx, cy + img.get_height()//2 + 12)

    def draw_drag(self):
        if self.dragging_piece and self.dragging_piece in self.sidebar_imgs:
            img = self.sidebar_imgs[self.dragging_piece]
            self.screen.blit(img, img.get_rect(center=self.drag_pos))

    def draw_gameover(self):
        ov = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 215))
        self.screen.blit(ov, (0, 0))

        low = self.go_msg.lower()
        if "p1 won" in low:
            winner = "p1"
        elif "p2 won" in low:
            winner = "p2"
        elif "tie" in low:
            winner = "tie"
        else:
            winner = None

        if winner == "tie":
            headline, sub, hcol = "IT'S A TIE!", "Both players fought well.", C_GOLD
        elif self.my_player and winner == self.my_player:
            headline, sub, hcol = "YOU WIN!", "Glorious victory!", C_GREEN
        elif winner in ("p1", "p2"):
            headline, sub, hcol = "YOU LOSE!", "Better luck next time.", (255, 80, 80)
        else:
            headline, sub, hcol = "GAME OVER", "", C_GOLD

        self.txt(headline, self.font_huge, hcol,   C_BLACK, self.W//2, self.H//2 - 110)
        self.txt(sub,      self.font_big,  C_WHITE, C_BLACK, self.W//2, self.H//2 - 30)
        self.txt(self.go_msg, self.font_med, C_TEAL, C_BLACK, self.W//2, self.H//2 + 35)

        self.play_again_rect = self.btn("PLAY AGAIN", self.W//2, self.H//2+110, 260, 58, C_RED_BAR)
        self.txt("ESC to quit", self.font_small, (150,150,150), C_BLACK, self.W//2, self.H//2+175)

    # ---------------------------------------------------------------- #
    # MOVE
    # ---------------------------------------------------------------- #
    def try_place(self, col, sidebar_pid):
        if not self.my_player:
            self.status_msg = "Waiting for player assignment..."
            return
        if self.my_player == "p1":
            actual, idx = sidebar_pid,     col*7 + 0   # bottom
        else:
            actual, idx = sidebar_pid + 3, col*7 + 6   # top
        if self.grid[idx] != 0:
            self.status_msg = f"Column {col+1} start occupied!"
            return
        self._send(f"[{idx}]{{{actual}}}")
        self.status_msg = f"Sent piece {actual} → slot {idx}"

    # ---------------------------------------------------------------- #
    # PLAY AGAIN  (re-exec the process cleanly)
    # ---------------------------------------------------------------- #
    def restart(self):
        try:
            if self.sock:
                self.sock.close()
        except:
            pass
        pygame.quit()
        os.execv(sys.executable, [sys.executable] + sys.argv)

    # ---------------------------------------------------------------- #
    # MAIN LOOP
    # ---------------------------------------------------------------- #
    def run(self):
        while True:
            mx, my = pygame.mouse.get_pos()
            self.drag_pos = (mx, my)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._shutdown(); return
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self._shutdown(); return

                if self.game_over:
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        if self.play_again_rect and self.play_again_rect.collidepoint(mx, my):
                            self.restart()
                else:
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        for pid, r in self.sidebar_rects.items():
                            if r.collidepoint(mx, my):
                                self.dragging_piece = pid

                    if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                        if self.dragging_piece is not None:
                            drop_vis = self.ROWS-1 if self.my_player != "p2" else 0
                            for col in range(self.COLS):
                                if self.cell_rect(col, drop_vis).collidepoint(mx, my):
                                    self.try_place(col, self.dragging_piece)
                                    break
                            self.dragging_piece = None

            self.draw_bg()
            self.draw_header()
            self.draw_grid()
            self.draw_sidebar()
            self.draw_drag()
            self.draw_hud()
            if self.game_over:
                self.draw_gameover()

            pygame.display.flip()
            self.clock.tick(60)

    def _shutdown(self):
        try:
            if self.sock:
                self.sock.close()
        except:
            pass
        pygame.quit()


# ================================================================== #
if __name__ == "__main__":
    # python client.py [Name] [ELO] [ServerIP]


    EatToDefeatClient().run()