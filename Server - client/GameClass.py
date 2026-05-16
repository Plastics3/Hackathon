import random
import re
import ast
import time

class Game:
    def __init__(self, name="Eat To Defeat"):
        self.name = name
        self.GameBoard, self.ElixirA, self.ElixirB = self.start()
        self.GameBoard[0] = 2
        self.P1Data = None
        self.P2Data = None
        self.player = None

    # Logic

    def _eat_pon_1(self, board1, board2, eatstart):
        if eatstart > 6:
            if board1[eatstart - 6] != 0: board2[eatstart - 6] = 0
        if eatstart < 21:
            if board1[eatstart + 8] != 0: board2[eatstart + 8] = 0

    def _eat_pon_2(self, board1, board2, eatstart):
        if eatstart > 7:
            if board1[eatstart - 8] != 0: board2[eatstart - 8] = 0
        if eatstart < 21:
            if board1[eatstart + 6] != 0: board2[eatstart + 6] = 0

    def _eat_bishop_1(self, board1, board2, eatstart):
        if board1[eatstart] > 0 and eatstart < 21:
            if board1[eatstart + 8] != 0: board2[eatstart + 8] = 0
        if board1[eatstart] < 0 and eatstart > 6:
            if board1[eatstart - 8] != 0: board2[eatstart - 8] = 0

    def _eat_bishop_2(self, board1, board2, eatstart):
        if board1[eatstart] > 0 and eatstart < 21:
            if board1[eatstart + 6] != 0: board2[eatstart + 6] = 0
        if board1[eatstart] < 0 and eatstart > 7:
            if board1[eatstart - 8] != 0: board2[eatstart - 8] = 0

    def _eat_rook(self, board1, board2, eatstart):
        if eatstart + 1 < len(board1):
            if board1[eatstart + 1] != 0: board2[eatstart + 1] = 0

    def _eat_rook_2(self, board1, board2, eatstart):
        if eatstart - 1 >= 0:
            if board1[eatstart - 1] != 0: board2[eatstart - 1] = 0

    def _move_1(self, board, move):
        if move + 1 < len(board):
            board[move + 1] = self.GameBoard[move]

    def _move_2(self, board, move):
        if move - 1 >= 0:
            board[move - 1] = self.GameBoard[move]

    def _move_b_1(self, board, move):
        # Local logic for bishop state switching
        piece_val = self.GameBoard[move]
        if move == 0 or move == 7: piece_val = 2
        if move == 14 or move == 21: piece_val = -2
        
        if piece_val > 0 and move + 8 < len(board):
            board[move + 8] = piece_val
        elif piece_val < 0 and move - 6 >= 0:
            board[move - 6] = piece_val

    def update_game_state(self):
        """Processes one 'tick' of the game: Eating then Moving."""
        board = self.GameBoard
        # Phase 1: Eating
        post_eat_board = list(board) # copy
        for i in range(len(board)):
            val = board[i]
            if val == 1: self._eat_pon_1(board, post_eat_board, i)
            elif val in [2, -2]: self._eat_bishop_1(board, post_eat_board, i)
            elif val == 3: self._eat_rook(board, post_eat_board, i)
            elif val == 4: self._eat_pon_2(board, post_eat_board, i)
            elif val in [5, -5]: self._eat_bishop_2(board, post_eat_board, i)
            elif val == 6: self._eat_rook_2(board, post_eat_board, i)

        # Phase 2: Moving
        final_board = [0] * len(board)
        for i in range(len(post_eat_board)):
            piece = post_eat_board[i]
            if piece == 0: continue
            
            if piece == 1: self._move_1(final_board, i)
            elif piece in [2, -2]: self._move_b_1(final_board, i)
            elif piece == 3: self._move_1(final_board, i)
            elif piece == 4: self._move_2(final_board, i)
            elif piece == 6: self._move_2(final_board, i)
            else: final_board[i] = piece
            
        self.GameBoard = final_board

    # Game setup

    def start(self):
        GameBoard = [0] * 27
        ElixirA = 10
        ElixirB = 10
        return GameBoard, ElixirA, ElixirB
    
    #network logic
    def assign_player_data(self, data_string):

        try:
            # 1. Remove the "player" prefix
            # 2. Split by the comma
            raw_data = data_string.replace("player", "").split(",")
            
            if len(raw_data) == 2:
                self.current_player_name = raw_data[0].strip()
                self.current_player_elo = int(raw_data[1].strip())
                
                print(f"Assigned: {self.current_player_name} with {self.current_player_elo} ELO")
            else:
                print("Error: String format is incorrect.")
                
        except Exception as e:
            print(f"Failed to parse player data: {e}")

    def Get_Player_Data(self, client_socket, partner_socket, player):
        try:
            print(f"[INFO] Starting data reception for {player}")
            self.player = player
            while True:
                data = client_socket.recv(1024)
                if not data: break
                
                decoded = data.decode()
                print(f"Received from {player}: {decoded}")
                if decoded.startswith("player"):
                    partner_socket.send(decoded.encode())
                boardPosition, pieceNumber = self.Parse_Move(decoded)
                if self.Is_Legal_Move(boardPosition, pieceNumber, player):
                    self.GameBoard[boardPosition] = pieceNumber
                    if player == "p1":
                        self.ElixirA -= 1
                    else:
                        self.ElixirB -= 1
                
                if player == "p1":
                    self.P1Data = decoded
                else:
                    self.P2Data = decoded
                
        except Exception as e:
            print(f"[ERROR] {player} data: {e}")
        finally:
            client_socket.close()

    def Game_state(self, client_socket, partner_socket):
        try:
            while True:
                time.sleep(1.2)  # Adjust the frequency of updates as needed
                print(self.GameBoard)
                self.update_game_state()
                print(self.GameBoard)
                self.send_game_state(client_socket)
                self.send_game_state(partner_socket)
                if self.GameOver() != "continues":
                    print(f"[GAME OVER] Result: {self.GameOver()}")
                    break
                
        except Exception as e:
            print(f"[ERROR] Sending game state: {e}")
            return
        

    def send_game_state(self, client_socket):
        try:
            state_message = f"{self.GameBoard}"
            client_socket.send(state_message.encode())
        except Exception as e:
            print(f"[ERROR] Sending game state: {e}")

    def is_valid_format(self,message):
        try:
            # returns true if it matches the format [number]{number}, where the first number is 0-27 and the second is 1-7
            pattern = r"^\[(\d+)\]\{(\d+)\}$"
            
            match = re.match(pattern, message)
            
            if match:
                
                pos = int(match.group(1))
                piece = int(match.group(2))
                
                if 0 <= pos < 28 and 1 <= piece <= 7:
                    return True
                    
            return False
        except Exception as e:
            print(f"[ERROR] Validating format: {e}")
            return False


    def Parse_Move(self, message):
        try:
            if not self.is_valid_format(message):
                print(f"[ERROR] Invalid move format: {message}")
                return None, None
            if message.lower() == "quit":
                return None, None
            
            match = re.findall(r'\d+', message)

            if match:
                boardPlace = int(match[0])
                pieceNumber = int(match[1])
                return boardPlace, pieceNumber
        except Exception as e:
            print(f"[ERROR] Parsing move: {e}")

    def Is_Legal_Move(self, boardPlace, pieceNumber, playerNumber):
        legal = False
        if boardPlace is None or pieceNumber is None:
            return False
        if self.GameBoard[boardPlace] != 0:
            return False
        if self.ElixirA <= 0 and playerNumber == "p1":
            return False
        if self.ElixirB <= 0 and playerNumber == "p2":
            return False
        if pieceNumber > 0 and pieceNumber < 4 and playerNumber != "p1":
            return False
        if pieceNumber > 3 and pieceNumber < 7 and playerNumber != "p2":
            return False
            
            
        blue_starts = [0, 7, 14, 21]
        red_starts = [6, 13, 20, 27]

        if 0 < pieceNumber < 4:
            return boardPlace in blue_starts
        if 3 < pieceNumber < 7:
            return boardPlace in red_starts
        return False
    

    #win condition check
    def p_win(self, GameBoard):
        p1, p2 = False, False
        # P1 check (simplified logic)
        C = 1
        while C < 27: # Using 27 as per your board size
            if GameBoard[C] > 3: p2 = True
            C += 7
        # P2 check
        C = 5
        for _ in range(4):
            if 0 < GameBoard[C] < 4: p1 = True
            C += 7
        return p1, p2
    
    def Is_Board_Empty(self, GameBoard):
        for cell in GameBoard:
            if cell != 0: return False
        return True

    def GameOver(self):
        p1, p2 = self.p_win(self.GameBoard)
        if p1 or p2:
            if p1 and p2:
                return "tie"
            if self.Is_Board_Empty(self.GameBoard) and self.ElixirA == 0 and self.ElixirB == 0:
                return "tie"
            return "p1 won!" if p1 else "p2 won!"
        return "continues"
    
    