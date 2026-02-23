#!/bin/bash
# Automator-compatible launch script for M4A Transcriber

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# Activate virtual environment and run app
source "$SCRIPT_DIR/venv/bin/activate"
exec python "$SCRIPT_DIR/app.py"
