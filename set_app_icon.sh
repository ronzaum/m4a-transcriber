#!/bin/bash
# Script to set app icon for M4A Transcriber.app

APP_NAME="M4A Transcriber"
APP_DIR="$HOME/Desktop/${APP_NAME}.app"
ICON_SOURCE="$1"

if [ -z "$ICON_SOURCE" ]; then
    echo "Usage: ./set_app_icon.sh <path_to_icon.png_or_.icns>"
    echo ""
    echo "Example:"
    echo "  ./set_app_icon.sh ~/Desktop/my_icon.png"
    echo "  ./set_app_icon.sh ~/Desktop/my_icon.icns"
    exit 1
fi

if [ ! -d "$APP_DIR" ]; then
    echo "❌ Error: ${APP_NAME}.app not found on Desktop"
    echo "   Run ./create_app.sh first to create the app"
    exit 1
fi

RESOURCES_DIR="${APP_DIR}/Contents/Resources"
mkdir -p "${RESOURCES_DIR}"

# Check if source is PNG or ICNS
if [[ "$ICON_SOURCE" == *.png ]] || [[ "$ICON_SOURCE" == *.PNG ]]; then
    echo "Converting PNG to ICNS (using iconset)..."
    
    # macOS requires an iconset dir with multiple sizes (must end in .iconset)
    SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
    ICONSET_DIR="${SCRIPT_DIR}/app.iconset"
    rm -rf "$ICONSET_DIR"
    mkdir -p "$ICONSET_DIR"
    
    # Create required sizes for .icns (iconutil expects these exact names and dimensions)
    # Base sizes: 16, 32, 128, 256, 512; @2x = double pixels
    sips -z 16 16 "$ICON_SOURCE" --out "${ICONSET_DIR}/icon_16x16.png" 2>/dev/null
    sips -z 32 32 "$ICON_SOURCE" --out "${ICONSET_DIR}/icon_16x16@2x.png" 2>/dev/null
    sips -z 32 32 "$ICON_SOURCE" --out "${ICONSET_DIR}/icon_32x32.png" 2>/dev/null
    sips -z 64 64 "$ICON_SOURCE" --out "${ICONSET_DIR}/icon_32x32@2x.png" 2>/dev/null
    sips -z 128 128 "$ICON_SOURCE" --out "${ICONSET_DIR}/icon_128x128.png" 2>/dev/null
    sips -z 256 256 "$ICON_SOURCE" --out "${ICONSET_DIR}/icon_128x128@2x.png" 2>/dev/null
    sips -z 256 256 "$ICON_SOURCE" --out "${ICONSET_DIR}/icon_256x256.png" 2>/dev/null
    sips -z 512 512 "$ICON_SOURCE" --out "${ICONSET_DIR}/icon_256x256@2x.png" 2>/dev/null
    sips -z 512 512 "$ICON_SOURCE" --out "${ICONSET_DIR}/icon_512x512.png" 2>/dev/null
    sips -z 1024 1024 "$ICON_SOURCE" --out "${ICONSET_DIR}/icon_512x512@2x.png" 2>/dev/null
    
    # Build .icns from iconset
    iconutil -c icns "$ICONSET_DIR" -o "${RESOURCES_DIR}/app.icns" 2>/dev/null
    ICONUTIL_RESULT=$?
    rm -rf "$ICONSET_DIR"
    
    if [ $ICONUTIL_RESULT -ne 0 ] || [ ! -f "${RESOURCES_DIR}/app.icns" ]; then
        echo "❌ Error: Could not convert PNG to ICNS"
        echo "   Trying sips direct conversion as fallback..."
        sips -s format icns "$ICON_SOURCE" --out "${RESOURCES_DIR}/app.icns" 2>/dev/null
        if [ $? -ne 0 ]; then
            echo "   Fallback also failed. Use an online PNG→ICNS converter and run:"
            echo "   ./set_app_icon.sh path/to/icon.icns"
            exit 1
        fi
    fi
    echo "✅ Converted and set icon"
elif [[ "$ICON_SOURCE" == *.icns ]] || [[ "$ICON_SOURCE" == *.ICNS ]]; then
    echo "Copying ICNS file..."
    cp "$ICON_SOURCE" "${RESOURCES_DIR}/app.icns"
    echo "✅ Icon set"
else
    echo "❌ Error: Icon file must be .png or .icns"
    exit 1
fi

# Update Info.plist to reference the icon
INFO_PLIST="${APP_DIR}/Contents/Info.plist"
if [ -f "$INFO_PLIST" ]; then
    # Add CFBundleIconFile if not present
    if ! grep -q "CFBundleIconFile" "$INFO_PLIST"; then
        # Insert before closing </dict>
        sed -i '' '/<\/dict>/i\
    <key>CFBundleIconFile</key>\
    <string>app</string>
' "$INFO_PLIST"
        echo "✅ Updated Info.plist"
    fi
fi

# Touch the app to refresh icon cache
touch "$APP_DIR"

echo ""
echo "✅ Icon updated! You may need to:"
echo "   1. Log out and back in, OR"
echo "   2. Run: killall Finder"
echo "   to see the new icon"
