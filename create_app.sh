#!/bin/bash
# Script to create a proper macOS .app bundle

APP_NAME="M4A Transcriber"
APP_DIR="$HOME/Desktop/${APP_NAME}.app"
CONTENTS_DIR="${APP_DIR}/Contents"
MACOS_DIR="${CONTENTS_DIR}/MacOS"
RESOURCES_DIR="${CONTENTS_DIR}/Resources"

# Create app structure
mkdir -p "${MACOS_DIR}"
mkdir -p "${RESOURCES_DIR}"

# Create Info.plist
cat > "${CONTENTS_DIR}/Info.plist" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>
    <string>launcher</string>
    <key>CFBundleIdentifier</key>
    <string>com.m4atranscriber.app</string>
    <key>CFBundleName</key>
    <string>${APP_NAME}</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleVersion</key>
    <string>1.0</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundleIconFile</key>
    <string>app</string>
</dict>
</plist>
EOF

# Resolve the directory where create_app.sh lives (the project root)
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Create launcher script (write PROJECT_DIR at generation time so the .app bundle knows where to look)
cat > "${MACOS_DIR}/launcher" << LAUNCHER
#!/bin/bash
SCRIPT_DIR="${PROJECT_DIR}"
cd "\$SCRIPT_DIR"

# Add common paths for ffmpeg (Homebrew on Apple Silicon and Intel)
export PATH="/opt/homebrew/bin:/usr/local/bin:\$PATH"

# Activate venv
source "\$SCRIPT_DIR/venv/bin/activate"

# Run app (redirect stderr to suppress warnings that Automator treats as errors)
exec "\$SCRIPT_DIR/venv/bin/python" "\$SCRIPT_DIR/app.py" 2>/dev/null
LAUNCHER

chmod +x "${MACOS_DIR}/launcher"

# Create icon placeholder (user can replace this)
# To add a custom icon:
# 1. Create or find a .icns file
# 2. Copy it to: ${RESOURCES_DIR}/app.icns
# 3. Or use: sips to convert PNG to ICNS

echo "✅ Created ${APP_NAME}.app on Desktop"
echo ""
echo "To add a custom icon:"
echo "1. Get/create a .icns file (or convert PNG to ICNS)"
echo "2. Copy it to: ${APP_DIR}/Contents/Resources/app.icns"
echo "3. Or use: sips -s format icns your_icon.png --out ${APP_DIR}/Contents/Resources/app.icns"
echo ""
echo "You can now double-click it to launch!"
