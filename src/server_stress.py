import concurrent.futures
import datetime
import logging
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from typing import List, Dict

import pandas as pd

from src.config import load_config
from src.server import TCPServer

# Constants
CONFIG_FILE = "stress_config.ini"
HOST = "localhost"
PORT = 8080
MAX_THREADS = 50
MAX_LATENCY_THRESHOLD = 1.0
FILE_SIZES = [10000, 50000, 100000, 500000, 1000000]
QPS_RATES = [10, 100, 1000]
QUERY_TYPES = {
    "existing": "existing_string",
    "non_existing": "non_existing_string",
}

# Logging setup
timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

# Determine the log directory based on the operating system
log_dir = "/var/log" if sys.platform.startswith("linux") else os.path.join(os.path.dirname(__file__), "..", "logs")
# Create the log directory if it doesn't exist
if not os.path.exists(log_dir):
    os.makedirs(log_dir)
log_file_path = os.path.abspath(os.path.join(log_dir, "stress_server.log"))
logging.basicConfig(
    level=logging.DEBUG,
    filename=log_file_path,
    filemode="w",
    format="%(asctime)s - %(levelname)s - %(message)s",
    force=True,
)
results_file_csv = os.path.join(log_dir, f"results_{timestamp}.csv")

# Load base config
try:
    BASE_CONFIG = load_config()
except Exception as exc:
    logging.critical(f"Failed to load config: {exc}")
    sys.exit(1)


def temporary_file(size: int) -> str:
    """Create a temporary file with the given number of lines."""
    try:
        os.makedirs("./tmp", exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, dir="./tmp") as f:
            for i in range(size):
                f.write(f"string{i}\n" if i % 2 == 0 else "existing_string\n")
            temp_path = f.name
        if not os.path.exists(temp_path):
            raise FileNotFoundError(f"Failed to create {temp_path}")
        logging.info(f"Created temporary file: {temp_path} with {size} lines")
        return temp_path
    except OSError as e:
        logging.error(f"Failed to create temporary file: {e}")
        raise OSError


def update_config(reread_on_query: bool, file_path: str):
    """Update config.ini with new settings."""
    try:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File {file_path} does not exist")
        with open(CONFIG_FILE, "w") as f:
            f.write(f"[SETTINGS]\n")
            f.write(f"REREAD_ON_QUERY = {str(reread_on_query).lower()}\n")
            f.write(f"linuxpath = {file_path}\n")
            f.write(f"host = {HOST}\n")
            f.write(f"port = {PORT}\n")
            f.write(f"max_connections = 100\n")
            f.write(f"algorithm = hash\n")
            f.write(f"ssl_enabled = false\n")
            f.write(f"cert_file = certs/ca.crt\n")
            f.write(f"key_file = certs/ca.key\n")
            f.write(f"max_payload_size = 1024\n")
        logging.info(f"Updated config: REREAD_ON_QUERY={reread_on_query}, FILEPATH={file_path}")
    except OSError as e:
        logging.error(f"Failed to update config: {e}")


