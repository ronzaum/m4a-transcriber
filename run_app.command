#!/bin/bash
# macOS .command file - double-click to run

cd "$(dirname "$0")"

# Activate virtual environment
source venv/bin/activate

# Run the app (suppress warnings)
python app.py 2>/dev/null

# Keep terminal open if there's an error
if [ $? -ne 0 ]; then
    echo ""
    echo "Press any key to close..."
    read -n 1
fi
