#!/bin/bash
# Installation script for Kindle to Simplenote Sync

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}╔════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║   Kindle to Simplenote Sync - Installer    ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════╝${NC}"
echo

# Check for Python 3
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Error: Python 3 is required but not installed.${NC}"
    exit 1
fi

# Check for uv
if ! command -v uv &> /dev/null; then
    echo -e "${YELLOW}uv not found. Installing uv...${NC}"
    curl -LsSf https://astral.sh/uv/install.sh | sh
    
    # Add to PATH for current session
    export PATH="$HOME/.cargo/bin:$PATH"
    
    # Check again after installation
    if ! command -v uv &> /dev/null; then
        echo -e "${RED}Error: Failed to install uv. Please install manually:${NC}"
        echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
        echo -e "${YELLOW}After installation, add to your PATH:${NC}"
        echo "  export PATH=\"\$HOME/.cargo/bin:\$PATH\""
        exit 1
    fi
fi

# Create virtual environment and install dependencies with uv
echo -e "${YELLOW}Creating virtual environment and installing dependencies with uv...${NC}"
uv venv "$SCRIPT_DIR/.venv"
uv pip install --python "$SCRIPT_DIR/.venv/bin/python" -r "$SCRIPT_DIR/requirements.txt"

# Create .env file if it doesn't exist
if [ ! -f "$SCRIPT_DIR/.env" ]; then
    echo -e "${YELLOW}Creating .env file from template...${NC}"
    cp "$SCRIPT_DIR/env.example" "$SCRIPT_DIR/.env"
    echo -e "${RED}⚠️  Please edit .env and add your Simplenote credentials!${NC}"
fi

# Make main script executable
chmod +x "$SCRIPT_DIR/kindle_sync.py"

echo
echo -e "${GREEN}✓ Installation complete!${NC}"
echo
echo -e "${YELLOW}Next steps:${NC}"
echo "1. Edit .env with your Simplenote credentials:"
echo "   nano $SCRIPT_DIR/.env"
echo
echo "2. Test the sync manually (plug in your Kindle first):"
echo "   $SCRIPT_DIR/.venv/bin/python $SCRIPT_DIR/kindle_sync.py"
echo "   Or with uv:"
echo "   uv run $SCRIPT_DIR/kindle_sync.py"
echo
echo "3. (Optional) Set up automatic sync on Kindle plug-in:"
echo "   sudo cp $SCRIPT_DIR/99-kindle.rules /etc/udev/rules.d/"
echo "   sudo cp $SCRIPT_DIR/kindle-sync@.service /etc/systemd/system/"
echo "   sudo udevadm control --reload-rules"
echo "   sudo systemctl daemon-reload"
echo "   sudo systemctl enable kindle-sync@$USER.service"
echo

