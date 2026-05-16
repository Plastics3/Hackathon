class Player:
    def __init__(self, name, elo):
        self.name = name
        self.elo = elo

    def __str__(self):
        return f"Player: {self.name}, Elo: {self.elo}"