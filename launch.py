#!/usr/bin/env python3
"""
Launch M4A Transcriber from anywhere.
Usage:
  python launch.py
  ./venv/bin/python launch.py
"""
import os
import sys

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)

    import app
    app.main()

if __name__ == "__main__":
    main()