def create_client_query(query: str, query_type: str) -> Dict:
    """Send a query to the server and measure response time."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(2)
            sock.connect((HOST, PORT))
            sock.sendall(query.encode("utf-8"))
            start_time = time.time()
            response = sock.recv(1024).decode("utf-8").strip()
            duration = (time.time() - start_time) * 1000  # ms
            return {
                "query_type": query_type,
                "query": query,
                "response": response,
                "duration_ms": duration,
                "error": None,
            }
    except Exception as e:
        return {
            "query_type": query_type,
            "query": query,
            "response": None,
            "duration_ms": 0,
            "error": str(e),
        }


def simulate_qps(qps: int, duration_sec: float, query_types: List[str]) -> List[Dict]:
    """Simulate queries at the given QPS."""
    results = []
    interval = 1.0 / qps if qps > 0 else 0
    end_time = time.time() + duration_sec
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
        futures = []
        while time.time() < end_time:
            query_type = query_types[0] if len(query_types) == 1 else query_types[1]
            query = QUERY_TYPES[query_type]
            futures.append(executor.submit(create_client_query, query, query_type))
            time.sleep(interval)
        for future in concurrent.futures.as_completed(futures):
            result = future.result()
            if result:
                results.append(result)
    return results


def is_server_up() -> bool:
    """Check if the server is running."""
    for _ in range(5):
        try:
            with socket.create_connection((HOST, PORT), timeout=2):
                return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            time.sleep(1)
    return False


def start_server_thread():
    """Start the server in a thread."""
    try:
        server = TCPServer(
            HOST, PORT, BASE_CONFIG.get("max_connections", 100), BASE_CONFIG["filepath"],
            BASE_CONFIG["reread_on_query"], BASE_CONFIG.get("algorithm", "hash"),
            False, "", ""  # Disable SSL in stress test
        )
        server.start()
    except OSError:
        logging.exception("Network or permission error while starting server")

    except KeyError:
        logging.exception("Missing configuration key in BASE_CONFIG")


def stop_server():
    try:
        subprocess.run(["pkill", "-f", "server.py"], check=False)
        logging.info("Server stop signal sent")
    except Exception as e:
        logging.error(f"Failed to stop server: {e}")


def benchmark_qps(file_size: int, reread_on_query: bool, qps_rates: List[int]) -> List[Dict]:
    """Benchmark the server at different QPS."""
    temp_file = None
    server_thread = None
    try:
        # Create a temporary file
        temp_file = temporary_file(file_size)

        # Update config to point to the temporary file
        update_config(reread_on_query, temp_file)

        # Allow server to download the file to the same path
        time.sleep(1)  # Brief wait to ensure the file is ready
        server_thread = threading.Thread(target=start_server_thread)
        server_thread.start()
        # Wait for server to download and initialize
        time.sleep(5)
        if not is_server_up():
            logging.error(f"Server failed to start for size {file_size}, reread={reread_on_query}")
            return []

        # Warm-up phase
        logging.info("Starting warm-up phase")
        simulate_qps(10, 5, list(QUERY_TYPES.keys()))

        benchmarks = []
        for qps in qps_rates:
            logging.info(f"Benchmarking at QPS: {qps}")
            results = simulate_qps(qps, 10, list(QUERY_TYPES.keys()))
            avg_latency = sum(r["duration_ms"] for r in results if not r["error"]) / len(results) if results else 0
            failure_rate = sum(1 for r in results if r["error"]) / len(results) * 100 if results else 0
            benchmarks.append({
                "file_size": file_size,
                "reread_on_query": reread_on_query,
                "qps": qps,
                "avg_latency_ms": avg_latency,
                "failure_rate_percent": failure_rate,
                "total_queries": len(results),
            })
            if avg_latency > MAX_LATENCY_THRESHOLD * 1000 or failure_rate > 20:
                logging.warning(f"Stopped at QPS {qps}: latency={avg_latency}ms, failures={failure_rate}%")
                break
        return benchmarks
    except Exception as e:
        logging.error(f"Error benchmarking size {file_size}, reread={reread_on_query}: {e}")
        return []
    finally:
        try:
            stop_server()
            if server_thread:
                server_thread.join(timeout=5.0)
            if temp_file and os.path.exists(temp_file):
                time.sleep(1)
                os.remove(temp_file)
                logging.info(f"Removed temporary file: {temp_file}")
        except Exception as e:
            logging.error(f"Cleanup failed: {e}")


def main():
    """Run stress tests and generate reports."""
    all_results = []
    for file_size in FILE_SIZES:
        for reread in [True, False]:
            benchmarks = benchmark_qps(file_size, reread, QPS_RATES)
            all_results.extend(benchmarks)

    if all_results:
        df = pd.DataFrame(all_results)
        df.to_csv(results_file_csv, index=False)
        logging.info(f"Results saved: {results_file_csv}")
        print(df[["file_size", "reread_on_query", "qps", "avg_latency_ms", "failure_rate_percent"]])
    else:
        logging.error("No results generated")
        sys.exit(1)


if __name__ == "__main__":
    main()
