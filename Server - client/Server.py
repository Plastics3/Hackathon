import socket
import threading
import random
from GameClass import Game

HOST = "0.0.0.0"  # Listen on localhost
PORT = 5555

waitingClients = []
clients = []
clients_lock = threading.Lock()


def PlayerNumber():
    return random.randint(1, 2)


def HandlePairclient(FirstClient, SecondClient):
    # Pair two clients together and start a new game
    game = Game()
    
    try:
        # Randomly decide which client is player 1 and which is player 2
        if PlayerNumber() == 2:
            FirstClient, SecondClient = SecondClient, FirstClient

        # Send a message to each client telling them which player they are
        send_message(FirstClient, "You are player 1")
        send_message(SecondClient, "You are player 2")

        # START SIMULTANEOUS LISTENING:
        # thread for each player
        t1 = threading.Thread(target=game.Get_Player_Data, args=(FirstClient,SecondClient,  "p1"), daemon=True)
        t2 = threading.Thread(target=game.Get_Player_Data, args=(SecondClient, FirstClient, "p2"), daemon=True)
        t3 = threading.Thread(target=game.Game_state, args=(FirstClient, SecondClient), daemon=True)
        t1.start()
        t2.start()
        t3.start()

        # The main game loop runs while the threads deal with incoming data
        while True:
            # Check if one quit or if the game is over
            if not t1.is_alive() or not t2.is_alive():
                print("[GAME OVER] A player disconnected.")
                break

            if game.GameOver() != "continues":
                print(f"[GAME OVER] Result: {game.GameOver()}")
                send_message_to_a_match(FirstClient, SecondClient, f"Game Over! {game.GameOver()}")
                #kick both clients out of the game
                FirstClient.close()
                SecondClient.close()
                break


    except Exception as e:
        print(f"[ERROR] Handling pair: {e}")


def send_message(client_socket, message):
    #try to sent a message to a client, if it fails, print an error message
    try:
        client_socket.send(message.encode())
    except Exception as e:
        print(f"[ERROR] Sending message to {client_socket.getpeername()}: {e}")

def send_message_to_a_match(FirstClient, SecondClient, message):
    #try to sent a message to a client, if it fails, print an error message
    try:
        FirstClient.send(message.encode())
        SecondClient.send(message.encode())
    except Exception as e:
        print(f"[ERROR] Sending message to {FirstClient.getpeername()} and {SecondClient.getpeername()}: {e}")


def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()

    print(f"[LISTENING] Server listening on {HOST}:{PORT}")

    while True:
        client_socket, address = server.accept()
        print(f"[NEW CONNECTION] {address} connected.")

        with clients_lock:
            # If someone is waiting, pair them up
            if len(waitingClients) > 0:
                partner_socket = waitingClients.pop(0)
                
                send_message(partner_socket, "You have been paired with a partner!")
                send_message(client_socket, "You have been paired with a partner!")

                # Pass BOTH sockets to the handler
                thread = threading.Thread(
                    target=HandlePairclient,
                    args=(partner_socket, client_socket),
                    daemon=True
                )
                thread.start()
                
            # If no one is waiting, add to the waiting list
            else:
                waitingClients.append(client_socket)
                send_message(client_socket, "Waiting for a partner to connect...")

        print(f"[ACTIVE CONNECTIONS] {threading.active_count() - 1}")


if __name__ == "__main__":
    start_server()