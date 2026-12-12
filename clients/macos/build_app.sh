#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PACKAGE="$ROOT/clients/macos"
DIST="$ROOT/dist"
ARCH="$(uname -m)"
APP="$DIST/Agentic Remote Assistance.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS"
swift build --package-path "$PACKAGE" -c release
BIN_DIR="$(swift build --package-path "$PACKAGE" -c release --show-bin-path)"
cp "$BIN_DIR/AgenticRemoteAssistance" "$APP/Contents/MacOS/AgenticRemoteAssistance"
cp "$PACKAGE/Info.plist" "$APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString ${RELEASE_VERSION:-0.1.0}" "$APP/Contents/Info.plist"
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"
hdiutil create -volname "Agentic Remote Assistance" -srcfolder "$APP" -ov -format UDZO "$DIST/AgenticRemoteAssistance-macos-${ARCH}.dmg"
