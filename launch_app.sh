#!/bin/bash
# Launch script for M4A Transcriber

cd "$(dirname "$0")"

# Add common paths for ffmpeg (Homebrew on Apple Silicon and Intel)
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

source venv/bin/activate
python app.py
