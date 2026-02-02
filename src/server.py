"""
Main Server Code
"""
import logging
import os
import signal
import socket
import ssl
import sys
import threading
import time

import requests

from socket import timeout
from src.algos.binary import binary_search_lines
from src.algos.bitap import bitap_search
from src.algos.boyer_moore import boyer_moore_search
from src.algos.dfa import dfa_search
from src.algos.epsm import epsm_exact_match
from src.algos.hash import set_search
from src.algos.kmp import kmp_search
from src.algos.naive import naive_search
from src.algos.rk import rk_search
from src.algos.z import z_algo_search
from src.config import load_config

# Determine the log directory based on the operating system
log_dir = "/var/log" if sys.platform.startswith("linux") else os.path.join(os.path.dirname(__file__), "..", "logs")
# Create the log directory if it doesn't exist
if not os.path.exists(log_dir):
    os.makedirs(log_dir)
log_file_path = os.path.abspath(os.path.join(log_dir, "server.log"))
logging.basicConfig(
    level=logging.DEBUG,
    filename=log_file_path,
    filemode="w",
    format="%(asctime)s - %(levelname)s - %(message)s",
    force=True,
)

# Load configuration settings from the configuration file
CONFIG: dict = load_config()
"""
Load configuration settings from config file.
Returns:
    dict: Configuration settings.
"""

HOST: str = CONFIG["host"]
PORT: int = CONFIG["port"]
MAX_CONNECTIONS: int = CONFIG["max_connections"]
FILE_PATH: str = CONFIG["filepath"]
REREAD_ON_QUERY: bool = CONFIG["reread_on_query"]
SSL_ENABLED: bool = CONFIG["ssl_enabled"]
CERT_FILE: str = CONFIG["cert_file"]
KEY_FILE: str = CONFIG["key_file"]
ALGO_SELECTED: str = CONFIG["algorithm"]


# Load file into a set for fast lookup if REREAD_ON_QUERY is False
def load_file(file_path: str) -> list[str]:
    """Load file lines into a set."""
    try:
        with open(file_path, "r") as f:
            return list(set(line.strip() for line in f))
    except FileNotFoundError:
        raise FileNotFoundError(f"File {file_path} not found")


# Algorithms to be used
ALGORITHMS = {'naive': naive_search, 'kmp': kmp_search, 'boyer_moore': boyer_moore_search,
              'dfa': dfa_search, 'z_algo': z_algo_search, 'rk': rk_search, 'bitmap': bitap_search,
              'binary': binary_search_lines, 'hash': set_search, 'epsm': epsm_exact_match}


