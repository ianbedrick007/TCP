"""
Main client Code
"""

import os
import sys
import socket
import ssl
import logging
from src.config import load_config

# Set up logging

client_log_dir = "./var/logs" if sys.platform.startswith("linux") else os.path.join(os.path.dirname(__file__), "..",
                                                                                    "logs")
# Create logging directory if it does not exist
if not os.path.exists(client_log_dir):
    os.makedirs(client_log_dir)
log_file_path = os.path.abspath(os.path.join(client_log_dir, "client.log"))

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    filename=log_file_path,
    filemode="w",
    format="%(asctime)s - %(levelname)s - %(message)s",
    force=True,
)

CONFIG: dict = load_config()

HOST: str = CONFIG["host"]
PORT: int = CONFIG["port"]
MAX_CONNECTIONS: int = CONFIG["max_connections"]
FILE_PATH: str = CONFIG["filepath"]
REREAD_ON_QUERY: bool = CONFIG["reread_on_query"]
SSL_ENABLED: bool = CONFIG["ssl_enabled"]


def run_client() -> None:
    """Run the client to send strings and log responses."""
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if SSL_ENABLED:
        context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
        context.load_verify_locations(cafile=CONFIG["cert_file"])
        context.check_hostname = True
        context.verify_mode = ssl.CERT_REQUIRED
        client_socket = context.wrap_socket(client_socket, server_hostname=HOST)

    try:
        client_socket.connect((HOST, PORT))
        logging.debug("Connected to server!")

        search_string = 'String'

        client_socket.send(search_string.encode("utf-8"))
        logging.debug(f"Sent: '{search_string}'")
        print(f"Sent: '{search_string}'")

        response = client_socket.recv(CONFIG["max_payload_size"]).decode("utf-8")
        logging.debug(f"Server says: {response}")
        print(f"Server says: {response}")

        with open(os.path.join(os.path.dirname(__file__), "..", "results.txt"), "a", encoding="utf-8") as f:
            f.write(f"Searched: '{search_string}', Response: '{response}'\n")

    except ConnectionRefusedError:
        print("Couldn't connect. Is the server running?")
        logging.error("Couldn't connect. Is the server running?")
    except Exception as e:
        print(f"Error: {e}")
        logging.error(f"Error: {e}")
    finally:
        client_socket.close()
        print("Disconnected.")


if __name__ == "__main__":
    run_client()
