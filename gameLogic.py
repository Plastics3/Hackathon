import random


def PlayerNumber():
    return random.randint(1, 2)

def start():
    global GameBoard, ElixirA, ElixirB
    GameBoard = [0] * 27
    for i in range(len(GameBoard)):
        GameBoard[i] = 0

    ElixirA = 10
    ElixirB = 10

def p_win(GameBoard):
    p1 = False
    p2 = False

    # p1
    C = 1
    while C < 28:
        if GameBoard[C] > 3:
            p2 = True
        C += 7

    # p2
    C = 5
    for i in range(4):
        if 0 < GameBoard[C] and GameBoard[C] < 4:
            p1 = True
        C += 7

    return p1, p2


def is_over(p1, p2):
    if p1 or p2:
        return True
    else:
        return False


def results(p1, p2):
    if p1 and p2:
        return "tie"
    if p1:
        return "p1 won!"
    if p2:
        return "p2 won!"

def GameOver():
    p1, p2 = p_win(GameBoard)
    if is_over(p1, p2):
        return results(p1, p2)
    else:
        return "continues"