class TCPServer:
    """
    A simple TCP server that handles client connections.
    """

    def __init__(self, host: str, port: int, max_connections: int, file_path: str, reread_on_query: bool,
                 algorithm: str, ssl_enabled: bool, cert_file: str, key_file: str):
        self.preloaded_lines: list[str] = []
        self.host = host
        self.port = port
        self.max_connections = max_connections
        self.file_path = file_path
        self.reread_on_query = reread_on_query
        self.ssl_enabled = ssl_enabled
        self.cert_file = cert_file
        self.key_file = key_file
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # Track active client threads
        self.active_threads: list = []
        self.active_clients: list = []
        # Thread-safe lock for managing threads and clients
        self.lock = threading.Lock()
        # Signal for graceful shutdown
        self.shutdown_event = threading.Event()
        if algorithm not in ALGORITHMS:
            raise ValueError(f"Algorithm {algorithm} is not supported. must be one of {list(ALGORITHMS.keys())}")
        self.algorithm = ALGORITHMS[algorithm]
        print('algo selected', ALGO_SELECTED, self.algorithm)
        self.bind()

    def bind(self):
        """
        Bind the server socket to the specified host and port.
        """
        try:
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
        except OSError as bind_error:
            if self.server_socket:
                self.server_socket.close()
            raise RuntimeError(f'Failed to bind: {bind_error}') from bind_error

    def start(self):
        """
        Start the server and accept client connections.
        """

        # Validate file_path before proceeding
        if not self.file_path:
            logging.error("No file path provided")
            return

        logging.debug(f"Server started on {self.host}:{self.port}")
        # Ensure the search data directory exists
        if not os.path.exists(self.file_path):
            logging.info(f"File path does not exist: {self.file_path}. Creating directory.")
            os.makedirs(os.path.dirname(self.file_path), exist_ok=True)

        print("=========Downloading File=========")
        try:
            response = requests.get(
                "https://tests.quantitative-analysis.com/200k.txt", stream=True
            )
            print("=========Downloaded File=========")

        except requests.ConnectionError as rce:
            logging.error(f"Connection error: {rce}")
            return
        try:
            with open(self.file_path, "wb") as fd:
                chunks = response.iter_content(chunk_size=1024)
                for chunk in chunks:
                    fd.write(chunk)
            if not self.reread_on_query:
                try:
                    self.preloaded_lines = load_file(self.file_path)
                    logging.info("File preloaded into memory")
                except Exception as exc:
                    logging.error(f"Error: {exc}")
                    self.server_socket.close()
                    return  # Exit the start method after a critical error
        except FileNotFoundError:
            logging.error(f"No file path provided")
            return
        logging.debug(f"Server is starting on {self.host}:{self.port}")
        try:

            if self.ssl_enabled:
                # Check if SSL certificate and key files exist
                try:
                    if not os.path.exists(self.cert_file) or not os.path.exists(self.key_file):
                        logging.error("SSL certificate or key file not found")
                        sys.exit(1)
                    # Enable SSL authentication
                    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                    context.load_cert_chain(
                        certfile=self.cert_file, keyfile=self.key_file,
                    )
                    self.server_socket = context.wrap_socket(
                        self.server_socket, server_side=True
                    )
                    logging.info("SSL is enabled for the server")
                except ssl.SSLError as e:
                    logging.error(f"SSL Handshake Error: {str(e)}. ")
                    sys.exit(1)

                except Exception as e:
                    logging.error(f"Error during connection acceptance: {e}")
                    sys.exit(1)
            else:
                logging.info("SSL is not enabled for the server")
            try:
                self.server_socket.listen(self.max_connections)
                while not self.shutdown_event.is_set():
                    try:
                        # Timeout to check shutdown event
                        self.server_socket.settimeout(1.0)
                        client_socket, addr = self.server_socket.accept()
                        logging.debug(f"Connection from {addr}")
                        with self.lock:
                            self.active_clients.append((client_socket, addr))
                        thread = threading.Thread(
                            target=self.handle_client, args=(client_socket, addr), daemon=True
                        )
                        with self.lock:
                            self.active_threads.append(thread)
                        thread.start()
                    except socket.timeout:
                        continue
            except Exception as e:
                logging.error(f"Error in server loop: {e}")
            finally:
                self.shutdown()
        except Exception as e:
            logging.error(f"Error starting server: {e}")

    def shutdown(self):
        print('Initializing shutdown')
        self.shutdown_event.set()
        try:
            self.server_socket.close()
            logging.info("Server socket closed successfully.")
        except Exception as e:
            logging.error(f"Error closing server socket: {e}")

        with self.lock:
            for client_socket, addr in self.active_clients:
                try:
                    client_socket.sendall(b"Server is shutting down\n")
                    client_socket.close()
                    logging.debug(f"Notified and closed client {addr}")
                except Exception as e:
                    logging.error(f"Error closing client {addr}: {e}")
            self.active_clients.clear()

        # Wait for active threads to complete
        with self.lock:
            threads = self.active_threads.copy()
            self.active_threads.clear()

        for thread in threads:
            # Wait up to 5 seconds per thread
            thread.join(timeout=5.0)
            if thread.is_alive():
                logging.warning(f"Thread {thread.name} did not terminate within timeout")
        logging.info("Server shutdown complete")

    def handle_client(self, client_socket: socket.socket, addr):
        """
        Handle client connection.
        """
        try:
            with client_socket:
                while not self.shutdown_event.is_set():
                    try:
                        client_socket.settimeout(30.0)  # Client timeout
                        client_data = client_socket.recv(CONFIG["max_payload_size"])
                        if not client_data:
                            break
                        query = client_data.decode().strip()
                        logging.debug(f"Received: '{query}' from {addr}")
                        result = self.search_string(query)
                        client_socket.sendall(result.encode("utf-8"))
                    except timeout:
                        logging.warning(f"Client {addr} timed out")
                        break
                    except Exception as ex:
                        logging.error(f"Error processing client {addr} request: {ex}")
                        client_socket.sendall(b"Error occurred while processing request\n")
        except timeout:
            # This is already logged inside the loop, so we just pass here to ensure cleanup.
            pass
        # except Exception:
        #     logging.error(f"Error handling client {addr}", exc_info=True)
        finally:
            with self.lock:
                self.active_clients = [(sock, a) for sock, a in self.active_clients if sock != client_socket]
            client_socket.close()
            logging.debug(f"Closed connection from {addr}")

    def search_string(self, query: str) -> str:
        """
        Search for a string in the file.
        Args:
            query (str): The string to search for.
        Returns:
            str: The result of the search.
        """
        try:
            if self.reread_on_query:
                try:
                    with open(self.file_path, "r") as file:
                        lines = [line.strip() for line in file.readlines()]
                except FileNotFoundError as fe:
                    logging.error(f"File not found: {fe}")
                    return "File not found"
                start_time = time.time()
                exists = self.algorithm(lines, query)
                end_time = time.time()
                duration = (end_time - start_time) * 1000  # in milliseconds
                logging.info(f"Search duration: {duration:.2f} ms")
                if exists:
                    return f"STRING EXISTS\n"
                else:
                    return "STRING NOT FOUND\n"
            else:
                # If REREAD_ON_QUERY is False, we can use a preloaded set.
                start_time = time.time()
                exists = self.algorithm(self.preloaded_lines, query)
                end_time = time.time()
                duration = (end_time - start_time) * 1000  # in milliseconds
                logging.info(f"Search duration: {duration:.2f} ms")
                if exists:
                    return f"STRING EXISTS\n"
                return "STRING NOT FOUND\n"
        except Exception as e:
            logging.error(f"Error searching string: {e}")
            return "Error occurred while searching"


def create_signal_handler(server: TCPServer):
    """Create a signal handler for the given server instance."""

    def handler(sig, _frame):
        logging.info(f"Received signal {sig}. Initiating graceful shutdown...")
        try:
            server.shutdown()
            logging.info("Exiting program")
            sys.exit(0)
        except Exception as e:
            logging.error(f"Error during shutdown: {e}")

    return handler


def main():
    try:
        server = TCPServer(HOST, PORT, MAX_CONNECTIONS, FILE_PATH, REREAD_ON_QUERY, ALGO_SELECTED, SSL_ENABLED,
                           CERT_FILE, KEY_FILE)
        # Register signal handlers
        signal_handler = create_signal_handler(server)
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        server.start()
    except Exception as e:
        logging.exception(f"Fatal error in server: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
