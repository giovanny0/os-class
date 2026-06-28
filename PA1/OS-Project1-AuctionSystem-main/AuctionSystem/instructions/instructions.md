# Programming Project: Concurrent Auction System in Python

## Project Description

This project implements a real-time auction system using Python, TCP sockets, and threads. The system consists of one server and multiple clients. The server manages a sequence of auctioned objects, and clients connect to the server to observe the current auction, place bids, decline participation in a specific item, or exit the system.

Each auctioned object has a name and a base price. The server must wait for a fixed number of clients before starting the auction process. Once the required number of clients has connected, the server stops accepting new connections and begins auctioning the objects one by one.

Each object remains active for 20 seconds. If a client places a valid bid, the current price is updated and the timer restarts from 20 seconds. Every new bid must increase the current price by at least 50 dollars. If the timer expires and no new valid bid is received, the object is assigned to the last valid bidder. If no valid bids are made for that item, the object is declared unsold.

The objective of the project is to practice concurrent programming, synchronization of shared data, inter-thread coordination, and client-server communication using the standard Python libraries.

---

## General Requirements

- The solution must be implemented in Python and divided into the following files:
  - `server_main.py`
  - `server_functions.py`
  - `client_main.py`
  - `client_functions.py`

- The implementation must use Python threads and TCP sockets. Rely on the modules `socket`, `threading`, `time`, and `sys`. No external libraries are required.

- Fixed communication parameters:
  - `HOST = "127.0.0.1"`
  - `PORT = 5000`

- All important events must be displayed on the console and also written to a log file. Use helper functions such as `open_log_file()`, `log_message()`, and `close_log_file()` instead of `print()` for auction messages.

---

## Server Responsibilities

1. Create a TCP server socket, bind it to `HOST` and `PORT`, and call `listen()` to accept connections. A typical server socket is created with `socket.socket(socket.AF_INET, socket.SOCK_STREAM)` and activated with `bind((HOST, PORT))` and `listen()`.

2. Wait until exactly three clients connect. Every accepted client must be handled in a dedicated thread (e.g., `threading.Thread(target=..., args=(...))`) that is started with `start()` and later synchronized with `join()`.

3. Keep a record of connected clients. For each client the server must store at least:
   - the client socket
   - the client name
   - the text-based file object associated with that socket
   - whether the client is still active
   - whether the client has declined the current auctioned item

4. Register each client: after connecting, each client sends its name. The server must store and associate that name with the client socket to later identify who placed bids and who won items.

5. Once the required number of clients has connected, stop accepting new clients and start one additional thread to manage the auction timer and the progression of auctioned items (the auction loop).

6. Maintain the current auction state using shared global variables such as the current item, the current price, the current winner, and the auction deadline. Protect shared variables with synchronization primitives: use one lock for client-related structures and one lock for auction-related structures (e.g., `threading.Lock()` used via `with lock:`).

7. Use an event object to notify the timer thread whenever a new valid bid has arrived. Use `threading.Event()` methods `set()`, `clear()`, and `wait(timeout)`.

---

## Auction Flow (Server)

- The item list must be explicitly defined in the server code as a list of dictionaries with fields `name` and `base_price`. Example:

```
items = [
    {'name': 'Laptop', 'base_price': 500},
    {'name': 'Phone',  'base_price': 300},
    {'name': 'Tablet', 'base_price': 400},
]
```

- For every item the server must:
  - initialize the auction state by setting the base price
  - clear the current winner
  - mark the auction as active
  - compute the deadline as `time.time() + 20` seconds
  - notify all clients that a new auction has started

---

## Timer and Bidding

1. Manage the timer: while the auction is active, periodically compute how many seconds remain before expiration (use `time.time()` and `time.sleep()`), and send `TIME_LEFT` messages so the remaining time can be observed by clients.

2. Process bids: when a client sends `BID <amount>`, the server must verify:
   - an auction is active
   - the amount is a valid integer
   - the bid increases the current price by at least 50

   If valid, update the shared auction state safely, change the current winner, and reset the deadline to 20 seconds from the current moment.

3. When the deadline expires with no new valid bids, assign the item to the last valid bidder or declare it unsold if there were none.

---

## Client Responsibilities

Each client connects to the server using a TCP socket (`socket.socket(socket.AF_INET, socket.SOCK_STREAM)`) and `connect((HOST, PORT))`.

1. The client must send its user name as the first line of communication.

