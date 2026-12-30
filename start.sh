#!/bin/bash
# start.sh – Einstiegspunkt für neue Nutzer.
# Führt über onboarding.py (config.json) ein kurzes Onboarding durch (nur fehlende Felder),
# richtet danach .venv ein und startet app.py ohne Rückfragen.

DIR="$(cd "$(dirname "$0")" && pwd)"

# --- 1) Onboarding (nur Python-Stdlib, läuft mit System-Python noch vor dem .venv-Setup) ---
python3 "$DIR/onboarding.py" || {
    echo "Onboarding abgebrochen oder fehlgeschlagen – Start wird beendet."
    exit 1
}

# --- 2) Lokale virtuelle Umgebung (.venv) anlegen + Python-Module prüfen/installieren ---
VENV="$DIR/.venv"
PY="$VENV/bin/python"
if [ ! -x "$PY" ]; then
    echo "Erstelle lokale virtuelle Umgebung (.venv) ..."
    rm -rf "$VENV"
    python3 -m venv "$VENV" || {
        rm -rf "$VENV"
        echo "✗ FEHLER: .venv konnte nicht erstellt werden. Unter Debian/Ubuntu ggf. 'sudo apt install python3-venv' ausführen."
        exit 1
    }
fi
if ! "$PY" -c "import flask, requests, ddgs, PIL, pytesseract, playwright" >/dev/null 2>&1; then
    echo "Installiere Python-Abhängigkeiten in .venv (einmalig) ..."
    "$PY" -m pip install -r "$DIR/requirements.txt" || {
        echo "✗ FEHLER: pip-Installation fehlgeschlagen. Bitte '.venv/bin/python -m pip install -r requirements.txt' manuell ausführen."
        exit 1
    }
fi

# --- 3) Start (APP_PORT/APP_HOST aus der Umgebung bleiben unangetastet; Port sonst aus config.json) ---
[ -f /.dockerenv ] && DEFAULT_HOST="0.0.0.0" || DEFAULT_HOST="127.0.0.1"
HOST="${APP_HOST:-$DEFAULT_HOST}"
export APP_HOST="$HOST"
cd "$DIR"
exec "$PY" app.py
