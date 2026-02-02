# Algorithmic Sciences Introductory Task

A benchmarking framework for evaluating various string search algorithms. It features a client-server architecture, configurable settings, and SSL/TLS support for secure communication. Includes benchmarking tools, logging, tests, and a configurable workflow.

## Features

- Multiple string-search algorithms: Naive, KMP, Boyer-Moore, Rabin-Karp, Bitap, Z, DFA, EPSM, Hash, Binary
- Performance benchmarking tools
- Configurable via `config.ini`
- SSL/TLS support for secure connections
- Logging for debugging and monitoring
- Unit tests and a test suite for validation

## Directory Structure

## Directory Structure

    ├── .env                      # Environment variables for development (e.g., PYTHONPATH)
    ├── certs/                    # Directory for SSL certificate and key files
    ├── data/                    # Directory for text files to search
    ├── docs/                     # Directory for performance reports
    ├── logs/                    # Directory for client, server and config logs
    ├── src/
    │   ├── __init__.py
    │   ├── algos/                # Implementations of all string-searching algorithms
    │   ├── benchmark.py          # Performance benchmarking script
    │   ├── client.py             # A basic, single-shot client
    │   ├── client2.py            # The primary interactive client (recommended)
    │   ├── config.py             # Logic for loading the configuration file
    │   └── server.py             # The main multi-threaded TCP server
    ├── tests/                    # Unit tests for the application
    ├── algosci-server.service.template # Systemd service file template
    ├── config.ini                # Central configuration file
    ├── install.sh                # Installation script for the systemd service
    ├──ssl_instructions.md        # SSL Setup Instructions
    └── readme.md                 # This file

## Setup

1. Clone the repository and navigate into it.

2. Create a Python virtual environment and activate it:  
         python -m venv   
         source venv/bin/activate # On Windows: venv\Scripts\activate

3. Install dependencies:
   - pip install -r requirements.txt

4. Prepare required directories (adjust paths as needed):
   - mkdir -p logs certs data tests src docs

5. Configure settings in `config.ini` as needed to set:
   - server parameters
   - algorithm choice
   - SSL options


## SSL Installation Instructions

- See the SSL instructions document (ssl_instructions.md) for generating certificates and configuring SSL/TLS options.

## Usage

- Start the server:
  - `python -m src.server`

- Run the client:
  - Basic single-shot client: `python -m src.client`

## Run Tests

1. Activate the virtual environment (see Setup).

2. Run the complete test suite:
   - `pytest tests/ -v`

## Service (Systemd) Deployment

These steps configure the server to run as a background service managed by systemd. Adjust service names to match your project if needed.

1. Create the service template file (example):
   - `algosci-server.service.template`

2. Install and enable the service:
   - `chmod +x install.sh`
   - `./install.sh`

3. Service management commands (example names; adapt to your service):
   - `sudo systemctl enable algorithmic-sciences-server`
   - `sudo systemctl start algorithmic-sciences-server`
   - `sudo systemctl stop algorithmic-sciences-server`
   - `sudo systemctl restart algorithmic-sciences-server`

4. Check service status:
   - `sudo systemctl status algorithmic-sciences-server`

5. Uninstall service:
   - `sudo systemctl stop algorithmic-sciences-server`
   - `sudo systemctl disable algorithmic-sciences-server`
   - `sudo rm /etc/systemd/system/algorithmic-sciences-server.service`
   - `sudo systemctl daemon-reload`

Notes:
- Ensure the service name in your systemd unit matches what you install via `install.sh`.
- If you use a different service name, adjust the commands accordingly.

## Performance Targets (File Search)

- Memory Mode (reread_on_query = False): ≤ 0.5 ms per query
- File Mode (reread_on_query = True): ≤ 40 ms per query
- File Size: 250 thousand lines
- Concurrent Connections: 100+ simultaneous clients

## Tests and Type Checking

- Run pytest for unit tests: `pytest tests/ -v`
- Optional: Run type checks (if you have mypy configured) and static analysis as part of CI.

## PYTEST COVERAGE AND MYPY REPORT

![COVERAGE REPORT](docs/Screenshot%202025-10-12%20223826.png)