2. Supported commands (sent as complete text lines):
   - `VIEW` — request current item, price, and leader
   - `BID <amount>` — attempt to place a bid (server validates)
   - `PASS` — decline participation in the current item
   - `EXIT` — disconnect cleanly

3. The client should use two threads:
   - a receiving thread that continuously reads lines from the server (recommended: use `sock.makefile("r", encoding="utf-8", newline="\n")` and `readline()`), displays them, and logs using `log_message()`; it must terminate on `SERVER_SHUTDOWN` or socket close
   - a sending thread that reads user input from standard input and sends it to the server (use `sock.sendall((message + "\n").encode("utf-8"))`)

4. The first line entered by the user must be the client name. For bids, send lines such as `BID 650`. The client does not validate minimum increments — the server enforces validation.

5. Coordinate both threads and perform a clean shutdown using `shutdown()` and `close()`; the main client function must `join()` both threads before exiting.

Example interaction:

```
[SERVER] AUCTION_START ITEM=Laptop BASE=500 DURATION=20
[SERVER] TIME_LEFT ITEM=Laptop SECONDS=19
> BID 550
[SERVER] OK BID_ACCEPTED PRICE=550
[SERVER] NEW_BID NAME=Alice PRICE=550
```

Invalid bid example:

```
[SERVER] AUCTION_START ITEM=Phone BASE=300 DURATION=20
> BID 320
[SERVER] ERROR BID_TOO_LOW MIN=350
```

---

## Shared Global Variables and Synchronization

Minimum shared variables the server must maintain:

- `current_price` — current price of the active auction
- `current_winner` — socket of the current leader
- `current_winner_name` — name of the current leader
- `auction_active` — indicates whether the auction is running
- `auction_end_time` — absolute expiration time of the current auction

Shared client structures the server must manage:

- `clients`
- `client_names`
- `client_files`
- `client_active`
- `passed_current_item`

To protect these structures, the solution must use:

- `clients_lock`
- `auction_lock`
- `bid_event`
- `stop_event`

---

## Important Notes

- The server must not accept new clients after the auction process has started.
- Each object must begin from its base price.
- The minimum increment is fixed at 50 dollars.
- The auction duration is fixed at 20 seconds (tests may use shorter durations).

- The provided code includes `TODO` markers where missing logic should be filled — the goal is correct thread synchronization, client-server communication, and resource cleanup, not merely making the program run.

---

## Evaluation Tests (summary)

The automatic grading focuses on:

1. Use of concurrency mechanisms (10 points) — correct use of threads in server and clients.
2. Use of socket communication (10 points) — TCP usage with fixed host/port.
3. Correct server startup and client connection handling (20 points).
4. Correct auction execution (15 points) — correct item processing and outcomes.
5. Validation of bids (10 points) — distinguish valid/invalid bids per minimum increment.
6. Reception of asynchronous messages (10 points) — clients receive server updates while auction runs.
7. Timer behavior (5 points) — functioning auction timer reacting to new bids.
8. Clean termination and resource management (20 points) — sockets closed, threads finished.

---

End of consolidated instructions.

---

## Diagram (PlantUML)

The architecture diagram is provided as a PlantUML source file at `auction_diagram.puml`.

![Auction System Diagram](auction_diagram.png)

You can view or render it using one of these options:

- Locally using PlantUML jar (requires Java and the PlantUML jar):

```bash
java -jar plantuml.jar -tpng auction_diagram.puml
# produces auction_diagram.png in the same folder
```

- Using the PlantUML server (no local tools needed):

1. Compress and encode the PlantUML source and append it to the server URL `https://www.plantuml.com/plantuml/png/`.
2. Or copy the contents of `auction_diagram.puml` into the public online editor at https://www.plantuml.com/plantuml/ and render.

- The PlantUML source (for reference) is:

```puml
@startuml
skinparam componentStyle rectangle
skinparam shadowing false

title Auction System Architecture

rectangle "Auction server" as AuctionServer {
   rectangle "Socket server" as SocketServer
}

rectangle "Client: Ana\nSocket client" as Ana
rectangle "Client: Gabriel\nSocket client" as Gabriel
rectangle "Client: Laia\nSocket client" as Laia

Ana <--> AuctionServer : connect / receive updates
Gabriel <--> AuctionServer : connect / receive updates
Laia <--> AuctionServer : connect / receive updates

note right of AuctionServer
   The server coordinates auctions,
   manages shared state and timer
end note

@enduml
```
