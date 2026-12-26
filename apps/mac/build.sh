#!/bin/sh
# Builds utopia.lab.app in apps/mac/build/. Run from anywhere: sh apps/mac/build.sh
set -e
cd "$(dirname "$0")"
swift build -c release
APP=build/utopia.lab.app
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp .build/release/UtopiaLab "$APP/Contents/MacOS/utopia.lab"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>utopia.lab</string>
  <key>CFBundleDisplayName</key><string>utopia.lab</string>
  <key>CFBundleIdentifier</key><string>lab.utopia.mac</string>
  <key>CFBundleExecutable</key><string>utopia.lab</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>0.1.0</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSMinimumSystemVersion</key><string>15.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>LSApplicationCategoryType</key><string>public.app-category.music</string>
</dict></plist>
PLIST
cp ../windows/build/icon.icns "$APP/Contents/Resources/"
mkdir -p "$APP/Contents/Resources/Fonts" && cp ../windows/device/fonts/* "$APP/Contents/Resources/Fonts/"
mkdir -p "$APP/Contents/Resources/Models" && cp Models/*.usdz "$APP/Contents/Resources/Models/"
codesign --force --sign - "$APP" >/dev/null 2>&1 || true
echo "built $(pwd)/$APP"
