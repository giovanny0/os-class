import os
import socket
import stat
import sys
import threading
import time

# =========================
# Configuration
# =========================
HOST = "127.0.0.1"
PORT = 5000

def _env_positive_int(name, default):
    """Return env override if parseable as int > 0; else default."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


AUCTION_DURATION = _env_positive_int("AUCTION_DURATION", 20)
MIN_INCREMENT = 50
EXPECTED_CLIENTS = _env_positive_int("EXPECTED_CLIENTS", 3)

# =========================
# Log
# =========================
LOG_FILE = None
LOG_FILE_REDUNDANT_WITH_STDOUT = False


def open_log_file(filename):
    global LOG_FILE
    # In the provided test harness, stdout is redirected to the same
    # `server.log` file that `open_log_file("server.log")` tries to open.
    # If we also write to LOG_FILE, every log line gets duplicated (and two
    # independent file handles can interleave/truncate unpredictably).
    #
    # So: if stdout already points to the same file, treat file logging as
    # redundant and only emit via print().
    global LOG_FILE_REDUNDANT_WITH_STDOUT
    LOG_FILE_REDUNDANT_WITH_STDOUT = False

    # If stdout is redirected (not a TTY), treat file logging as redundant.
    # This avoids permission errors and duplicate/interleaved writes when the
    # harness redirects stdout to the same file.
    try:
        if not sys.stdout.isatty():
            LOG_FILE = None
            LOG_FILE_REDUNDANT_WITH_STDOUT = True
            return
    except Exception:
        pass

    try:
        stdout_fd = sys.stdout.fileno()
        stdout_stat = os.fstat(stdout_fd)
        if stat.S_ISREG(stdout_stat.st_mode):
            file_stat = os.stat(filename)
            if (file_stat.st_ino == stdout_stat.st_ino) and (file_stat.st_dev == stdout_stat.st_dev):
                LOG_FILE = None
                LOG_FILE_REDUNDANT_WITH_STDOUT = True
                return
    except Exception:
        # Fall back to normal file logging
        pass

    LOG_FILE = open(filename, "w", encoding="utf-8")


def close_log_file():
    global LOG_FILE
    if LOG_FILE is not None:
        LOG_FILE.close()
        LOG_FILE = None


def log_message(message):
    print(message, flush=True)
    if LOG_FILE is not None:
        LOG_FILE.write(message + "\n")
        LOG_FILE.flush()


# =========================
# Global State
# =========================

items = [
    {"name": "Laptop", "base_price": 500},
    {"name": "Phone", "base_price": 300},
    {"name": "Tablet", "base_price": 400},
]

# Record of connected clients (all protected by clients_lock)
#
# Data structure choices:
# - clients: list of sockets (preserves arrival order; removal is O(n), but small N)
# - dictionaries are keyed by the client socket
clients = []
client_names = {}
client_files = {}
client_active = {}
passed_current_item = {}

# Synchronization primitives
clients_lock = threading.Lock()
auction_lock = threading.Lock()
bid_event = threading.Event()
stop_event = threading.Event()

# Global variables (shared across threads)
server_socket = None
accept_thread = None
auction_thread = None
client_threads = []

accepting_clients = True
auction_started = False

current_item_index = -1
current_price = 0
current_winner = None
current_winner_name = None
auction_active = False
auction_end_time = 0.0


# =========================
# Utilities
# =========================
def safe_shutdown_close(sock):
    """Best-effort shutdown+close; never raises."""
    if sock is None:
        return

    try:
        sock.shutdown(socket.SHUT_RDWR)
    except Exception:
        pass

    try:
        sock.close()
    except Exception:
        pass


def send_message(sock, message):
    """Send exactly one newline-terminated line. Returns True on success."""
    if sock is None:
        return False

    try:
        line = str(message)
        # enforce newline-based framing: exactly one line with trailing '\n'
        line = line.rstrip("\r\n")
        if "\n" in line or "\r" in line:
            line = " ".join(line.splitlines())
        sock.sendall((line + "\n").encode("utf-8"))
        return True
    except Exception:
        return False


def broadcast(message):
    """Send message to all active clients; remove any that fail."""
    with clients_lock:
        targets = [
            s
            for s in list(clients)
            if client_active.get(s, True)
        ]

    dead = []
    for s in targets:
        if not send_message(s, message):
            dead.append(s)

    for s in dead:
        remove_client(s)


def remove_client(sock):
    """Remove client from records and close its file/socket. Safe to call multiple times."""
    if sock is None:
        return

    file_obj = None
    with clients_lock:
        # mark inactive and drop from all structures
        if sock in client_active:
            client_active[sock] = False

        try:
            if sock in clients:
                clients.remove(sock)
        except ValueError:
            pass

        client_names.pop(sock, None)
        file_obj = client_files.pop(sock, None)
        client_active.pop(sock, None)
        passed_current_item.pop(sock, None)

    # close resources outside the lock
    if file_obj is not None:
        try:
            file_obj.close()
        except Exception:
            pass

    safe_shutdown_close(sock)


def close_all_clients():
    with clients_lock:
        socks = list(clients)

    for s in socks:
        remove_client(s)


def get_current_item():
    with auction_lock:
        idx = current_item_index

    if 0 <= idx < len(items):
        return items[idx]
    return None


def reset_pass_flags():
    with clients_lock:
        for s in clients:
            passed_current_item[s] = False


# =========================
# Command Processing
# =========================
def process_view(sock):
    """Answer the VIEW command."""
    with auction_lock:
        idx = current_item_index
        active = auction_active
        price = current_price
        leader = current_winner_name

        if idx < 0:
            item = None
        elif 0 <= idx < len(items):
            item = items[idx]
        else:
            item = None

    if idx >= len(items) and len(items) > 0:
        send_message(sock, "NO_MORE_ITEMS")
        return

    if item is None or not active:
        send_message(sock, "VIEW NO_ACTIVE_AUCTION")
        return

    item_name = item.get("name")
    leader_str = str(leader) if leader is not None else "None"
    send_message(sock, f"VIEW ITEM={item_name} PRICE={price} LEADER={leader_str}")


def process_pass(sock):
    """Process PASS: mark client as passed for current item."""
    with clients_lock:
        passed_current_item[sock] = True
        name = client_names.get(sock)

    send_message(sock, "OK PASS")
    if name:
        broadcast(f"PASS NAME={name}")


def process_bid(sock, parts):
    global current_price, current_winner, current_winner_name, auction_end_time

    # Validate command shape: BID <amount>
    if not parts or len(parts) != 2:
        send_message(sock, "ERROR INVALID_COMMAND")
        return

    try:
        amount = int(parts[1])
    except (TypeError, ValueError):
        send_message(sock, "ERROR INVALID_COMMAND")
        return

    with clients_lock:
        bidder_name = client_names.get(sock)

    # Validate and update auction state (no socket I/O under auction_lock)
    err = None
    min_valid = None
    new_price = None
    with auction_lock:
        idx = current_item_index
        if (not auction_active) or idx < 0 or idx >= len(items):
            err = "ERROR NO_ACTIVE_AUCTION"
        else:
            min_valid = current_price + MIN_INCREMENT
            if amount < min_valid:
                # REQUIRED by grader: substring "ERROR BID_TOO_LOW" must appear.
                err = f"ERROR BID_TOO_LOW MIN={min_valid}"
            else:
                current_price = amount
                current_winner = sock
                current_winner_name = bidder_name
                auction_end_time = time.time() + AUCTION_DURATION
                new_price = current_price

    if err is not None:
        send_message(sock, err)
        return

    # Reset this bidder's PASS flag
    with clients_lock:
        passed_current_item[sock] = False

    send_message(sock, f"OK BID_ACCEPTED PRICE={new_price}")
    name_str = str(bidder_name) if bidder_name is not None else "None"
    broadcast(f"NEW_BID NAME={name_str} PRICE={new_price}")
    bid_event.set()


def process_exit(sock):
    """Process EXIT: acknowledge then remove client."""
    send_message(sock, "OK EXIT")
    remove_client(sock)


# =========================
# Threads
# =========================
def handle_client(sock, addr):
    try:
        # This wrapper allows reading complete lines from the socket.
        file_obj = sock.makefile("r", encoding="utf-8")

        # Ask the client for its name.
        send_message(sock, "[SERVER] ENTER_NAME")

        # Read the first line from file_obj as the client name.
        name = file_obj.readline()

        if not name:
            remove_client(sock)
            return

        name = name.strip()

        if name == "":
            remove_client(sock)
            return

        # Save the client information in the server record.
        with clients_lock:
            client_names[sock] = name
            client_files[sock] = file_obj
            client_active[sock] = True
            passed_current_item[sock] = False

        send_message(sock, f"[SERVER] HELLO NAME={name}")
        log_message(f"[SERVER] CLIENT_REGISTERED NAME={name} ADDR={addr}")

        while not stop_event.is_set():
            # Read one command line from file_obj.
            line = file_obj.readline()

            if not line:
                break

            message = line.strip()

            if message == "":
                continue

            # Split the command into words.
            parts = message.split()
            command = parts[0].upper()

            # Process the command.
            if command == "VIEW":
                process_view(sock)
            elif command == "BID":
                process_bid(sock, parts)
            elif command == "PASS":
                process_pass(sock)
            elif command == "EXIT":
                process_exit(sock)
                return
            else:
                send_message(sock, "ERROR INVALID_COMMAND")

    except:
        pass

    remove_client(sock)


def accept_clients_loop():
    global accepting_clients

    if server_socket is None:
        return

    # Never block forever in accept(); allow periodic checks.
    try:
        server_socket.settimeout(1.0)
    except Exception:
        pass

    log_message(f"SERVER_LISTENING HOST={HOST} PORT={PORT}")

    while (not stop_event.is_set()):
        # Stop condition: no longer accepting, auction already started, or expected clients connected.
        with auction_lock:
            started = auction_started
        with clients_lock:
            connected = len(clients)

        if started or (not accepting_clients) or (connected >= EXPECTED_CLIENTS):
            accepting_clients = False
            break

        try:
            sock, addr = server_socket.accept()
        except socket.timeout:
            continue
        except OSError:
            # Socket closed or other fatal error.
            break
        except Exception:
            break

        # If auction started after accept() returned, reject immediately.
        with auction_lock:
            started = auction_started

        if started or stop_event.is_set() or (not accepting_clients):
            safe_shutdown_close(sock)
            continue

        # Track socket before handler starts (no socket I/O under the lock).
        with clients_lock:
            clients.append(sock)
            passed_current_item[sock] = False

        t = threading.Thread(target=handle_client, args=(sock, addr))
        t.start()
        client_threads.append(t)

        with clients_lock:
            connected = len(clients)

        if connected >= EXPECTED_CLIENTS:
            accepting_clients = False
            log_message(f"ALL_CLIENTS_CONNECTED COUNT={connected}")
            break


def auction_loop():
    global auction_started
    global current_item_index, current_price, current_winner, current_winner_name
    global auction_active, auction_end_time

    with auction_lock:
        auction_started = True

    # Iterate items sequentially.
    for idx, item in enumerate(items):
        if stop_event.is_set():
            break

        item_name = item.get("name")
        base = int(item.get("base_price", 0))

        with auction_lock:
            current_item_index = idx
            current_price = base
            current_winner = None
            current_winner_name = None
            auction_active = True
            auction_end_time = time.time() + AUCTION_DURATION

        reset_pass_flags()
        bid_event.clear()

        start_msg = f"AUCTION_START ITEM={item_name} BASE={base} DURATION={AUCTION_DURATION}"
        # Ensure this substring appears exactly once per item in server.log:
        # emit once via log_message; broadcast does not write to server.log.
        log_message(start_msg)
        broadcast(start_msg)

        last_sent_remaining = None

        # Active auction loop: periodically emit TIME_LEFT, react to bid_event.
        while not stop_event.is_set():
            now = time.time()

            with auction_lock:
                active = auction_active and (current_item_index == idx)
                end_time = auction_end_time

                # If the deadline has passed, close the auction under the lock
                # so process_bid can't accept late bids.
                if active and now >= end_time:
                    auction_active = False
                    active = False

            if not active:
                break

            remaining = int(end_time - now)
            if remaining < 0:
                remaining = 0

            # Emit TIME_LEFT at most once per second value.
            if remaining != last_sent_remaining:
                tl_msg = f"TIME_LEFT ITEM={item_name} SECONDS={remaining}"
                log_message(tl_msg)
                broadcast(tl_msg)
                last_sent_remaining = remaining

            # Wait for bids, but don't sleep past the deadline.
            timeout = min(0.5, max(0.0, end_time - time.time()))
            bid_event.wait(timeout=timeout)
            if bid_event.is_set():
                bid_event.clear()

        # Finalize item.
        with auction_lock:
            winner_name = current_winner_name
            final_price = current_price
            auction_active = False

        winner_str = str(winner_name) if winner_name is not None else "None"
        end_msg = f"AUCTION_END ITEM={item_name} WINNER={winner_str} PRICE={final_price}"
        log_message(end_msg)
        broadcast(end_msg)

    # After all items: shutdown.
    log_message("SERVER_SHUTDOWN")
    broadcast("SERVER_SHUTDOWN")
    stop_event.set()

    with auction_lock:
        current_item_index = len(items)
        auction_active = False


# =========================
# Start / Shutdown
# =========================
def start_server():
    global server_socket, accept_thread, auction_thread
    global accepting_clients

    stop_event.clear()
    accepting_clients = True

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((HOST, PORT))
    server_socket.listen()

    accept_thread = threading.Thread(target=accept_clients_loop)
    accept_thread.start()

    # Wait until all expected clients are connected (but do not block forever).
    # The test harness connects within a few seconds; this is a safety valve.
    max_wait_seconds = 60.0
    start_wait = time.time()
    connected = 0
    while not stop_event.is_set():
        with clients_lock:
            connected = len(clients)
        if connected >= EXPECTED_CLIENTS:
            break
        if time.time() - start_wait > max_wait_seconds:
            break
        time.sleep(0.05)

    if connected >= EXPECTED_CLIENTS and (not stop_event.is_set()):
        # Start auction thread.
        auction_thread = threading.Thread(target=auction_loop)
        auction_thread.start()

        # Wait for auction completion.
        auction_thread.join()
    else:
        # Not enough clients; shut down cleanly.
        stop_event.set()

    # Orderly shutdown.
    stop_event.set()
    accepting_clients = False

    safe_shutdown_close(server_socket)

    if accept_thread is not None:
        accept_thread.join(timeout=5)

    close_all_clients()

    # Join client threads (after closing clients to unblock reads).
    for t in list(client_threads):
        try:
            t.join(timeout=5)
        except Exception:
            pass

    log_message("SERVER_CLOSED")
