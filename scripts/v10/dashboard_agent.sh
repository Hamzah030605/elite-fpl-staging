#!/bin/zsh
# Keeps the STAGING dashboard (one-click button) available at http://localhost:8502 after login and after a crash. Localhost only.
#   scripts/v10/dashboard_agent.sh install | remove | status
set -eu
LABEL=com.elitefpl.dashboard.staging
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
REPO="$HOME/elite-fpl-staging-2"
LOG="$HOME/elite-fpl-apps/run"
DOMAIN="gui/$(id -u)"

case "${1:-status}" in
  install)
    mkdir -p "$LOG"
    cat >"$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array>
    <string>$REPO/.venv/bin/python</string><string>-m</string><string>streamlit</string><string>run</string><string>$HOME/elite-fpl-apps/labelled_app.py</string>
    <string>--server.address</string><string>localhost</string><string>--server.port</string><string>8502</string>
    <string>--server.headless</string><string>true</string><string>--browser.gatherUsageStats</string><string>false</string>
  </array>
  <key>EnvironmentVariables</key><dict>
    <key>APP_LABEL</key><string>STAGING</string><key>APP_REPO</key><string>$REPO</string>
    <key>ELITEFPL_LEDGER_DIR</key><string>$HOME/elite-fpl-ledger</string><key>PYTHONWARNINGS</key><string>ignore</string>
  </dict>
  <key>WorkingDirectory</key><string>$REPO</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>30</integer>
  <key>StandardOutPath</key><string>$LOG/STAGING.log</string>
  <key>StandardErrorPath</key><string>$LOG/STAGING.log</string>
</dict></plist>
EOF
    plutil -lint "$PLIST"
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    launchctl bootstrap "$DOMAIN" "$PLIST"
    echo "installed: http://localhost:8502 now starts at login and restarts if it stops"
    ;;
  remove)
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    rm -f "$PLIST"
    echo "removed (start it by hand with ~/elite-fpl-apps/apps.sh start)"
    ;;
  status)
    launchctl print "$DOMAIN/$LABEL" 2>/dev/null | grep -E "state =|pid =|last exit" || echo "$LABEL not loaded"
    curl -s -m 5 -o /dev/null -w "http://localhost:8502 HTTP %{http_code}\n" http://localhost:8502 || true
    ;;
  *) echo "usage: $0 install|remove|status"; exit 2 ;;
esac
