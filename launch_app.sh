#!/bin/bash
# Launch script for M4A Transcriber

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# Add common paths for ffmpeg (Homebrew on Apple Silicon and Intel)
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

# Use venv Python directly (no need to activate)
exec "$SCRIPT_DIR/venv/bin/python" app.py
