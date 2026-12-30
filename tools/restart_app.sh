#!/bin/bash
# Sicherer Neustart des Flask-Servers (app.py). Wird detached gestartet.
# Nur für Linux/macOS gedacht.
DIR="$(cd "$(dirname "$0")/.." && pwd)"
LOG=$DIR/restart.log
DELAY=${1:-30}
PY="$DIR/.venv/bin/python"
[ -x "$PY" ] || PY="python3"
# Port-Auflösung: APP_PORT-Env > config.json["port"] > 8080
PORT="${APP_PORT:-}"
if [ -z "$PORT" ]; then
  PORT="$(python3 -c 'import json,sys; print(int(json.load(open(sys.argv[1])).get("port", 8080)))' "$DIR/config.json" 2>/dev/null)"
fi
PORT="${PORT:-8080}"
PATTERN="[p]ython[0-9.]* .*app\.py"
# Nur Prozesse dieser Instanz (Arbeitsverzeichnis == $DIR) – parallele Instanzen bleiben unberührt
my_pids() {
  for p in $(pgrep -f "$PATTERN"); do
    [ "$(readlink "/proc/$p/cwd" 2>/dev/null)" = "$DIR" ] && echo "$p"
  done
}
exec >> "$LOG" 2>&1
echo "=== Neustart gestartet $(date '+%H:%M:%S') (Delay ${DELAY}s) ==="
sleep "$DELAY"
OLD=$(my_pids | head -1)
echo "Alter PID: ${OLD:-keiner}"
[ -n "$OLD" ] && kill "$OLD" 2>/dev/null
for i in $(seq 1 20); do
  [ -z "$(my_pids)" ] && break
  sleep 0.5
done
[ -n "$(my_pids)" ] && { echo "WARNUNG: alter Prozess lebt noch, kill -9"; my_pids | xargs -r kill -9; sleep 1; }
cd "$DIR" || exit 1
nohup "$PY" app.py >> "$DIR/app_restart.log" 2>&1 &
NEW=$!
echo "Neuer PID: $NEW"
OK=0
for i in $(seq 1 40); do
  if curl -s -m 2 -o /dev/null "http://127.0.0.1:$PORT/auto/config"; then OK=1; break; fi
  sleep 0.5
done
if [ "$OK" = "1" ]; then
  echo "✅ Server antwortet wieder auf $PORT $(date '+%H:%M:%S')"
  "$PY" "$DIR/tools/set_automode_on.py" reload && echo "Automode-Flag (reload) gesetzt"
  "$PY" "$DIR/tools/set_reload_frontend.py" 10 && echo "Reload-Flag (10s) gesetzt"
else
  echo "❌ FEHLER: Server antwortet nicht auf $PORT!"
fi
echo "=== Fertig $(date '+%H:%M:%S') ==="

