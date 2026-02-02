#!/bin/bash

set -e

echo "🔧 Starting Algorithmic Sciences TCP Server Installation..."

# 1. Create virtual environment if not present
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# 2. Activate venv and install dependencies
echo "⬇️ Installing requirements..."
source venv/bin/activate
pip install --upgrade pip
[ -f requirements.txt ] && pip install -r requirements.txt

# 3. Set PYTHONPATH to current dir (for flake8, pytest, VS Code, etc.)
echo "⚙️ Writing .env file with PYTHONPATH=."
echo "PYTHONPATH=." > .env

# 4. (Optional) Editable install
echo "🔗 Installing in editable mode..."
pip install -e .

# 5. Done
echo "✅ Installation complete!"
echo ""
echo "📄 To activate your environment, run:"
echo "    source venv/bin/activate"
echo ""
echo "🚀 To run the server:"
echo "    python -m src.server"
echo ""
echo "🧪 To run tests:"
echo "    PYTHONPATH=. pytest"
echo ""
echo "🧼 To run linting:"
echo "    PYTHONPATH=. flake8"

echo "⚙️ Installing systemd service..."

if [ "$EUID" -ne 0 ]; then
  echo "Please run this script with sudo."
  exit 1
fi

# Find the real user who invoked sudo, not 'root'.
INSTALL_USER=${SUDO_USER:-$(whoami)}
# Get the absolute path of the directory where the script is located.
INSTALL_PATH=$(dirname "$(realpath "$0")")

echo "Detected installation user: $INSTALL_USER"
echo "Detected installation path: $INSTALL_PATH"

# --- Step 2: Define Paths ---
TEMPLATE_FILE="$INSTALL_PATH/introtask-server.service.template"
SERVICE_FILE="/etc/systemd/system/introtask-server.service"

# Check if the template file exists
if [ ! -f "$TEMPLATE_FILE" ]; then
    echo "ERROR: Template file not found at $TEMPLATE_FILE"
    exit 1
fi

echo "Generating service file..."
# Use sed to replace the placeholders with the detected values.
# The '|' character is used as a separator for sed to handle paths with slashes gracefully.
sed -e "s|__USER__|$INSTALL_USER|g" \
    -e "s|__PATH__|$INSTALL_PATH|g" \
    "$TEMPLATE_FILE" > "$SERVICE_FILE"

if [ $? -eq 0 ]; then
    echo "Service file created successfully at $SERVICE_FILE"
else
    echo "ERROR: Failed to create service file."
    exit 1
fi

echo "Reloading systemd daemon..."
systemctl daemon-reload

echo "Enabling and starting the introtask-server service..."
systemctl enable introtask-server
systemctl start introtask-server

echo ""
echo "--- Installation Complete! ---"
echo "The server is now running as a background service."
echo "You can check its status with:"
echo "sudo systemctl status introtask-server"
echo "You can view its logs with:"
echo "sudo journalctl -u introtask-server -f"

exit 0


