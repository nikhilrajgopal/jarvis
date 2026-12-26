#!/bin/zsh
# Makes ~/Applications/Jarvis.app and starts it at login.  Undo with: ./install.sh remove
set -e
HERE="${0:A:h}"; APP="$HOME/Applications/Jarvis.app"; AGENT="$HOME/Library/LaunchAgents/local.jarvis.plist"
TALK="$HOME/Library/Application Support/Jarvis/Jarvis Talk.app"
WINDOW="$HOME/Library/Application Support/Jarvis/Jarvis.app"
if [[ "$1" == remove ]]; then
  launchctl bootout "gui/$UID/local.jarvis" 2>/dev/null || true
  pkill -f "Jarvis Talk.app/Contents/MacOS/Jarvis Talk" || true
  rm -f "$AGENT"; pkill -f "Application Support/Jarvis/Jarvis.app/Contents/MacOS/Jarvis" || true
  rm -rf "$APP" "$TALK" "$WINDOW"
  [[ -L "$HOME/Desktop/Jarvis.app" ]] && rm "$HOME/Desktop/Jarvis.app"
  echo "Removed. Your jarvis folder is untouched."; exit
fi
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" "${AGENT:h}"
cat > "$APP/Contents/MacOS/Jarvis" <<RUN
#!/bin/zsh
# Start the server if needed, then show the window.
export PATH="\$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
cd "$HERE" || exit 1
up() { curl -sf -m 2 http://localhost:4747/alive; }
if ! up >/dev/null; then
  nohup /usr/bin/arch -arm64 "$HERE/.venv/bin/python" -u server.py > .data/server.log 2>&1 &!
  for i in {1..60}; do up >/dev/null && break; sleep 0.25; done
fi
if ! up >/dev/null; then
  osascript -e 'display alert "Jarvis could not start" message "Details are in .data/server.log in the jarvis folder."'; exit 1
fi
open -g "$TALK" 2>/dev/null  # hold Option-J in any app
# The full-screen app, or Chrome if that can't open.
open "$WINDOW" 2>/dev/null || open -na "Google Chrome" --args --app=http://localhost:4747/#app --start-fullscreen
RUN
chmod +x "$APP/Contents/MacOS/Jarvis"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Jarvis</string><key>CFBundleIdentifier</key><string>local.jarvis</string>
<key>CFBundleExecutable</key><string>Jarvis</string><key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key><string>0.1</string>
<key>LSUIElement</key><true/>
<key>LSArchitecturePriority</key><array><string>arm64</string></array>
<key>NSDesktopFolderUsageDescription</key><string>Jarvis lives in your Desktop folder and lists the projects there.</string>
<key>NSAppleEventsUsageDescription</key><string>Jarvis shows and controls what Spotify is playing.</string>
</dict></plist>
PLIST
T=$(mktemp -d); swift "$HERE/icon.swift" "$T/i.png"; mkdir "$T/icon.iconset"
for n in 16 32 128 256 512; do
  sips -z $n $n "$T/i.png" --out "$T/icon.iconset/icon_${n}x$n.png" >/dev/null
  sips -z $((n*2)) $((n*2)) "$T/i.png" --out "$T/icon.iconset/icon_${n}x$n@2x.png" >/dev/null
done
iconutil -c icns "$T/icon.iconset" -o "$APP/Contents/Resources/icon.icns"; rm -rf "$T"
# The talk key. Rebuilt only when its code changes, because macOS then asks for the microphone again.
# It lives outside Jarvis.app: macOS would otherwise ask on behalf of Jarvis.app and refuse.
SUM=$(shasum "$HERE/talk.swift" | cut -d' ' -f1)
if [[ "$(cat "$TALK/Contents/Resources/source" 2>/dev/null)" != "$SUM" ]]; then
  pkill -f "Jarvis Talk.app/Contents/MacOS/Jarvis Talk" || true
  mkdir -p "$TALK/Contents/MacOS" "$TALK/Contents/Resources"
  swiftc -O "$HERE/talk.swift" -o "$TALK/Contents/MacOS/Jarvis Talk"
  cp "$APP/Contents/Resources/icon.icns" "$TALK/Contents/Resources/"; echo "$SUM" > "$TALK/Contents/Resources/source"
  cat > "$TALK/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Jarvis Talk</string><key>CFBundleIdentifier</key><string>local.jarvis.talk</string>
<key>CFBundleExecutable</key><string>Jarvis Talk</string><key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key><string>0.1</string>
<key>LSUIElement</key><true/><key>LSMinimumSystemVersion</key><string>14.0</string>
<key>NSMicrophoneUsageDescription</key><string>Jarvis listens while you hold Option-J. The sound stays on this Mac.</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
PLIST
  codesign -f -s - "$TALK" 2>/dev/null
fi
# The window. Also rebuilt only when its code changes, for the same reason.
SUM=$(shasum "$HERE/window.swift" | cut -d' ' -f1)
if [[ "$(cat "$WINDOW/Contents/Resources/source" 2>/dev/null)" != "$SUM" ]]; then
  pkill -f "Application Support/Jarvis/Jarvis.app/Contents/MacOS/Jarvis" || true
  mkdir -p "$WINDOW/Contents/MacOS" "$WINDOW/Contents/Resources"
  swiftc -O "$HERE/window.swift" -o "$WINDOW/Contents/MacOS/Jarvis"
  cp "$APP/Contents/Resources/icon.icns" "$WINDOW/Contents/Resources/"; echo "$SUM" > "$WINDOW/Contents/Resources/source"
  cat > "$WINDOW/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Jarvis</string><key>CFBundleIdentifier</key><string>local.jarvis.window</string>
<key>CFBundleExecutable</key><string>Jarvis</string><key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key><string>0.1</string>
<key>LSMinimumSystemVersion</key><string>14.0</string><key>NSHighResolutionCapable</key><true/>
<key>NSMicrophoneUsageDescription</key><string>Jarvis listens while you hold Space. The sound stays on this Mac.</string>
<key>NSLocationUsageDescription</key><string>Jarvis uses your city for weather and local answers.</string>
<key>NSLocationWhenInUseUsageDescription</key><string>Jarvis uses your city for weather and local answers.</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
<key>CFBundleURLTypes</key><array><dict><key>CFBundleURLName</key><string>Jarvis</string><key>CFBundleURLSchemes</key><array><string>jarvis</string></array></dict></array>
</dict></plist>
PLIST
  codesign -f -s - "$WINDOW" 2>/dev/null
fi
codesign -f -s - "$APP" 2>/dev/null
[[ -e "$HOME/Desktop/Jarvis.app" || -L "$HOME/Desktop/Jarvis.app" ]] || ln -s "$APP" "$HOME/Desktop/Jarvis.app"  # desktop icon
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP" "$WINDOW"; mdimport "$APP" 2>/dev/null || true
cat > "$AGENT" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>Label</key><string>local.jarvis</string>
<key>ProgramArguments</key><array><string>/usr/bin/open</string><string>-a</string><string>$APP</string></array>
<key>RunAtLoad</key><true/></dict></plist>
PLIST
launchctl bootout "gui/$UID/local.jarvis" 2>/dev/null || true
launchctl bootstrap "gui/$UID" "$AGENT"
echo "Installed. Jarvis starts at login, and opens from Spotlight or $APP"
